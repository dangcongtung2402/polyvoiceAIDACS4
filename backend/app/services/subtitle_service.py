from dataclasses import dataclass
import math
from pathlib import Path

import aiofiles

from app.services.media import FFmpegService


@dataclass(frozen=True)
class SubtitleSegment:
    start_time: float
    end_time: float
    text: str


@dataclass(frozen=True)
class SubtitleFiles:
    srt_path: Path
    vtt_path: Path


def _srt_timestamp(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, milliseconds = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{whole_seconds:02d},{milliseconds:03d}"


class SubtitleService:
    def __init__(self, ffmpeg: FFmpegService) -> None:
        self._ffmpeg = ffmpeg

    async def generate(
        self,
        *,
        segments: list[SubtitleSegment],
        language_code: str,
        output_directory: Path,
    ) -> SubtitleFiles:
        if not segments:
            raise ValueError("Cannot generate subtitles without transcript segments")
        previous_start = -1.0
        for index, segment in enumerate(segments, start=1):
            if not math.isfinite(segment.start_time) or not math.isfinite(
                segment.end_time
            ):
                raise ValueError(f"Subtitle segment {index} has an invalid timestamp")
            if segment.start_time < 0:
                raise ValueError(f"Subtitle segment {index} starts before zero")
            if segment.end_time <= segment.start_time:
                raise ValueError(
                    f"Subtitle segment {index} must end after it starts"
                )
            if segment.start_time < previous_start:
                raise ValueError("Subtitle segments must be ordered by start time")
            if not segment.text.strip():
                raise ValueError(f"Subtitle segment {index} has empty text")
            previous_start = segment.start_time
        output_directory.mkdir(parents=True, exist_ok=True)
        srt_path = output_directory / f"{language_code}.srt"
        vtt_path = output_directory / f"{language_code}.vtt"
        blocks = [
            (
                f"{index}\n"
                f"{_srt_timestamp(segment.start_time)} --> "
                f"{_srt_timestamp(segment.end_time)}\n"
                f"{segment.text.strip()}\n"
            )
            for index, segment in enumerate(segments, start=1)
        ]
        async with aiofiles.open(srt_path, "w", encoding="utf-8") as output:
            await output.write("\n".join(blocks))
        await self._ffmpeg.convert_srt_to_vtt(srt_path, vtt_path)
        return SubtitleFiles(srt_path=srt_path, vtt_path=vtt_path)
