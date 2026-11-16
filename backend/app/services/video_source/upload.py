from pathlib import Path

from fastapi import UploadFile

from app.services.media.file_service import FileService
from app.services.video_source.base import AcquiredMedia, SourceMetadata


class UploadSourceProvider:
    def __init__(self, files: FileService) -> None:
        self._files = files

    async def acquire(self, upload: UploadFile, destination: Path) -> AcquiredMedia:
        saved = await self._files.save_video(upload, destination)
        return AcquiredMedia(
            path=saved.path,
            size=saved.size,
            metadata=SourceMetadata(
                source_type="upload",
                source_platform="Tệp tải lên",
                canonical_url="",
                provider_id=saved.path.name,
                title=upload.filename or "video",
                duration_seconds=None,
                thumbnail_url=None,
                has_video=True,
                has_audio=True,
            ),
        )
