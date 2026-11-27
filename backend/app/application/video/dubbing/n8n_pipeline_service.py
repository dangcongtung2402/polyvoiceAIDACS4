"""n8n controls language stages; Python owns media, providers and durable artifacts."""
import asyncio
import hashlib
import json
import logging
import math
import uuid
from pathlib import Path
from urllib.request import Request, urlopen

from sqlalchemy import delete, select

from app.ai.service import TranscriptContextSegment
from app.core.config import settings
from app.core.exceptions import MediaProcessingError
from app.core.language_config import normalize_language, whisper_language_code
from app.core.security import _create_token
from app.domain.media_timeline import AudioSegment, SubtitleSegment
from app.models import (AISummary, AudioTrack, PipelineCheckpoint, SubtitleTrack,
                        TranscriptSegmentModel, TranslatedSegment)
from app.repositories import ProcessingRepository, TranscriptRepository, VideoRepository

logger = logging.getLogger(__name__)


def checkpoint(db, video):
    source = Path(video.source_path)
    stat = source.stat() if source.is_file() else None
    identity = [str(source), stat.st_size if stat else 0, stat.st_mtime_ns if stat else 0,
                video.source_language, settings.WHISPER_MODEL,
                [(s.segment_index, s.corrected_text) for s in video.transcript_segments if s.corrected_text],
                [(str(t.id), t.target_language, t.voice_id, t.speech_rate, t.generate_subtitle)
                 for t in video.target_languages]]
    fingerprint = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    state = db.get(PipelineCheckpoint, video.id)
    if state is None:
        state = PipelineCheckpoint(video_id=video.id, fingerprint=fingerprint, data={})
        db.add(state)
    elif state.fingerprint != fingerprint:
        state.fingerprint = fingerprint
        state.data = {"simulate_step3": state.data.get("simulate_step3", False)}
    db.commit()
    return state


def save(db, state, **values):
    # UI may arm failure simulation while STT is awaiting the model.
    db.refresh(state, attribute_names=["data"])
    state.data = {**state.data, **values}
    db.commit()


def progress(db, video, percent, label):
    ProcessingRepository(db).update_video(video, status="processing", progress=percent, current_step=label)
    db.commit()


def normalize_segments(segments, duration):
    """Preserve speech timing, clamp model tails and reject overlaps/invalid content."""
    result = []
    previous = 0.0
    for item in segments:
        start = max(previous, float(item["start_time"]))
        end = min(duration, float(item["end_time"]))
        text = str(item["text"]).strip()
        if not math.isfinite(start) or not math.isfinite(end) or not text:
            raise ValueError("Invalid speech segment")
        if end <= start:
            continue
        result.append({"segment_index": len(result) + 1, "start_time": start, "end_time": end, "text": text})
        previous = end
    if not result:
        raise ValueError("Không phát hiện lời nói trong video; không tạo lời thoại giả.")
    return result


class N8nPipelineService:
    def __init__(self, *, ffmpeg, transcription, translation, subtitles, tts, synchronization, ai):
        self.ffmpeg = ffmpeg
        self.transcription = transcription
        self.translation = translation
        self.subtitles = subtitles
        self.tts = tts
        self.synchronization = synchronization
        self.ai = ai
        self.locks = {}

    async def stage(self, name, db, video, payload):
        lock = self.locks.setdefault(video.id, asyncio.Lock())
        async with lock:
            state = checkpoint(db, video)
            duration = float(video.duration_seconds or 0)
            if name == "stt":
                if "segments" not in state.data:
                    progress(db, video, 18, "2. n8n STT · faster-whisper CTranslate2")
                    last_percent = 18
                    async def speech_progress(fraction):
                        nonlocal last_percent
                        percent = min(35, 18 + round(max(0, min(1, fraction)) * 17))
                        if percent >= last_percent + 2:
                            last_percent = percent
                            progress(db, video, percent, f"2. n8n STT ({round(fraction * 100)}%)")
                    result = await self.transcription.transcribe(Path(state.data["wav_path"]),
                        source_language=None if video.source_language == "auto" else whisper_language_code(video.source_language),
                        progress_callback=speech_progress)
                    segments = normalize_segments(result.as_dict()["segments"], duration)
                    video.detected_language = normalize_language(result.detected_language)
                    TranscriptRepository(db).replace_transcript(video.id, [
                        TranscriptSegmentModel(video_id=video.id, **item) for item in segments])
                    for track in video.audio_tracks:
                        if track.is_original:
                            track.language_code = video.detected_language
                    save(db, state, segments=segments, detected_language=video.detected_language)
                return {**payload, "segments": state.data["segments"], "detected_language": state.data["detected_language"]}
            if name == "translate":
                progress(db, video, 40, "3. n8n Dịch & Sub")
                if state.data.get("simulate_step3"):
                    raise ValueError("Giả lập lỗi bước 3. Bấm Retry / Resume để tiếp tục từ bản STT đã lưu.")
                if "translations" not in state.data:
                    translated = {}
                    for target in video.target_languages:
                        texts = await self.translation.translate_batch(texts=[s["text"] for s in state.data["segments"]],
                            source_language=state.data["detected_language"], target_language=target.target_language)
                        if len(texts) != len(state.data["segments"]) or any(not str(t).strip() for t in texts):
                            raise ValueError("Translation provider returned incomplete segments")
                        translated[target.target_language] = [
                            {**segment, "text": text} for segment, text in zip(state.data["segments"], texts, strict=True)]
                    save(db, state, translations=translated)
                tracks = {}
                for language, segments in state.data["translations"].items():
                    # Build export text without a subprocess; timestamps are always milliseconds.
                    from app.services.subtitle_service import _srt_timestamp
                    srt = "\n".join(f'{i}\n{_srt_timestamp(s["start_time"])} --> {_srt_timestamp(s["end_time"])}\n{s["text"]}\n'
                                      for i, s in enumerate(segments, 1))
                    vtt = "WEBVTT\n\n" + "\n".join(f'{_srt_timestamp(s["start_time"]).replace(",", ".")} --> {_srt_timestamp(s["end_time"]).replace(",", ".")}\n{s["text"]}\n' for s in segments)
                    tracks[language] = {"segments": segments, "srt": srt, "vtt": vtt}
                return {**payload, "translations": tracks}
            if name == "summary":
                if "chapters" not in state.data:
                    segments = state.data["segments"]
                    # Explicit extractive fallback uses actual transcript, never invented dialogue.
                    chapters = []
                    for offset in range(0, len(segments), max(1, math.ceil(len(segments) / 8))):
                        group = segments[offset:offset + max(1, math.ceil(len(segments) / 8))]
                        seconds = int(group[0]["start_time"])
                        chapters.append({"start_time": seconds, "text": f'[{seconds // 60:02d}:{seconds % 60:02d}] ' + " ".join(s["text"] for s in group)[:700]})
                    method = "extractive_transcript"
                    summary = "\n".join(c["text"] for c in chapters)
                    if settings.llm_configured:
                        result = await self.ai.summarize([TranscriptContextSegment(s["segment_index"], s["start_time"], s["end_time"], s["text"]) for s in segments])
                        summary = result.summary
                        method = "llm"
                    row = db.scalar(select(AISummary).where(AISummary.video_id == video.id))
                    if row is None:
                        row = AISummary(video_id=video.id, summary=summary)
                        db.add(row)
                    row.summary = summary
                    row.model = method
                    row.topics = [c["text"] for c in chapters]
                    row.keywords = []
                    save(db, state, chapters=chapters, summary=summary, summary_method=method)
                return {**payload, "summary": state.data["summary"], "chapters": state.data["chapters"],
                        "summary_method": state.data["summary_method"], "qa_index": state.data["segments"]}
            if name == "payload":
                result = {key: value for key, value in payload.items() if key != "pipeline_token"}
                result["tts_payload"] = [{"language": language, "segments": segments}
                                         for language, segments in state.data["translations"].items()]
                result["status"] = "ready_for_dubbing"
                logger.info("n8n stages completed: video=%s transaction=%s timestamp=%s", video.id, payload.get("TRANSID"), payload.get("TIMESTAMP"))
                return result
            raise ValueError("Unknown pipeline stage")

    async def process(self, *, db, video_id, reuse_transcript=False):
        video = VideoRepository(db).get(video_id)
        state = checkpoint(db, video)
        work = settings.STORAGE_ROOT / "work" / str(video.id) / "n8n" / state.fingerprint[:16]
        work.mkdir(parents=True, exist_ok=True)
        try:
            if reuse_transcript and "segments" not in state.data:
                preserved = TranscriptRepository(db).list_transcript(video.id)
                if preserved:
                    segments = normalize_segments([{"start_time": s.start_time, "end_time": s.end_time,
                        "text": s.corrected_text or s.text} for s in preserved], float(video.duration_seconds))
                    save(db, state, segments=segments, detected_language=video.detected_language or video.source_language)
            wav = Path(state.data.get("wav_path", work / "original.wav"))
            if not state.data.get("wav_path") or not await self.valid_media(wav, video=False):
                progress(db, video, 10, "1. Tách âm thanh FFmpeg")
                await self.ffmpeg.extract_wav(Path(video.source_path), wav)
                save(db, state, wav_path=str(wav))
            playback = Path(state.data.get("playback_path", ""))
            if not state.data.get("playback_path") or not await self.valid_media(playback, video=True):
                playback = await self.ffmpeg.prepare_playback_video(Path(video.source_path),
                    settings.STORAGE_ROOT / "videos" / str(video.id) / "original_playback.mp4")
                for track in video.audio_tracks:
                    if track.is_original:
                        track.video_path = str(playback)
                save(db, state, playback_path=str(playback))
            job = ProcessingRepository(db).get_job(video.id)
            payload = {"video_id": str(video.id), "task_id": str(job.id), "duration_sec": video.duration_seconds,
                       "source_lang": video.source_language, "target_lang": video.target_languages[0].target_language,
                       "pipeline_token": _create_token(job.id, settings.SECRET_KEY, int(settings.N8N_TIMEOUT_SECONDS) + 300, "pipeline")}
            db.commit()  # Do not hold a SQLite transaction while n8n calls back.
            def invoke():
                request = Request(settings.N8N_BASE_URL.rstrip("/") + "/webhook/polyvoice-process",
                                  data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}, method="POST")
                with urlopen(request, timeout=settings.N8N_TIMEOUT_SECONDS) as response:
                    result = json.load(response)
                if result.get("status") != "ready_for_dubbing" or result.get("video_id") != str(video.id):
                    raise ValueError("n8n returned an incomplete pipeline result")
                return result
            await asyncio.to_thread(invoke)
            db.expire_all()
            video = VideoRepository(db).get(video_id)
            state = db.get(PipelineCheckpoint, video.id)
            for target in video.target_languages:
                await self.dub(db, video, target, state, work)
            progress(db, video, 100, "Hoàn thành")
            ProcessingRepository(db).update_video(video, status="completed", progress=100, current_step="Hoàn thành")
            db.commit()
        except Exception as error:
            db.rollback()
            video = VideoRepository(db).get(video_id)
            state = db.get(PipelineCheckpoint, video_id)
            message = state.data.get("last_error") if state is not None else None
            ProcessingRepository(db).update_video(video, status="failed", current_step="Pipeline cần Retry / Resume", error_message=message or str(error))
            db.commit()
            raise

    async def valid_media(self, path, *, video):
        if not path.is_file() or path.stat().st_size == 0:
            return False
        try:
            await self.ffmpeg.validate_media_file(path, require_video=video, require_audio=True)
            return True
        except (OSError, ValueError, MediaProcessingError):
            return False

    async def dub(self, db, video, target, state, work):
        language = target.target_language
        segments = state.data["translations"][language]
        target_work = work / language
        target_work.mkdir(parents=True, exist_ok=True)
        artifacts = dict(state.data.get("artifacts", {}))
        record = dict(artifacts.get(language, {}))
        output = settings.STORAGE_ROOT / "outputs" / str(video.id) / state.fingerprint[:16]
        output.mkdir(parents=True, exist_ok=True)
        progress(db, video, 58, "4. Tổng hợp giọng TTS")
        manifest = dict(record.get("tts", {}))
        dubbed_audio = output / f"{language}.wav"
        if not record.get("audio") or not await self.valid_media(dubbed_audio, video=False):
            pending = asyncio.Queue()
            for pair in enumerate(segments, 1):
                pending.put_nowait(pair)
            audio_by_index = {}
            errors = []

            async def synthesize_worker():
                while not errors:
                    try:
                        index, item = pending.get_nowait()
                    except asyncio.QueueEmpty:
                        return
                    try:
                        path = target_work / f"{index:05d}.wav"
                        if manifest.get(str(index)) != str(path) or not await self.valid_media(path, video=False):
                            await self.tts.synthesize(text=item["text"], voice_id=target.voice_id, output_path=path, rate=target.speech_rate)
                            await self.ffmpeg.validate_media_file(path, require_video=False, require_audio=True)
                            manifest[str(index)] = str(path)
                            record["tts"] = manifest.copy()
                            artifacts[language] = record.copy()
                            save(db, state, artifacts=artifacts.copy())
                        audio_by_index[index] = AudioSegment(path, item["start_time"], item["end_time"], await self.ffmpeg.duration(path))
                        completed = len(audio_by_index)
                        progress(db, video, 58 + round(completed / len(segments) * 25), f"4. Tổng hợp giọng TTS ({completed}/{len(segments)})")
                    except Exception as error:
                        errors.append(error)
                    finally:
                        pending.task_done()

            # Let in-flight successes commit their checkpoints before surfacing a peer failure.
            await asyncio.gather(*(synthesize_worker() for _ in range(min(settings.TTS_CONCURRENCY, len(segments)))))
            if errors:
                raise errors[0]
            audio = [audio_by_index[index] for index in range(1, len(segments) + 1)]
            await self.synchronization.synchronize(audio, target_work / "sync", dubbed_audio,
                max_concurrency=settings.FFMPEG_SEGMENT_CONCURRENCY, batch_size=settings.FFMPEG_TIMELINE_BATCH_SIZE,
                strict_timing=True)
            await self.ffmpeg.validate_media_file(dubbed_audio, require_video=False, require_audio=True)
            record["audio"] = str(dubbed_audio)
            artifacts[language] = record.copy()
            save(db, state, artifacts=artifacts.copy())
        progress(db, video, 90, "5. Ghép Video FFmpeg")
        dubbed_video = output / f"{language}_dubbed.mp4"
        if not record.get("video") or not await self.valid_media(dubbed_video, video=True):
            await self.ffmpeg.mux_video_audio(Path(state.data.get("playback_path", video.source_path)), dubbed_audio, dubbed_video)
            await self.ffmpeg.validate_media_file(dubbed_video, require_video=True, require_audio=True)
            record["video"] = str(dubbed_video)
            artifacts[language] = record.copy()
            save(db, state, artifacts=artifacts.copy())
        subtitle_tracks = []
        if target.generate_subtitle:
            for original, lang, items in [(True, video.detected_language, state.data["segments"]), (False, language, segments)]:
                files = await self.subtitles.generate(segments=[SubtitleSegment(s["start_time"], s["end_time"], s["text"]) for s in items],
                    language_code=lang, output_directory=settings.STORAGE_ROOT / "subtitles" / str(video.id) / state.fingerprint[:16] / ("source" if original else language))
                if original:
                    db.execute(delete(SubtitleTrack).where(SubtitleTrack.video_id == video.id, SubtitleTrack.is_original.is_(True)))
                subtitle_tracks.append(SubtitleTrack(video_id=video.id, target_language_id=None if original else target.id,
                    language_code=lang, is_original=original, srt_path=str(files.srt_path), vtt_path=str(files.vtt_path), status="ready"))
        for model in (TranslatedSegment, AudioTrack, SubtitleTrack):
            db.execute(delete(model).where(model.target_language_id == target.id))
        sources = {s.segment_index: s for s in TranscriptRepository(db).list_transcript(video.id)}
        db.add_all([TranslatedSegment(target_language_id=target.id, transcript_segment_id=sources[s["segment_index"]].id,
                    segment_index=s["segment_index"], start_time=s["start_time"], end_time=s["end_time"], translated_text=s["text"]) for s in segments])
        db.add_all(subtitle_tracks)
        db.add(AudioTrack(video_id=video.id, target_language_id=target.id, language_code=language, is_original=False,
            voice_provider=target.voice_provider, voice_id=target.voice_id, voice_display_name=target.voice_display_name,
            audio_path=str(dubbed_audio), video_path=str(dubbed_video), status="ready"))
        target.dubbed_audio_path, target.output_video_path = str(dubbed_audio), str(dubbed_video)
        ProcessingRepository.update_target(target, status="completed", progress=100, current_step="Hoàn thành")
        db.commit()
