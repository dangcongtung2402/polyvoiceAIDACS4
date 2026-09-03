import asyncio
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import (
    AudioTrack,
    SubtitleTrack,
    TranscriptSegmentModel,
    TranslatedSegment,
    Video,
    VideoTargetLanguage,
)
from app.repositories import ProcessingRepository
from app.services.dubbing.synchronization_service import (
    AudioSegment,
    SynchronizationService,
)
from app.services.media import FFmpegService
from app.services.subtitle_service import SubtitleSegment, SubtitleService
from app.services.translation import TranslationService
from app.services.tts import TTSService
from app.utils.storage_utils import remove_storage_tree


class TargetProcessingService:
    def __init__(
        self,
        *,
        settings: Settings,
        translation: TranslationService,
        tts: TTSService,
        subtitles: SubtitleService,
        synchronization: SynchronizationService,
        ffmpeg: FFmpegService,
    ) -> None:
        self._settings = settings
        self._translation = translation
        self._tts = tts
        self._subtitles = subtitles
        self._synchronization = synchronization
        self._ffmpeg = ffmpeg

    @staticmethod
    def _set_progress(
        db: Session,
        video: Video,
        target: VideoTargetLanguage,
        progress: int,
        step: str,
    ) -> None:
        repository = ProcessingRepository(db)
        repository.update_target(
            target,
            status="processing",
            progress=progress,
            current_step=step,
            error_message=None,
        )
        target_progress = [item.progress for item in video.target_languages]
        overall = 45 + round(sum(target_progress) / len(target_progress) * 0.55)
        repository.update_video(
            video,
            status="processing",
            progress=overall,
            current_step=step,
        )
        repository.commit()

    async def process(
        self,
        *,
        db: Session,
        video: Video,
        target: VideoTargetLanguage,
        transcript_segments: list[TranscriptSegmentModel],
        source_language: str,
        work_directory: Path,
        output_directory: Path,
        subtitle_directory: Path,
    ) -> None:
        db.execute(
            delete(TranslatedSegment).where(
                TranslatedSegment.target_language_id == target.id
            )
        )
        db.execute(
            delete(AudioTrack).where(AudioTrack.target_language_id == target.id)
        )
        db.execute(
            delete(SubtitleTrack).where(SubtitleTrack.target_language_id == target.id)
        )
        db.commit()

        target_work = work_directory / target.target_language
        remove_storage_tree(target_work, self._settings.STORAGE_ROOT)
        for stale_output in (
            output_directory / f"{target.target_language}.wav",
            output_directory / f"{target.target_language}.mp4",
        ):
            stale_output.unlink(missing_ok=True)

        self._set_progress(db, video, target, 5, "Đang dịch từng đoạn")
        translated_texts = await self._translation.translate_batch(
            texts=[transcript.text for transcript in transcript_segments],
            source_language=source_language,
            target_language=target.target_language,
        )
        translated_models: list[TranslatedSegment] = []
        for transcript, translated_text in zip(
            transcript_segments, translated_texts, strict=True
        ):
            translation = TranslatedSegment(
                target_language_id=target.id,
                transcript_segment_id=transcript.id,
                segment_index=transcript.segment_index,
                start_time=transcript.start_time,
                end_time=transcript.end_time,
                translated_text=translated_text,
            )
            db.add(translation)
            translated_models.append(translation)
        self._set_progress(
            db,
            video,
            target,
            30,
            f"Đã dịch {len(translated_models)} đoạn",
        )

        if target.generate_subtitle:
            self._set_progress(db, video, target, 35, "Đang tạo phụ đề")
            subtitle_files = await self._subtitles.generate(
                segments=[
                    SubtitleSegment(
                        start_time=item.start_time,
                        end_time=item.end_time,
                        text=item.translated_text,
                    )
                    for item in translated_models
                ],
                language_code=target.target_language,
                output_directory=subtitle_directory,
            )
            db.add(
                SubtitleTrack(
                    video_id=video.id,
                    target_language_id=target.id,
                    language_code=target.target_language,
                    is_original=False,
                    srt_path=str(subtitle_files.srt_path),
                    vtt_path=str(subtitle_files.vtt_path),
                    status="ready",
                )
            )
            db.commit()

        self._set_progress(db, video, target, 45, "Đang tạo giọng thuyết minh")
        target_work.mkdir(parents=True, exist_ok=True)
        synthesis_limit = asyncio.Semaphore(self._settings.TTS_CONCURRENCY)

        async def synthesize_segment(
            index: int,
            translated_text: str,
            start_time: float,
            end_time: float,
        ) -> tuple[int, Path, AudioSegment]:
            segment_path = target_work / f"translated_segment_{index:03d}.wav"
            async with synthesis_limit:
                await self._tts.synthesize(
                    text=translated_text,
                    voice_id=target.voice_id,
                    output_path=segment_path,
                    rate=target.speech_rate,
                )
                target_duration = end_time - start_time
                actual_duration = await self._ffmpeg.duration(segment_path)
                if target_duration > 0 and actual_duration > target_duration:
                    extra_rate = round(
                        (actual_duration / target_duration - 1.0) * 100
                    )
                    adjusted_rate = min(
                        self._settings.TTS_MAX_RATE,
                        target.speech_rate + max(0, extra_rate),
                    )
                    if adjusted_rate > target.speech_rate:
                        await self._tts.synthesize(
                            text=translated_text,
                            voice_id=target.voice_id,
                            output_path=segment_path,
                            rate=adjusted_rate,
                        )
            return (
                index,
                segment_path,
                AudioSegment(
                    audio_path=segment_path,
                    start_time=start_time,
                    end_time=end_time,
                )
            )

        tasks = [
            asyncio.create_task(
                synthesize_segment(
                    index,
                    translation.translated_text,
                    translation.start_time,
                    translation.end_time,
                )
            )
            for index, translation in enumerate(translated_models, start=1)
        ]
        audio_by_index: dict[int, AudioSegment] = {}
        completed = 0
        try:
            for task in asyncio.as_completed(tasks):
                index, segment_path, audio_segment = await task
                translated_models[index - 1].tts_audio_path = str(segment_path)
                audio_by_index[index] = audio_segment
                completed += 1
                next_progress = 45 + round(completed / len(tasks) * 30)
                if next_progress > target.progress:
                    self._set_progress(
                        db,
                        video,
                        target,
                        next_progress,
                        f"Đang tạo giọng thuyết minh ({completed}/{len(tasks)})",
                    )
        except Exception:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            raise

        audio_segments = [
            audio_by_index[index] for index in range(1, len(tasks) + 1)
        ]

        self._set_progress(db, video, target, 80, "Đang đồng bộ âm thanh")
        dubbed_audio = output_directory / f"{target.target_language}.wav"
        await self._synchronization.synchronize(
            audio_segments,
            target_work,
            dubbed_audio,
            max_concurrency=self._settings.FFMPEG_SEGMENT_CONCURRENCY,
            batch_size=self._settings.FFMPEG_TIMELINE_BATCH_SIZE,
        )
        audio_validation = await self._ffmpeg.validate_media_file(
            dubbed_audio,
            require_video=False,
            require_audio=True,
        )
        source_duration = video.duration_seconds or audio_validation.duration_seconds
        allowed_overrun = max(1.0, source_duration * 0.05)
        if audio_validation.duration_seconds > source_duration + allowed_overrun:
            raise ValueError(
                "Synchronized narration exceeds the source duration beyond the safe limit"
            )
        self._set_progress(db, video, target, 90, "Đang tạo video đầu ra")
        output_video = output_directory / f"{target.target_language}.mp4"
        await self._ffmpeg.mux_video_audio(
            Path(video.source_path),
            dubbed_audio,
            output_video,
        )
        await self._ffmpeg.validate_media_file(
            output_video,
            require_video=True,
            require_audio=True,
        )
        target.dubbed_audio_path = str(dubbed_audio)
        target.output_video_path = str(output_video)
        db.add(
            AudioTrack(
                video_id=video.id,
                target_language_id=target.id,
                language_code=target.target_language,
                is_original=False,
                voice_provider=target.voice_provider,
                voice_id=target.voice_id,
                voice_display_name=target.voice_display_name,
                audio_path=str(dubbed_audio),
                video_path=str(output_video),
                status="ready",
            )
        )
        ProcessingRepository.update_target(
            target,
            status="completed",
            progress=100,
            current_step="Hoàn thành",
            error_message=None,
        )
        db.commit()
