import asyncio
from pathlib import Path

from app.domain.media_timeline import AudioSegment
from app.services.media import FFmpegService


class SynchronizationService:
    def __init__(self, ffmpeg: FFmpegService) -> None:
        self._ffmpeg = ffmpeg

    async def synchronize(
        self,
        segments: list[AudioSegment],
        work_directory: Path,
        output_path: Path,
        max_concurrency: int = 4,
        batch_size: int = 32,
        strict_timing: bool = False,
    ) -> Path:
        if not segments:
            raise ValueError("At least one TTS segment is required")

        limit = asyncio.Semaphore(max(1, max_concurrency))

        async def normalize(
            index: int, segment: AudioSegment
        ) -> tuple[int, Path, float]:
            target_duration = segment.end_time - segment.start_time
            normalized_path = work_directory / f"synced_segment_{index:03d}.wav"
            async with limit:
                options = {"strict_timing": True} if strict_timing else {}
                await self._ffmpeg.normalize_segment_duration(
                    segment.audio_path,
                    normalized_path,
                    target_duration,
                    actual_duration=segment.actual_duration,
                    **options,
                )
            return index, normalized_path, segment.start_time

        normalized = await asyncio.gather(
            *(
                normalize(index, segment)
                for index, segment in enumerate(segments, start=1)
            )
        )
        timeline_segments = [
            (path, start_time)
            for _, path, start_time in sorted(normalized, key=lambda item: item[0])
        ]

        return await self._ffmpeg.compose_timeline(
            timeline_segments,
            output_path,
            batch_size=batch_size,
            work_directory=work_directory,
        )
