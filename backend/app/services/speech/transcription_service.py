import asyncio
import inspect
import math
import os
import sys
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Awaitable, Callable

from app.core.config import settings
from app.core.exceptions import TranscriptionError


_CUDA_DLL_HANDLES: list[Any] = []


def _configure_cuda_dll_search_path() -> None:
    """Expose pip-installed NVIDIA DLLs to CTranslate2 on Windows."""
    if settings.WHISPER_DEVICE != "cuda" or sys.platform != "win32":
        return
    if _CUDA_DLL_HANDLES:
        return
    site_packages = Path(sys.prefix) / "Lib" / "site-packages" / "nvidia"
    dll_directories: list[str] = []
    for package in ("cublas", "cudnn", "cuda_nvrtc"):
        dll_directory = site_packages / package / "bin"
        if dll_directory.is_dir():
            dll_directories.append(str(dll_directory))
            _CUDA_DLL_HANDLES.append(os.add_dll_directory(str(dll_directory)))
    if dll_directories:
        os.environ["PATH"] = os.pathsep.join(
            [*dll_directories, os.environ.get("PATH", "")]
        )


_configure_cuda_dll_search_path()

from faster_whisper import WhisperModel  # noqa: E402


@dataclass(frozen=True)
class TranscriptSegment:
    start_time: float
    end_time: float
    text: str
    confidence: float | None = None


@dataclass(frozen=True)
class TranscriptionResult:
    detected_language: str
    segments: list[TranscriptSegment]

    def as_dict(self) -> dict[str, Any]:
        return {
            "detected_language": self.detected_language,
            "segments": [asdict(segment) for segment in self.segments],
        }


@lru_cache(maxsize=1)
def get_whisper_model() -> WhisperModel:
    """Load the configured local model once per backend process."""
    _configure_cuda_dll_search_path()
    return WhisperModel(
        settings.WHISPER_MODEL,
        device=settings.WHISPER_DEVICE,
        compute_type=settings.WHISPER_COMPUTE_TYPE,
    )


class TranscriptionService:
    async def transcribe(
        self,
        audio_path: Path,
        source_language: str | None = None,
        progress_callback: Callable[[float], Awaitable[None] | None] | None = None,
    ) -> TranscriptionResult:
        if not audio_path.is_file():
            raise ValueError(f"Audio file does not exist: {audio_path}")

        loop = asyncio.get_running_loop()
        progress_queue: asyncio.Queue[float] = asyncio.Queue()

        def run() -> TranscriptionResult:
            model = get_whisper_model()
            generated_segments, info = model.transcribe(
                str(audio_path),
                language=source_language,
                vad_filter=True,
                beam_size=settings.WHISPER_BEAM_SIZE,
                condition_on_previous_text=False,
            )
            duration = float(getattr(info, "duration", 0.0) or 0.0)
            segments: list[TranscriptSegment] = []
            for item in generated_segments:
                average_log_probability = getattr(item, "avg_logprob", None)
                confidence = None
                if average_log_probability is not None:
                    confidence = round(
                        max(0.0, min(1.0, math.exp(average_log_probability))),
                        4,
                    )
                text = item.text.strip()
                if text:
                    segments.append(
                        TranscriptSegment(
                            start_time=round(item.start, 3),
                            end_time=round(item.end, 3),
                            text=text,
                            confidence=confidence,
                        )
                    )
                if progress_callback and duration > 0:
                    progress = max(0.0, min(1.0, float(item.end) / duration))
                    loop.call_soon_threadsafe(progress_queue.put_nowait, progress)
            if progress_callback:
                loop.call_soon_threadsafe(progress_queue.put_nowait, 1.0)
            return TranscriptionResult(
                detected_language=info.language,
                segments=segments,
            )

        try:
            worker = asyncio.create_task(asyncio.to_thread(run))
            if progress_callback:
                while not worker.done():
                    try:
                        progress = await asyncio.wait_for(
                            progress_queue.get(), timeout=0.5
                        )
                    except TimeoutError:
                        continue
                    callback_result = progress_callback(progress)
                    if inspect.isawaitable(callback_result):
                        await callback_result
            result = await worker
            if progress_callback:
                latest_progress = None
                while not progress_queue.empty():
                    latest_progress = progress_queue.get_nowait()
                if latest_progress is not None:
                    callback_result = progress_callback(latest_progress)
                    if inspect.isawaitable(callback_result):
                        await callback_result
            return result
        except Exception as error:
            raise TranscriptionError(
                f"Local faster-whisper transcription failed: {error}"
            ) from error
