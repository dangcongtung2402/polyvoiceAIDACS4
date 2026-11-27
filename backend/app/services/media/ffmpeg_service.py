import asyncio
import json
import shutil
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.core.config import Settings
from app.core.exceptions import MediaProcessingError, ServiceConfigurationError


@dataclass(frozen=True)
class VideoMetadata:
    duration_seconds: float
    width: int
    height: int
    codec: str
    fps: float


@dataclass(frozen=True)
class MediaValidation:
    duration_seconds: float
    has_video: bool
    has_audio: bool
    video_codec: str | None
    audio_codec: str | None


class FFmpegService:
    def __init__(self, settings: Settings) -> None:
        self._ffmpeg = settings.FFMPEG_PATH
        self._ffprobe = settings.FFPROBE_PATH
        self._video_encoder = settings.FFMPEG_VIDEO_ENCODER

    async def _run(self, executable: str, *arguments: str) -> bytes:
        try:
            process = await asyncio.create_subprocess_exec(
                executable,
                *arguments,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except NotImplementedError:
            # Uvicorn reload workers use a Windows selector loop, which cannot
            # create asyncio subprocesses. Keep media work off the event loop.
            try:
                completed = await asyncio.to_thread(
                    subprocess.run,
                    [executable, *arguments],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    check=False,
                )
            except OSError as error:
                if getattr(error, "winerror", None) in (2, 3):
                    raise ServiceConfigurationError(
                        f"Local media executable was not found: {executable}"
                    ) from error
                raise MediaProcessingError(
                    f"Could not start local media command: {error}"
                ) from error
            if completed.returncode != 0:
                message = completed.stderr.decode(
                    "utf-8", errors="replace"
                ).strip()
                raise MediaProcessingError(
                    f"Local media processing failed: {message[-2000:]}"
                )
            return completed.stdout
        except OSError as error:
            if getattr(error, "winerror", None) in (2, 3):
                raise ServiceConfigurationError(
                    f"Local media executable was not found: {executable}"
                ) from error
            raise MediaProcessingError(
                f"Could not start local media command: {error}"
            ) from error

        stdout, stderr = await process.communicate()
        if process.returncode != 0:
            message = stderr.decode("utf-8", errors="replace").strip()
            raise MediaProcessingError(
                f"Local media processing failed: {message[-2000:]}"
            )
        return stdout

    async def probe(self, input_path: Path) -> dict[str, Any]:
        output = await self._run(
            self._ffprobe,
            "-v",
            "error",
            "-show_format",
            "-show_streams",
            "-of",
            "json",
            str(input_path),
        )
        return json.loads(output.decode("utf-8"))

    async def duration(self, input_path: Path) -> float:
        if input_path.suffix.lower() == ".wav":
            def pcm_duration() -> float | None:
                try:
                    with wave.open(str(input_path), "rb") as audio:
                        if audio.getnframes() > 0 and audio.getframerate() > 0:
                            return audio.getnframes() / audio.getframerate()
                except (wave.Error, EOFError, OSError):
                    pass  # Compressed/unsupported WAV still uses the real probe.
                return None

            duration = await asyncio.to_thread(pcm_duration)
            if duration is not None:
                return duration
        metadata = await self.probe(input_path)
        duration = metadata.get("format", {}).get("duration")
        if duration is None:
            raise MediaProcessingError(
                f"Could not determine media duration: {input_path.name}"
            )
        return float(duration)

    def executable_available(self, executable: str) -> bool:
        return bool(shutil.which(executable) or Path(executable).is_file())

    def health(self) -> dict[str, bool]:
        return {
            "ffmpeg": self.executable_available(self._ffmpeg),
            "ffprobe": self.executable_available(self._ffprobe),
        }

    async def video_metadata(self, input_path: Path) -> VideoMetadata:
        metadata = await self.probe(input_path)
        video_stream = next(
            (
                stream
                for stream in metadata.get("streams", [])
                if stream.get("codec_type") == "video"
            ),
            None,
        )
        if video_stream is None:
            raise ValueError("Uploaded file does not contain a video stream")
        duration_value = metadata.get("format", {}).get("duration")
        if duration_value is None:
            duration_value = video_stream.get("duration")
        if duration_value is None or float(duration_value) <= 0:
            raise ValueError("Uploaded video has an invalid duration")
        frame_rate = video_stream.get("avg_frame_rate") or "0/1"
        numerator, denominator = frame_rate.split("/", maxsplit=1)
        fps = float(numerator) / float(denominator) if float(denominator) else 0.0
        return VideoMetadata(
            duration_seconds=float(duration_value),
            width=int(video_stream.get("width") or 0),
            height=int(video_stream.get("height") or 0),
            codec=str(video_stream.get("codec_name") or "unknown"),
            fps=round(fps, 3),
        )

    async def validate_media_file(
        self,
        input_path: Path,
        *,
        require_video: bool,
        require_audio: bool,
    ) -> MediaValidation:
        if not input_path.is_file() or input_path.stat().st_size <= 0:
            raise MediaProcessingError(
                f"Generated media file is missing or empty: {input_path.name}"
            )
        metadata = await self.probe(input_path)
        streams = metadata.get("streams", [])
        video_stream = next(
            (stream for stream in streams if stream.get("codec_type") == "video"),
            None,
        )
        audio_stream = next(
            (stream for stream in streams if stream.get("codec_type") == "audio"),
            None,
        )
        if require_video and video_stream is None:
            raise MediaProcessingError(
                f"Generated media has no video stream: {input_path.name}"
            )
        if require_audio and audio_stream is None:
            raise MediaProcessingError(
                f"Generated media has no audio stream: {input_path.name}"
            )
        duration_value = metadata.get("format", {}).get("duration")
        if duration_value is None or float(duration_value) <= 0:
            raise MediaProcessingError(
                f"Generated media has invalid duration: {input_path.name}"
            )
        return MediaValidation(
            duration_seconds=float(duration_value),
            has_video=video_stream is not None,
            has_audio=audio_stream is not None,
            video_codec=(
                str(video_stream.get("codec_name")) if video_stream else None
            ),
            audio_codec=(
                str(audio_stream.get("codec_name")) if audio_stream else None
            ),
        )

    async def prepare_playback_video(self, source_path: Path, output_path: Path) -> Path:
        """JavaFX 17 needs an MP4 container with a compatible H.264/AAC stream."""
        metadata = await self.probe(source_path)
        streams = metadata.get("streams", [])
        video = next((s for s in streams if s.get("codec_type") == "video"), {})
        audio = next((s for s in streams if s.get("codec_type") == "audio"), {})
        compatible_video = video.get("codec_name") == "h264" and video.get("pix_fmt") == "yuv420p"
        if source_path.suffix.lower() == ".mp4" and compatible_video and audio.get("codec_name") == "aac":
            return source_path
        output_path.parent.mkdir(parents=True, exist_ok=True)
        video_options = ["-c:v", "copy"] if compatible_video else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p"]
        await self._run(self._ffmpeg, "-y", "-i", str(source_path), "-map", "0:v:0", "-map", "0:a:0?",
                        *video_options, "-c:a", "aac", "-movflags", "+faststart", str(output_path))
        await self.validate_media_file(output_path, require_video=True, require_audio=True)
        return output_path

    async def extract_wav(self, video_path: Path, output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        await self._run(
            self._ffmpeg,
            "-y",
            "-i",
            str(video_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            str(output_path),
        )
        return output_path

    async def normalize_segment_duration(
        self,
        input_path: Path,
        output_path: Path,
        target_duration: float,
        *,
        actual_duration: float | None = None,
        strict_timing: bool = False,
    ) -> Path:
        if target_duration <= 0:
            raise ValueError("Target segment duration must be greater than zero")
        if actual_duration is None:
            actual_duration = await self.duration(input_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        if actual_duration <= target_duration:
            audio_filter = (
                f"apad=pad_dur={target_duration:.3f},"
                f"atrim=duration={target_duration:.3f}"
            )
        else:
            ratio = actual_duration / target_duration
            if strict_timing:
                filters = []
                while ratio > 2:
                    filters.append("atempo=2.0")
                    ratio /= 2
                filters.append(f"atempo={ratio:.7f}")
                filters.extend([f"apad=pad_dur={target_duration:.3f}", f"atrim=duration={target_duration:.3f}"])
                audio_filter = ",".join(filters)
            elif ratio <= 1.2:
                audio_filter = (
                    f"atempo={ratio:.5f},"
                    f"atrim=duration={target_duration:.3f}"
                )
            else:
                # Natural speech takes priority over forcing a heavily distorted fit.
                audio_filter = "anull"

        await self._run(
            self._ffmpeg,
            "-y",
            "-i",
            str(input_path),
            "-af",
            audio_filter,
            "-ar",
            "24000",
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(output_path),
        )
        return output_path

    async def compose_timeline(
        self,
        segments: list[tuple[Path, float]],
        output_path: Path,
        *,
        batch_size: int = 32,
        work_directory: Path | None = None,
    ) -> Path:
        if not segments:
            raise ValueError("At least one audio segment is required")
        output_path.parent.mkdir(parents=True, exist_ok=True)

        batch_size = max(8, min(64, batch_size))

        async def compose_batch(
            batch: list[tuple[Path, float]], batch_output: Path, codec: str
        ) -> Path:
            input_arguments: list[str] = []
            filters: list[str] = []
            mix_inputs: list[str] = []
            for index, (path, start_time) in enumerate(batch):
                input_arguments.extend(["-i", str(path)])
                delay_ms = max(0, round(start_time * 1000))
                label = f"a{index}"
                filters.append(f"[{index}:a]adelay={delay_ms}:all=1[{label}]")
                mix_inputs.append(f"[{label}]")
            filters.append(
                "".join(mix_inputs)
                + f"amix=inputs={len(batch)}:duration=longest:normalize=0[out]"
            )
            await self._run(
                self._ffmpeg,
                "-y",
                *input_arguments,
                "-filter_complex",
                ";".join(filters),
                "-map",
                "[out]",
                "-ar",
                "24000",
                "-ac",
                "1",
                "-c:a",
                codec,
                str(batch_output),
            )
            return batch_output

        if len(segments) <= batch_size:
            await compose_batch(segments, output_path, "pcm_s16le")
            return output_path

        temporary_directory = work_directory or output_path.parent
        temporary_directory.mkdir(parents=True, exist_ok=True)
        batch_paths: list[Path] = []
        try:
            for batch_index, offset in enumerate(
                range(0, len(segments), batch_size), start=1
            ):
                batch_path = temporary_directory / f"timeline_batch_{batch_index:03d}.flac"
                await compose_batch(
                    segments[offset : offset + batch_size],
                    batch_path,
                    "flac",
                )
                batch_paths.append(batch_path)

            input_arguments: list[str] = []
            mix_inputs: list[str] = []
            for index, path in enumerate(batch_paths):
                input_arguments.extend(["-i", str(path)])
                mix_inputs.append(f"[{index}:a]")
            await self._run(
                self._ffmpeg,
                "-y",
                *input_arguments,
                "-filter_complex",
                "".join(mix_inputs)
                + f"amix=inputs={len(batch_paths)}:duration=longest:normalize=0[out]",
                "-map",
                "[out]",
                "-ar",
                "24000",
                "-ac",
                "1",
                "-c:a",
                "pcm_s16le",
                str(output_path),
            )
        finally:
            for batch_path in batch_paths:
                batch_path.unlink(missing_ok=True)
        return output_path

    async def concatenate_audio(
        self,
        input_paths: list[Path],
        output_path: Path,
    ) -> Path:
        if not input_paths:
            raise ValueError("At least one audio file is required")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        input_arguments: list[str] = []
        filter_inputs: list[str] = []
        for index, path in enumerate(input_paths):
            input_arguments.extend(["-i", str(path)])
            filter_inputs.append(f"[{index}:a]")
        concat_filter = (
            "".join(filter_inputs)
            + f"concat=n={len(input_paths)}:v=0:a=1[out]"
        )
        await self._run(
            self._ffmpeg,
            "-y",
            *input_arguments,
            "-filter_complex",
            concat_filter,
            "-map",
            "[out]",
            "-ar",
            "24000",
            "-ac",
            "1",
            str(output_path),
        )
        return output_path

    async def convert_srt_to_vtt(
        self,
        source_path: Path,
        output_path: Path,
    ) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        await self._run(
            self._ffmpeg,
            "-y",
            "-i",
            str(source_path),
            str(output_path),
        )
        return output_path

    async def mux_video_audio(
        self,
        video_path: Path,
        audio_path: Path,
        output_path: Path,
    ) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        source = await self.video_metadata(video_path)
        if source.codec == "h264":
            video_codec_arguments = ["-c:v", "copy"]
        elif self._video_encoder == "h264_nvenc":
            video_codec_arguments = [
                "-c:v",
                "h264_nvenc",
                "-preset",
                "p4",
                "-tune",
                "hq",
                "-rc",
                "vbr",
                "-cq",
                "23",
                "-b:v",
                "0",
            ]
        else:
            video_codec_arguments = [
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "23",
                "-pix_fmt",
                "yuv420p",
            ]

        async def mux(
            codec_arguments: list[str],
            input_arguments: list[str] | None = None,
        ) -> None:
            await self._run(
                self._ffmpeg,
                "-y",
                *(input_arguments or []),
                "-i",
                str(video_path),
                "-i",
                str(audio_path),
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                *codec_arguments,
                "-c:a",
                "aac",
                "-t",
                f"{source.duration_seconds:.3f}",
                "-movflags",
                "+faststart",
                str(output_path),
            )

        hardware_decode_arguments = (
            ["-hwaccel", "cuda", "-hwaccel_output_format", "cuda"]
            if self._video_encoder == "h264_nvenc" and source.codec != "h264"
            else []
        )
        try:
            await mux(video_codec_arguments, hardware_decode_arguments)
        except MediaProcessingError:
            if self._video_encoder != "h264_nvenc" or source.codec == "h264":
                raise
            try:
                await mux(video_codec_arguments)
            except MediaProcessingError:
                await mux(
                    [
                        "-c:v",
                        "libx264",
                        "-preset",
                        "veryfast",
                        "-crf",
                        "23",
                        "-pix_fmt",
                        "yuv420p",
                    ]
                )
        validation = await self.validate_media_file(
            output_path,
            require_video=True,
            require_audio=True,
        )
        allowed_delta = max(0.5, source.duration_seconds * 0.03)
        if abs(validation.duration_seconds - source.duration_seconds) > allowed_delta:
            raise MediaProcessingError(
                "Generated video duration differs too much from the source"
            )
        return output_path

    async def generate_thumbnail(
        self,
        video_path: Path,
        output_path: Path,
        at_seconds: float = 1.0,
    ) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        await self._run(
            self._ffmpeg,
            "-y",
            "-ss",
            f"{max(0, at_seconds):.3f}",
            "-i",
            str(video_path),
            "-frames:v",
            "1",
            "-q:v",
            "2",
            str(output_path),
        )
        return output_path
