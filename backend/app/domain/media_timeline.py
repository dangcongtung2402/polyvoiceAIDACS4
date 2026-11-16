import math
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AudioSegment:
    audio_path: Path
    start_time: float
    end_time: float
    actual_duration: float | None = None


@dataclass(frozen=True)
class SubtitleSegment:
    start_time: float
    end_time: float
    text: str


def validate_subtitle_segments(segments: list[SubtitleSegment]) -> None:
    if not segments:
        raise ValueError("Cannot generate subtitles without transcript segments")
    previous_start = -1.0
    for index, segment in enumerate(segments, start=1):
        if not math.isfinite(segment.start_time) or not math.isfinite(segment.end_time):
            raise ValueError(f"Subtitle segment {index} has an invalid timestamp")
        if segment.start_time < 0:
            raise ValueError(f"Subtitle segment {index} starts before zero")
        if segment.end_time <= segment.start_time:
            raise ValueError(f"Subtitle segment {index} must end after it starts")
        if segment.start_time < previous_start:
            raise ValueError("Subtitle segments must be ordered by start time")
        if not segment.text.strip():
            raise ValueError(f"Subtitle segment {index} has empty text")
        previous_start = segment.start_time
