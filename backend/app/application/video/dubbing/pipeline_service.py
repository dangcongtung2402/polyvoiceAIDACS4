import uuid
import logging
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.language_config import normalize_language, whisper_language_code
from app.models import SubtitleTrack, TranscriptSegmentModel
from app.repositories import (
    ProcessingRepository,
    TranscriptRepository,
    VideoRepository,
)
from app.application.video.dubbing.target_processing_service import TargetProcessingService
from app.domain.media_timeline import SubtitleSegment
from app.services.media import FFmpegService
from app.services.speech import TranscriptionService
from app.services.subtitle_service import SubtitleService
from app.utils.storage_utils import remove_storage_tree
from app.ai.service import AIService, TranscriptContextSegment


logger = logging.getLogger(__name__)


class DubbingPipelineService:
    """Orchestrates common and per-language services without provider logic."""

    def __init__(
        self,
        *,
        settings: Settings,
        ffmpeg: FFmpegService,
        transcription: TranscriptionService,
        subtitles: SubtitleService,
        targets: TargetProcessingService,
        correction: AIService | None = None,
    ) -> None:
        self._settings = settings
        self._ffmpeg = ffmpeg
        self._transcription = transcription
        self._subtitles = subtitles
        self._targets = targets
        self._correction = correction

    async def process(self, *, db: Session, video_id: uuid.UUID, reuse_transcript: bool = False) -> None:
        videos = VideoRepository(db)
        processing = ProcessingRepository(db)
        video = videos.get(video_id)
        if video is None:
            raise ValueError(f"Video not found: {video_id}")

        work_directory = self._settings.STORAGE_ROOT / "work" / str(video.id)

        try:
            logger.info(
                "Video pipeline started",
                extra={"video_id": str(video.id), "job_type": "dubbing"},
            )
            processing.update_video(
                video,
                status="processing",
                progress=max(video.overall_progress, 5),
                current_step="Đang chuẩn bị video",
                error_message=None,
            )
            processing.commit()

            output_directory = self._settings.STORAGE_ROOT / "outputs" / str(video.id)
            subtitle_directory = self._settings.STORAGE_ROOT / "subtitles" / str(video.id)
            work_directory.mkdir(parents=True, exist_ok=True)
            output_directory.mkdir(parents=True, exist_ok=True)

            if reuse_transcript:
                transcript_models = TranscriptRepository(db).list_transcript(video.id)
                if not transcript_models:
                    raise ValueError("A transcript is required for regeneration")
                detected_language = normalize_language(video.detected_language or video.source_language)
            else:
                processing.update_video(
                    video,
                    progress=10,
                    current_step="Đang tách âm thanh",
                )
                processing.commit()
                wav_path = await self._ffmpeg.extract_wav(
                    Path(video.source_path),
                    work_directory / "original.wav",
                )
                processing.update_video(
                    video,
                    progress=15,
                    current_step="Đang nhận dạng giọng nói",
                )
                processing.commit()

                last_transcription_progress = 15

                async def update_transcription_progress(fraction: float) -> None:
                    nonlocal last_transcription_progress
                    overall = min(34, 15 + round(fraction * 19))
                    if overall <= last_transcription_progress or (
                        overall < 34 and overall - last_transcription_progress < 2
                    ):
                        return
                    last_transcription_progress = overall
                    processing.update_video(
                        video,
                        status="processing",
                        progress=overall,
                        current_step=(
                            "Đang nhận dạng giọng nói "
                            f"({min(100, round(fraction * 100))}%)"
                        ),
                    )
                    processing.commit()

                transcript = await self._transcription.transcribe(
                    wav_path,
                    source_language=(
                        None
                        if video.source_language == "auto"
                        else whisper_language_code(video.source_language)
                    ),
                    progress_callback=update_transcription_progress,
                )
                if not transcript.segments:
                    raise ValueError("Whisper did not detect any speech segments")
                detected_language = normalize_language(transcript.detected_language)
                video.detected_language = detected_language
                for track in video.audio_tracks:
                    if track.is_original:
                        track.language_code = detected_language

                transcript_models = [
                    TranscriptSegmentModel(
                        video_id=video.id,
                        segment_index=index,
                        start_time=segment.start_time,
                        end_time=segment.end_time,
                        text=segment.text,
                        confidence=segment.confidence,
                    )
                    for index, segment in enumerate(transcript.segments, start=1)
                ]
                TranscriptRepository(db).replace_transcript(video.id, transcript_models)
                if self._correction:
                    processing.update_video(video, progress=35, current_step="Đang hiệu chỉnh phụ đề bằng AI")
                    processing.commit()
                    corrected = await self._correction.correct([
                        TranscriptContextSegment(item.segment_index, item.start_time, item.end_time, item.text)
                        for item in transcript_models
                    ])
                    for item in transcript_models:
                        item.corrected_text = corrected[item.segment_index]
                    processing.commit()

            should_generate_subtitles = any(
                target.generate_subtitle for target in video.target_languages
            )
            if should_generate_subtitles:
                processing.update_video(
                    video,
                    progress=35,
                    current_step="Đang tạo phụ đề nguồn",
                )
                processing.commit()
                source_subtitles = await self._subtitles.generate(
                    segments=[
                        SubtitleSegment(
                            start_time=item.start_time,
                            end_time=item.end_time,
                            text=item.corrected_text or item.text,
                        )
                        for item in transcript_models
                    ],
                    language_code=detected_language,
                    output_directory=subtitle_directory / uuid.uuid4().hex,
                )
                db.execute(delete(SubtitleTrack).where(
                    SubtitleTrack.video_id == video.id, SubtitleTrack.is_original.is_(True)))
                db.add(
                    SubtitleTrack(
                        video_id=video.id,
                        language_code=detected_language,
                        is_original=True,
                        srt_path=str(source_subtitles.srt_path),
                        vtt_path=str(source_subtitles.vtt_path),
                        status="ready",
                    )
                )
            else:
                db.execute(delete(SubtitleTrack).where(
                    SubtitleTrack.video_id == video.id, SubtitleTrack.is_original.is_(True)))
                for extension in ("srt", "vtt"):
                    (subtitle_directory / f"{detected_language}.{extension}").unlink(
                        missing_ok=True
                    )
            processing.update_video(
                video,
                progress=45,
                current_step="Đang xử lý các ngôn ngữ đích",
            )
            processing.commit()

            for target_id in [item.id for item in video.target_languages]:
                video = videos.get(video_id)
                target = next(
                    item for item in video.target_languages if item.id == target_id
                )
                try:
                    logger.info(
                        "Target language processing started",
                        extra={
                            "video_id": str(video.id),
                            "language_code": target.target_language,
                            "job_type": "target_language",
                        },
                    )
                    await self._targets.process(
                        db=db,
                        video=video,
                        target=target,
                        transcript_segments=TranscriptRepository(db).list_transcript(
                            video.id
                        ),
                        source_language=detected_language,
                        work_directory=work_directory,
                        output_directory=output_directory,
                        subtitle_directory=subtitle_directory,
                    )
                except Exception as error:
                    logger.exception(
                        "Target language processing failed",
                        extra={
                            "video_id": str(video.id),
                            "language_code": target.target_language,
                            "job_type": "target_language",
                        },
                    )
                    db.rollback()
                    video = videos.get(video_id)
                    target = next(
                        item for item in video.target_languages if item.id == target_id
                    )
                    ProcessingRepository.update_target(
                        target,
                        status="failed",
                        progress=target.progress,
                        current_step="Xử lý thất bại",
                        error_message=str(error),
                    )
                    processing.commit()

            video = videos.get(video_id)
            completed_count = sum(
                item.status == "completed" for item in video.target_languages
            )
            if completed_count == len(video.target_languages):
                final_status = "completed"
            elif completed_count:
                final_status = "partially_completed"
            else:
                final_status = "failed"
            failed_targets = [item for item in video.target_languages if item.status == "failed"]
            failure_details = "; ".join(
                f"{item.target_language}: {item.error_message or 'Xử lý thất bại'}"
                for item in failed_targets
            )[:2000]
            processing.update_video(
                video,
                status=final_status,
                progress=(min(99, video.overall_progress) if final_status == "failed" else 100),
                current_step=(
                    "Hoàn thành"
                    if final_status == "completed"
                    else (
                        "Hoàn thành một phần"
                        if final_status == "partially_completed"
                        else "Xử lý thất bại"
                    )
                ),
                error_message=(
                    None
                    if final_status != "failed"
                    else failure_details or "Không thể tạo bản thuyết minh cho ngôn ngữ đích"
                ),
            )
            processing.commit()
            logger.info(
                "Video pipeline finished",
                extra={
                    "video_id": str(video.id),
                    "job_type": "dubbing",
                    "status": final_status,
                },
            )
        except Exception as error:
            logger.exception(
                "Common video pipeline failed",
                extra={"video_id": str(video_id), "job_type": "dubbing"},
            )
            db.rollback()
            video = videos.get(video_id)
            if video is not None:
                processing.update_video(
                    video,
                    status="failed",
                    current_step="Pipeline chung thất bại",
                    error_message=str(error),
                )
                processing.commit()
            raise
        finally:
            try:
                remove_storage_tree(work_directory, self._settings.STORAGE_ROOT)
            except OSError:
                logger.exception(
                    "Could not remove temporary work directory",
                    extra={"video_id": str(video_id), "job_type": "cleanup"},
                )
