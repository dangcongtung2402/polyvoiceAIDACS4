from dataclasses import dataclass
from pathlib import Path
from typing import Awaitable, Callable, Protocol


class VideoSourceError(Exception):
    """Base error safe for mapping to a sanitized public API message."""


class InvalidSourceUrlError(VideoSourceError):
    pass


class UnsupportedSourceError(VideoSourceError):
    pass


class SourceUnavailableError(VideoSourceError):
    pass


class ProtectedSourceError(VideoSourceError):
    pass


class AcquisitionTimeoutError(VideoSourceError):
    pass


class SourceLimitExceededError(VideoSourceError):
    pass


class InvalidAcquiredMediaError(VideoSourceError):
    pass


@dataclass(frozen=True, slots=True)
class SourceMetadata:
    source_type: str
    source_platform: str
    canonical_url: str
    provider_id: str
    title: str
    duration_seconds: float | None
    thumbnail_url: str | None
    has_video: bool
    has_audio: bool
    filesize_approx: int | None = None


@dataclass(frozen=True, slots=True)
class SourceProgress:
    downloaded_bytes: int
    total_bytes: int | None = None

    @property
    def percent(self) -> int | None:
        if not self.total_bytes or self.total_bytes <= 0:
            return None
        return max(0, min(100, round(self.downloaded_bytes * 100 / self.total_bytes)))


@dataclass(frozen=True, slots=True)
class AcquiredMedia:
    path: Path
    size: int
    metadata: SourceMetadata


ProgressCallback = Callable[[SourceProgress], None]


class VideoSourceProvider(Protocol):
    def supports(self, url: str) -> bool: ...

    def analyze(self, url: str) -> Awaitable[SourceMetadata]: ...

    def acquire(
        self,
        url: str,
        destination: Path,
        progress: ProgressCallback | None = None,
    ) -> Awaitable[AcquiredMedia]: ...
