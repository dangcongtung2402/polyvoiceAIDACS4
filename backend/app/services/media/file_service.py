import uuid
from dataclasses import dataclass
from pathlib import Path

import aiofiles
from fastapi import UploadFile

from app.core.config import Settings


@dataclass(frozen=True)
class SavedVideoFile:
    path: Path
    size: int


class FileService:
    VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi"}
    VIDEO_MIME_TYPES = {
        "video/mp4",
        "video/quicktime",
        "video/x-msvideo",
        "video/x-matroska",
        "application/octet-stream",
    }

    def __init__(self, settings: Settings) -> None:
        self._max_size = settings.MAX_VIDEO_SIZE_BYTES

    async def save_video(
        self, upload: UploadFile, directory: Path
    ) -> SavedVideoFile:
        suffix = Path(upload.filename or "").suffix.lower()
        if suffix not in self.VIDEO_EXTENSIONS:
            raise ValueError("Unsupported video file type")
        content_type = (upload.content_type or "").lower()
        if content_type not in self.VIDEO_MIME_TYPES:
            raise ValueError(f"Unsupported video MIME type: {content_type or 'missing'}")

        directory.mkdir(parents=True, exist_ok=True)
        destination = directory / f"original_{uuid.uuid4().hex}{suffix}"
        size = 0
        try:
            async with aiofiles.open(destination, "wb") as output:
                while chunk := await upload.read(1024 * 1024):
                    size += len(chunk)
                    if size > self._max_size:
                        raise ValueError("Video exceeds the 2 GB upload limit")
                    await output.write(chunk)
        except Exception:
            destination.unlink(missing_ok=True)
            raise
        finally:
            await upload.close()

        if size == 0:
            destination.unlink(missing_ok=True)
            raise ValueError("Uploaded video is empty")
        return SavedVideoFile(path=destination, size=size)
