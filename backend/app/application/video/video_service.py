import uuid
import logging
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import MediaProcessingError
from app.core.language_config import normalize_language
from app.models import AudioTrack, ProcessingJob, User, Video, VideoTargetLanguage
from app.repositories import VideoRepository
from app.schemas.dubbing import TargetLanguageRequest
from app.schemas.video import (
    AudioTrackResponse,
    SubtitleTrackResponse,
    VideoCreatedResponse,
    VideoDetailResponse,
    VideoListItemResponse,
    VideoResultResponse,
    VideoTargetResponse,
)
from app.services.media import FFmpegService, FileService
from app.services.tts import VoiceService
from app.services.tts.base import Voice
from app.services.video_source import AcquiredMedia, SourceMetadata
from app.utils.file_utils import media_url
from app.utils.storage_utils import remove_storage_tree, storage_tree_size


logger = logging.getLogger(__name__)


class VideoService:
    def __init__(
        self,
        *,
        settings: Settings,
        files: FileService,
        ffmpeg: FFmpegService,
        voices: VoiceService,
    ) -> None:
        self._settings = settings
        self._files = files
        self._ffmpeg = ffmpeg
        self._voices = voices

    async def create(
        self,
        *,
        db: Session,
        upload: UploadFile,
        title: str,
        source_language: str,
        targets: list[TargetLanguageRequest],
        user: User,
    ) -> Video:
        normalized_title = title.strip()
        if not normalized_title:
            raise ValueError("Video title is required")
        normalized_source = normalize_language(source_language, allow_auto=True)
        if normalized_source != "auto" and any(
            target.language_code == normalized_source for target in targets
        ):
            raise ValueError("Target language must differ from source language")

        video_id = uuid.uuid4()
        video_directory = self._settings.STORAGE_ROOT / "videos" / str(video_id)
        saved = None
        thumbnail_path = None
        try:
            saved = await self._files.save_video(upload, video_directory)
            try:
                metadata = await self._ffmpeg.video_metadata(saved.path)
            except MediaProcessingError as error:
                raise ValueError(
                    "Uploaded file could not be read as a valid video"
                ) from error
            if metadata.duration_seconds > self._settings.MAX_VIDEO_DURATION_SECONDS:
                raise ValueError("Video exceeds the 60 minute duration limit")

            thumbnail_path = (
                self._settings.STORAGE_ROOT
                / "thumbnails"
                / str(video_id)
                / "thumbnail.jpg"
            )
            await self._ffmpeg.generate_thumbnail(
                saved.path,
                thumbnail_path,
                at_seconds=min(1.0, metadata.duration_seconds / 2),
            )

            resolved_targets: list[tuple[TargetLanguageRequest, Voice]] = []
            for target in targets:
                voice = await self._voices.resolve_voice(
                    target.language_code,
                    target.voice_id,
                )
                resolved_targets.append((target, voice))

            video = Video(
                id=video_id,
                user_id=user.id,
                title=normalized_title,
                original_filename=upload.filename or "video",
                source_path=str(saved.path),
                source_type="upload",
                source_platform="Tệp tải lên",
                source_language=normalized_source,
                duration_seconds=metadata.duration_seconds,
                file_size=saved.size,
                width=metadata.width,
                height=metadata.height,
                codec=metadata.codec,
                fps=metadata.fps,
                thumbnail_path=str(thumbnail_path),
                status="uploaded",
                overall_progress=5,
                current_step="Sẵn sàng xử lý",
            )
            for target, voice in resolved_targets:
                video.target_languages.append(
                    VideoTargetLanguage(
                        target_language=target.language_code,
                        voice_provider="azure-speech",
                        voice_id=voice.id,
                        voice_display_name=voice.display_name,
                        speech_rate=target.speech_rate,
                        generate_subtitle=target.generate_subtitle,
                        status="pending",
                        progress=0,
                    )
                )
            video.audio_tracks.append(
                AudioTrack(
                    language_code=normalized_source,
                    is_original=True,
                    video_path=str(saved.path),
                    status="ready",
                )
            )
            video.processing_jobs.append(ProcessingJob(
                status="pending",
                progress=0,
                current_step="Sẵn sàng xử lý",
            ))
            repository = VideoRepository(db)
            repository.add(video)
            repository.commit()
            repository.refresh(video)
            return repository.get(video.id) or video
        except Exception:
            db.rollback()
            cleanup_paths = [video_directory]
            if thumbnail_path:
                cleanup_paths.append(thumbnail_path.parent)
            for cleanup_path in cleanup_paths:
                try:
                    remove_storage_tree(cleanup_path, self._settings.STORAGE_ROOT)
                except OSError:
                    logger.exception(
                        "Could not clean failed upload artifact",
                        extra={
                            "video_id": str(video_id),
                            "cleanup_path": str(cleanup_path),
                        },
                    )
            logger.info(
                "Cleaned failed upload artifacts",
                extra={"video_id": str(video_id)},
            )
            raise

    @staticmethod
    def _validate_request(
        title: str,
        source_language: str,
        targets: list[TargetLanguageRequest],
    ) -> tuple[str, str]:
        normalized_title = title.strip()
        if not normalized_title:
            raise ValueError("Video title is required")
        normalized_source = normalize_language(source_language, allow_auto=True)
        if normalized_source != "auto" and any(
            target.language_code == normalized_source for target in targets
        ):
            raise ValueError("Target language must differ from source language")
        return normalized_title, normalized_source

    async def register_url_video(
        self,
        *,
        db: Session,
        metadata: SourceMetadata,
        title: str,
        source_language: str,
        targets: list[TargetLanguageRequest],
        user: User,
    ) -> Video:
        normalized_title, normalized_source = self._validate_request(
            title, source_language, targets
        )
        resolved_targets: list[tuple[TargetLanguageRequest, Voice]] = []
        for target in targets:
            voice = await self._voices.resolve_voice(
                target.language_code,
                target.voice_id,
            )
            resolved_targets.append((target, voice))

        video = Video(
            id=uuid.uuid4(),
            user_id=user.id,
            title=normalized_title,
            original_filename=f"youtube-{metadata.provider_id}",
            source_path="",
            source_type=metadata.source_type,
            source_url=metadata.canonical_url,
            source_platform=metadata.source_platform,
            source_language=normalized_source,
            duration_seconds=metadata.duration_seconds,
            file_size=metadata.filesize_approx or 0,
            status="pending",
            overall_progress=0,
            current_step="Sẵn sàng lấy nguồn video",
        )
        for target, voice in resolved_targets:
            video.target_languages.append(
                VideoTargetLanguage(
                    target_language=target.language_code,
                    voice_provider="azure-speech",
                    voice_id=voice.id,
                    voice_display_name=voice.display_name,
                    speech_rate=target.speech_rate,
                    generate_subtitle=target.generate_subtitle,
                    status="pending",
                    progress=0,
                )
            )
        video.processing_jobs.append(
            ProcessingJob(
                status="pending",
                progress=0,
                current_step="Sẵn sàng lấy nguồn video",
            )
        )
        repository = VideoRepository(db)
        try:
            repository.add(video)
            repository.commit()
            repository.refresh(video)
            return repository.get(video.id) or video
        except Exception:
            db.rollback()
            raise

    async def attach_acquired_media(
        self,
        *,
        db: Session,
        video: Video,
        acquired: AcquiredMedia,
    ) -> Video:
        path = acquired.path.resolve()
        storage_root = self._settings.STORAGE_ROOT.resolve()
        try:
            path.relative_to(storage_root)
        except ValueError as error:
            raise ValueError("Acquired media is outside application storage") from error
        if not path.is_file() or path.stat().st_size <= 0:
            raise ValueError("Acquired video file is missing or empty")

        try:
            await self._ffmpeg.validate_media_file(
                path,
                require_video=True,
                require_audio=True,
            )
            metadata = await self._ffmpeg.video_metadata(path)
            if metadata.duration_seconds > self._settings.MAX_VIDEO_DURATION_SECONDS:
                raise ValueError("Video exceeds the 60 minute duration limit")
            if acquired.size > self._settings.MAX_VIDEO_SIZE_BYTES:
                raise ValueError("Video exceeds the 2 GB upload limit")
            thumbnail_path = (
                self._settings.STORAGE_ROOT
                / "thumbnails"
                / str(video.id)
                / "thumbnail.jpg"
            )
            await self._ffmpeg.generate_thumbnail(
                path,
                thumbnail_path,
                at_seconds=min(1.0, metadata.duration_seconds / 2),
            )
            video.source_path = str(path)
            video.original_filename = path.name
            video.duration_seconds = metadata.duration_seconds
            video.file_size = acquired.size
            video.width = metadata.width
            video.height = metadata.height
            video.codec = metadata.codec
            video.fps = metadata.fps
            video.thumbnail_path = str(thumbnail_path)
            if not any(track.is_original for track in video.audio_tracks):
                video.audio_tracks.append(
                    AudioTrack(
                        language_code=video.source_language,
                        is_original=True,
                        video_path=str(path),
                        status="ready",
                    )
                )
            db.commit()
            db.refresh(video)
            return VideoRepository(db).get(video.id) or video
        except Exception:
            db.rollback()
            raise

    def delete(self, *, db: Session, video: Video) -> int:
        if video.status in {"queued", "processing"}:
            raise RuntimeError("Không thể xóa video đang được xử lý")

        video_id = str(video.id)
        directories = [
            self._settings.STORAGE_ROOT / name / video_id
            for name in ("videos", "outputs", "subtitles", "thumbnails", "work")
        ]
        freed_bytes = sum(
            storage_tree_size(path, self._settings.STORAGE_ROOT) for path in directories
        )
        VideoRepository(db).delete(video)
        for path in directories:
            try:
                remove_storage_tree(path, self._settings.STORAGE_ROOT)
            except OSError:
                logger.exception(
                    "Could not remove deleted video artifacts",
                    extra={"video_id": video_id, "cleanup_path": str(path)},
                )
        return freed_bytes

    @staticmethod
    def target_response(target: VideoTargetLanguage) -> VideoTargetResponse:
        return VideoTargetResponse(
            language_code=target.target_language,
            voice_id=target.voice_id,
            voice_display_name=target.voice_display_name,
            speech_rate=target.speech_rate,
            generate_subtitle=target.generate_subtitle,
            status=target.status,
            progress=target.progress,
            current_step=target.current_step,
            error_message=target.error_message,
        )

    def created_response(self, video: Video) -> VideoCreatedResponse:
        return VideoCreatedResponse(
            id=str(video.id),
            title=video.title,
            status=video.status,
            source_language=video.source_language,
            duration_seconds=video.duration_seconds or 0,
            file_size=video.file_size,
            thumbnail_url=media_url(video.thumbnail_path),
            source_type=video.source_type,
            source_platform=video.source_platform,
            targets=[self.target_response(item) for item in video.target_languages],
        )

    def list_response(self, video: Video) -> VideoListItemResponse:
        return VideoListItemResponse(
            id=str(video.id),
            title=video.title,
            status=video.status,
            source_language=video.source_language,
            detected_language=video.detected_language,
            duration_seconds=video.duration_seconds or 0,
            file_size=video.file_size,
            thumbnail_url=media_url(video.thumbnail_path),
            source_type=video.source_type,
            source_platform=video.source_platform,
            original_video_url=media_url(video.source_path) or "",
            overall_progress=video.overall_progress,
            current_step=video.current_step,
            created_at=video.created_at,
            target_languages=[item.target_language for item in video.target_languages],
        )

    def detail_response(self, video: Video) -> VideoDetailResponse:
        base = self.list_response(video).model_dump()
        return VideoDetailResponse(
            **base,
            width=video.width,
            height=video.height,
            codec=video.codec,
            fps=video.fps,
            error_message=video.error_message,
            targets=[self.target_response(item) for item in video.target_languages],
        )

    def result_response(self, video: Video) -> VideoResultResponse:
        return VideoResultResponse(
            id=str(video.id),
            title=video.title,
            status=video.status,
            source_language=video.source_language,
            detected_language=video.detected_language,
            duration_seconds=video.duration_seconds or 0,
            file_size=video.file_size,
            width=video.width,
            height=video.height,
            thumbnail_url=media_url(video.thumbnail_path),
            source_type=video.source_type,
            source_platform=video.source_platform,
            created_at=video.created_at,
            audio_tracks=[
                AudioTrackResponse(
                    language_code=track.language_code,
                    is_original=track.is_original,
                    voice_id=track.voice_id,
                    voice_display_name=track.voice_display_name,
                    video_url=media_url(track.video_path) or "",
                )
                for track in video.audio_tracks
                if track.status == "ready"
                and Path(track.video_path).is_file()
                and Path(track.video_path).stat().st_size > 0
            ],
            subtitle_tracks=[
                SubtitleTrackResponse(
                    language_code=track.language_code,
                    is_original=track.is_original,
                    url=media_url(track.vtt_path) or "",
                    srt_url=media_url(track.srt_path) or "",
                )
                for track in video.subtitle_tracks
                if track.status == "ready"
                and Path(track.vtt_path).is_file()
                and Path(track.vtt_path).stat().st_size > 0
            ],
        )
