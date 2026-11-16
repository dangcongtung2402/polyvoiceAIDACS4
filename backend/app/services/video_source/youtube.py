import asyncio
import shutil
from pathlib import Path
from typing import Any, Callable

from app.core.config import Settings
from app.services.video_source.base import (
    AcquiredMedia,
    AcquisitionTimeoutError,
    ProgressCallback,
    ProtectedSourceError,
    SourceLimitExceededError,
    SourceMetadata,
    SourceProgress,
    SourceUnavailableError,
)
from app.services.video_source.url_security import validate_public_youtube_url


def _default_ydl_factory(options: dict[str, Any]):
    from yt_dlp import YoutubeDL

    return YoutubeDL(options)


class YouTubeSourceProvider:
    def __init__(
        self,
        settings: Settings,
        *,
        ydl_factory: Callable[[dict[str, Any]], Any] = _default_ydl_factory,
    ) -> None:
        self._settings = settings
        self._ydl_factory = ydl_factory

    @staticmethod
    def supports(url: str) -> bool:
        try:
            validate_public_youtube_url(url)
            return True
        except Exception:
            return False

    def _base_options(self) -> dict[str, Any]:
        return {
            "noplaylist": True,
            "ignoreconfig": True,
            "quiet": True,
            "no_warnings": True,
            "usenetrc": False,
            "writesubtitles": False,
            "writeautomaticsub": False,
            "writeinfojson": False,
            "writethumbnail": False,
            "retries": self._settings.VIDEO_URL_MAX_RETRIES,
            "fragment_retries": self._settings.VIDEO_URL_MAX_RETRIES,
            "socket_timeout": self._settings.VIDEO_URL_SOCKET_TIMEOUT_SECONDS,
            "max_filesize": self._settings.MAX_VIDEO_SIZE_BYTES,
            "js_runtimes": {self._settings.YTDLP_JS_RUNTIME: {}},
            "remote_components": set(),
        }

    def _metadata_from_info(self, info: dict[str, Any]) -> SourceMetadata:
        if info.get("_type") in {"playlist", "multi_video"} or info.get("entries"):
            raise SourceUnavailableError("Danh sách phát không được hỗ trợ")
        if info.get("is_live") or info.get("live_status") in {
            "is_live",
            "is_upcoming",
            "post_live",
        }:
            raise SourceUnavailableError("Video trực tiếp không được hỗ trợ")
        availability = str(info.get("availability") or "public").lower()
        if availability not in {"public", "unlisted"}:
            raise ProtectedSourceError("Video không ở trạng thái công khai")
        if int(info.get("age_limit") or 0) > 0:
            raise ProtectedSourceError("Video giới hạn độ tuổi không được hỗ trợ")

        validated = validate_public_youtube_url(
            str(info.get("webpage_url") or info.get("original_url") or "")
        )
        duration = float(info["duration"]) if info.get("duration") is not None else None
        if duration is not None and duration > self._settings.MAX_VIDEO_DURATION_SECONDS:
            raise SourceLimitExceededError("Video vượt quá giới hạn 60 phút")
        approx = info.get("filesize") or info.get("filesize_approx")
        approx_size = int(approx) if approx is not None else None
        if approx_size is not None and approx_size > self._settings.MAX_VIDEO_SIZE_BYTES:
            raise SourceLimitExceededError("Video vượt quá giới hạn dung lượng 2 GiB")

        formats = info.get("formats") or []
        has_video = any(item.get("vcodec") not in {None, "none"} for item in formats)
        has_audio = any(item.get("acodec") not in {None, "none"} for item in formats)
        if not has_video or not has_audio:
            raise SourceUnavailableError("Video phải có cả hình ảnh và âm thanh")
        return SourceMetadata(
            source_type="youtube",
            source_platform="YouTube",
            canonical_url=validated.canonical_url,
            provider_id=str(info.get("id") or validated.provider_id),
            title=str(info.get("title") or "Video YouTube").strip()[:255],
            duration_seconds=duration,
            thumbnail_url=str(info["thumbnail"]) if info.get("thumbnail") else None,
            has_video=has_video,
            has_audio=has_audio,
            filesize_approx=approx_size,
        )

    def _analyze_sync(self, canonical_url: str) -> SourceMetadata:
        try:
            with self._ydl_factory(self._base_options()) as ydl:
                info = ydl.extract_info(canonical_url, download=False)
            if not isinstance(info, dict):
                raise SourceUnavailableError("Không đọc được thông tin video")
            return self._metadata_from_info(info)
        except (SourceUnavailableError, ProtectedSourceError, SourceLimitExceededError):
            raise
        except Exception as error:
            raise SourceUnavailableError("Không thể truy cập video YouTube công khai") from error

    async def analyze(self, url: str) -> SourceMetadata:
        validated = validate_public_youtube_url(url)
        try:
            return await asyncio.wait_for(
                asyncio.to_thread(self._analyze_sync, validated.canonical_url),
                timeout=self._settings.VIDEO_URL_ANALYZE_TIMEOUT_SECONDS,
            )
        except TimeoutError as error:
            raise AcquisitionTimeoutError("Hết thời gian phân tích video") from error

    @staticmethod
    def _clean_destination(destination: Path) -> None:
        if not destination.exists():
            return
        for child in destination.iterdir():
            if child.is_dir():
                shutil.rmtree(child, ignore_errors=True)
            else:
                child.unlink(missing_ok=True)

    @staticmethod
    def _download_path(info: dict[str, Any], destination: Path) -> Path | None:
        requested = info.get("requested_downloads") or []
        for item in reversed(requested):
            if item.get("filepath"):
                candidate = Path(item["filepath"])
                if candidate.is_file():
                    return candidate
        for candidate in destination.glob("source.*"):
            if candidate.is_file() and not candidate.name.endswith((".part", ".ytdl")):
                return candidate
        return None

    def _acquire_sync(
        self,
        canonical_url: str,
        destination: Path,
        progress: ProgressCallback | None,
    ) -> AcquiredMedia:
        destination.mkdir(parents=True, exist_ok=True)

        def progress_hook(data: dict[str, Any]) -> None:
            downloaded = int(data.get("downloaded_bytes") or 0)
            if downloaded > self._settings.MAX_VIDEO_SIZE_BYTES:
                raise SourceLimitExceededError("Video vượt quá giới hạn dung lượng 2 GiB")
            if progress and data.get("status") == "downloading":
                total = data.get("total_bytes") or data.get("total_bytes_estimate")
                progress(
                    SourceProgress(
                        downloaded_bytes=downloaded,
                        total_bytes=int(total) if total else None,
                    )
                )

        options = self._base_options() | {
            "format": "bestvideo*+bestaudio/best",
            "merge_output_format": "mp4",
            "outtmpl": str(destination / "source.%(ext)s"),
            "progress_hooks": [progress_hook],
        }
        try:
            with self._ydl_factory(options) as ydl:
                info = ydl.extract_info(canonical_url, download=True)
            if not isinstance(info, dict):
                raise SourceUnavailableError("Không tải được video")
            metadata = self._metadata_from_info(info)
            path = self._download_path(info, destination)
            if path is None:
                raise SourceUnavailableError("Không tìm thấy tệp video đã tải")
            size = path.stat().st_size
            if size <= 0:
                raise SourceUnavailableError("Tệp video tải về bị rỗng")
            if size > self._settings.MAX_VIDEO_SIZE_BYTES:
                raise SourceLimitExceededError("Video vượt quá giới hạn dung lượng 2 GiB")
            return AcquiredMedia(path=path, size=size, metadata=metadata)
        except (SourceUnavailableError, ProtectedSourceError, SourceLimitExceededError):
            self._clean_destination(destination)
            raise
        except Exception as error:
            self._clean_destination(destination)
            raise SourceUnavailableError("Không thể tải video YouTube công khai") from error

    async def acquire(
        self,
        url: str,
        destination: Path,
        progress: ProgressCallback | None = None,
    ) -> AcquiredMedia:
        validated = validate_public_youtube_url(url)
        try:
            return await asyncio.wait_for(
                asyncio.to_thread(
                    self._acquire_sync,
                    validated.canonical_url,
                    destination,
                    progress,
                ),
                timeout=self._settings.VIDEO_URL_ACQUIRE_TIMEOUT_SECONDS,
            )
        except TimeoutError as error:
            self._clean_destination(destination)
            raise AcquisitionTimeoutError("Hết thời gian tải video") from error
