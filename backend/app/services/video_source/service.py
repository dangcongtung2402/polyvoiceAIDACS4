from pathlib import Path

from fastapi import UploadFile

from app.services.video_source.base import (
    AcquiredMedia,
    ProgressCallback,
    SourceMetadata,
    UnsupportedSourceError,
)
from app.services.video_source.youtube import YouTubeSourceProvider
from app.services.video_source.upload import UploadSourceProvider


class VideoSourceService:
    def __init__(
        self,
        youtube: YouTubeSourceProvider,
        upload: UploadSourceProvider | None = None,
    ) -> None:
        self._youtube = youtube
        self._upload = upload

    async def analyze(self, url: str) -> SourceMetadata:
        return await self._youtube.analyze(url)

    async def acquire_url(
        self,
        source_type: str,
        url: str,
        destination: Path,
        progress: ProgressCallback | None = None,
    ) -> AcquiredMedia:
        if source_type != "youtube":
            raise UnsupportedSourceError("Nguồn video chưa được hỗ trợ")
        return await self._youtube.acquire(url, destination, progress)

    async def acquire_upload(
        self, upload: UploadFile, destination: Path
    ) -> AcquiredMedia:
        if self._upload is None:
            raise UnsupportedSourceError("Nguồn tải tệp chưa được cấu hình")
        return await self._upload.acquire(upload, destination)
