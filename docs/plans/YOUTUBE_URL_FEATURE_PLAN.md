# YouTube / Video URL Input Implementation Plan

Historical web-phase plan. [Current architecture](../architecture/03_System_Architecture.md)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an authenticated YouTube URL input that safely acquires an authorized public video into PolyVoice AI's existing storage and then runs the exact same FFmpeg → faster-whisper → Azure Translator → Azure Speech → synchronization/mux pipeline used by uploaded files.

**Architecture:** Keep `DubbingPipelineService` as the single AI pipeline. A new `VideoSourceService` wraps the unchanged `FileService.save_video` upload behavior through a thin `UploadSourceProvider`, and adds a strictly allowlisted `YouTubeSourceProvider`. Both providers produce the same `AcquiredMedia` boundary under `STORAGE_ROOT/videos/{video_id}`; after ffprobe validation, the existing pipeline receives only a local path.

**Tech Stack:** React 19, TypeScript 6, FastAPI, Pydantic 2, SQLAlchemy 2, Alembic, PostgreSQL, `yt-dlp[default]==2026.8.19`, Node 24 as the yt-dlp EJS runtime, FFmpeg/ffprobe, pytest, Docker Compose.

**Spec:** User-provided brief at `C:\Users\ADMIN\.codex\attachments\ea6bf9dc-3fda-4a13-87f1-1b883f244c19\Pasted text.txt`; all normative constraints needed for execution are copied below.

## Global Constraints

- Do not rebuild PolyVoice AI, replace the current upload UI/API, or create a second AI pipeline.
- The only Phase 1 remote provider is public YouTube (`youtube.com`, `www.youtube.com`, `m.youtube.com`, `music.youtube.com`, and `youtu.be`). Keep `source_type="url"` reserved for a future provider; do not add arbitrary direct-URL fetching now.
- Only process videos owned by the user or videos the user has permission to process. Require an explicit rights confirmation before URL processing.
- Do not use cookies, browser profiles, login credentials, netrc, private API tokens, proxy bypasses, DRM bypasses, paywall bypasses, signature/protection circumvention, or age/private-video workarounds.
- Reject `file:`, `ftp:`, `data:`, `javascript:`, URL userinfo, non-HTTP(S) URLs, unsupported hosts, localhost, loopback, link-local, private, multicast, reserved, unspecified, and otherwise non-global resolved IP addresses.
- Do not blindly follow user-controlled redirects. Phase 1's strict provider allowlist is the trust boundary; every canonical/final webpage URL returned by the provider must still be a supported public YouTube URL.
- Analysis retrieves metadata only. It must not create a `Video`, download media, queue processing, or fabricate availability.
- URL acquisition must require a video stream, an audio stream, positive duration, duration `<= MAX_VIDEO_DURATION_SECONDS` (currently 3,600 seconds), and final size `<= MAX_VIDEO_SIZE_BYTES` (currently 2 GiB).
- YouTube captions must not become the official transcript. Keep yt-dlp subtitle and automatic-caption downloading disabled; faster-whisper remains authoritative.
- Do not expose local server paths. API responses may expose signed `/media` URLs and the normalized public source label/platform only.
- Existing records migrate safely to `source_type="upload"`; the migration must not delete or reinterpret existing data.
- Preserve all current uncommitted user changes. Never reset or overwrite unrelated edits in this dirty worktree.
- Default automated tests must not contact YouTube, Azure, or another paid/external provider. Use fakes/mocks; keep an opt-in authorized live URL acceptance test separate.

## Review Focus

- DNS rebinding or a redirect that changes a validated URL into a non-global/internal address must fail closed before arbitrary network fetching; covered in Task 2 security tests and Task 3 provider contract tests.
- A URL whose metadata looks valid but whose acquired file has no audio, exceeds the final size limit, or fails ffprobe must leave no transcript/output and must clean partial files; covered in Tasks 3 and 6.
- Retrying a URL video after acquisition succeeded must reuse the validated local file and must not download it again; covered in Task 6.
- An analyzed URL may become private/unavailable before confirmation; creation/acquisition must revalidate server-side and show the public-upload fallback message; covered in Tasks 5 and 6.
- A user must never analyze abusively through an unauthenticated endpoint or read/delete/process another user's URL video; covered in Task 5 ownership tests.

---

## Repository Inspection Findings

### 1. Files that currently handle upload

- `frontend/src/pages/CreateVideoPage.tsx:14-291` owns the real creation form. `handleStartProcessing` calls `createVideo`, then the existing processing endpoint.
- `frontend/src/components/upload/VideoUploadDropzone.tsx` keeps the current MP4/MOV/AVI/MKV, 2 GiB, and 60-minute client checks.
- `frontend/src/components/upload/VideoPreviewCard.tsx` renders the selected local file.
- `frontend/src/api/videos.ts:10-34` sends multipart `POST /api/v1/videos` with `file`, `title`, `source_language`, serialized `targets`, and `generate_subtitles`.
- `backend/app/api/v1/endpoints/videos.py:62-88` parses the upload request and delegates to `VideoService.create`.
- `backend/app/services/media/file_service.py` streams the upload to `STORAGE_ROOT/videos/{video_id}` with extension, MIME, empty-file, and size validation.
- `backend/app/services/video_service.py:47-169` probes media, enforces duration, generates a thumbnail, resolves Azure voices, and creates `Video`, target, original-audio, and processing-job rows.

`frontend/src/services/api.ts` is a legacy/demo client with mock fallbacks; it is not used by `CreateVideoPage` and should not become the URL feature's API path.

### 2. Service that starts processing

- `POST /api/v1/videos/{video_id}/process` in `backend/app/api/v1/endpoints/videos.py:90-122` checks ownership, queues the video, and schedules `ProcessingService.run` using FastAPI `BackgroundTasks`.
- `backend/app/services/processing_service.py:38-91` validates provider configuration, maintains job/video state, and invokes `DubbingPipelineService.process`.
- `backend/app/services/dubbing/pipeline_service.py:27-323` is the single reusable AI pipeline. It reads `Video.source_path`, extracts mono 16 kHz WAV, runs faster-whisper, writes transcript/source subtitles, and delegates every target to translation/TTS/synchronization/mux services.

### 3. Database model to modify

- `backend/app/models/video.py:10-67` needs `source_type`, nullable `source_url`, and nullable `source_platform`.
- A new migration must follow current Alembic head `a2b8c5d3e1f4`, backfill existing rows to `upload`, and preserve every current `Video` relationship.
- `backend/app/schemas/video.py:18-125` must expose source type/platform in created/list/detail/processing/result contracts without exposing `source_path`.

### 4. Frontend page to modify

- `frontend/src/pages/CreateVideoPage.tsx` is the only creation page and should receive the `upload | url` selector, URL analysis state, rights confirmation, and analyzed-source preview while reusing the existing language, voice, rate, subtitle, and start controls.
- `frontend/src/api/videos.ts` and `frontend/src/types/video.ts` are the current typed API boundary.
- `frontend/src/pages/ProcessingPage.tsx` already renders backend-provided `common_steps`, so URL acquisition stages can remain backend-authoritative.
- `frontend/src/pages/MyVideosPage.tsx` maps API rows to cards, and `frontend/src/components/video/VideoCard.tsx` is where the source label should appear.
- `frontend/src/pages/VideoPlayerPage.tsx` is the result page; it only needs the source label returned by the existing result endpoint.

### 5. Reuse of the current AI pipeline

The selected design adds acquisition before `DubbingPipelineService.process`. Once a URL source becomes a validated local file, `Video.source_path`, metadata, thumbnail, original audio track, targets, and job state have the same shape as an upload. `ProcessingService.run` then calls the existing pipeline exactly once. No YouTube-specific transcription, translation, TTS, subtitle, synchronization, or mux service will exist.

### 6. New files required

- `backend/app/services/video_source/__init__.py`
- `backend/app/services/video_source/base.py`
- `backend/app/services/video_source/url_security.py`
- `backend/app/services/video_source/upload.py`
- `backend/app/services/video_source/youtube.py`
- `backend/app/services/video_source/service.py`
- `backend/app/schemas/video_source.py`
- `backend/alembic/versions/d4e9b2a7c1f6_add_video_source_metadata.py`
- `backend/tests/test_video_source_security.py`
- `backend/tests/test_youtube_source.py`
- `backend/tests/test_video_url_api.py`
- `backend/tests/test_video_url_processing.py`
- `backend/tests/test_live_video_url.py` (opt-in only)
- `frontend/src/components/upload/VideoSourceSelector.tsx`
- `frontend/src/components/upload/VideoUrlInput.tsx`
- `frontend/src/components/upload/VideoUrlPreviewCard.tsx`

### 7. Main security risks

- SSRF through direct IPs, encoded/alternate IP forms, DNS resolution, userinfo, ports, redirects, or a future generic extractor.
- Command/path injection if a URL or title reaches a shell or output template.
- Download amplification, unknown content length, playlists, live streams, fragment retries, disk exhaustion, and long-running background work.
- Accidental authentication bypass through cookies, browser profiles, `.netrc`, proxies, or login parameters.
- Provider metadata trust, including misleading duration/size and a file that differs from the analyzed item.
- Leakage of raw source paths, provider diagnostics, tokens, or signed media URLs in API errors/logs.
- Legal/platform risk if the UI does not record the user's permission acknowledgement or if the provider attempts protected/private media.

## Design Decision and Rejected Alternatives

1. **Selected: register an owned URL video, acquire it in the existing processing job, then call the existing pipeline.** This supports honest backend progress and avoids a long synchronous HTTP create request. URL-specific behavior ends before `DubbingPipelineService`.
2. **Rejected: acquire synchronously inside `POST /videos/url`.** It is simpler but can exceed proxy/browser timeouts and cannot show real acquisition progress after navigation.
3. **Rejected: create a separate YouTube worker/pipeline.** It duplicates job states and AI orchestration, violates the architectural rule, and creates regression risk for subtitles/TTS/muxing.

---

### Task 1: Persist Video Source Metadata Safely

**Files:**
- Create: `backend/alembic/versions/d4e9b2a7c1f6_add_video_source_metadata.py`
- Modify: `backend/app/models/video.py:10-67`
- Modify: `backend/app/schemas/video.py:18-125`
- Modify: `frontend/src/types/video.ts:23-154`
- Create/Test: `backend/tests/test_video_url_api.py`

**Interfaces:**
- Produces: `Video.source_type: str`, `Video.source_url: str | None`, `Video.source_platform: str | None`.
- Produces: response fields `source_type: "upload" | "youtube" | "url"` and `source_platform: str | null` on created/list/detail/processing/result responses.
- Constraint: `ck_videos_source_type` allows only `upload`, `youtube`, and `url`; Python and server default are `upload`.

- [ ] **Step 1: Write failing model/response tests**

Add `test_existing_video_defaults_to_upload`, `test_url_video_source_metadata_round_trips`, and assertions that list/detail/result responses include source metadata but never `source_path`.

- [ ] **Step 2: Run the focused tests and confirm failure**

Run: `backend\.venv\Scripts\python.exe -m pytest backend/tests/test_video_url_api.py -q -p no:cacheprovider`

Expected: FAIL because the model/response fields and migration do not exist.

- [ ] **Step 3: Add model fields and the forward/backward Alembic migration**

Migration `upgrade()` must add nullable `source_url`/`source_platform`, add non-null `source_type` with server default `upload`, backfill old rows, and add the check constraint. `downgrade()` removes only these additions.

- [ ] **Step 4: Add source metadata to backend and frontend response types**

Do not return raw `source_url` in list/result responses. Preserve all current required fields.

- [ ] **Step 5: Run tests and inspect the migration graph**

Run: `backend\.venv\Scripts\python.exe -m pytest backend/tests/test_video_url_api.py -q -p no:cacheprovider`

Run: `backend\.venv\Scripts\python.exe -m alembic heads`

Expected: focused tests PASS and the sole head is `d4e9b2a7c1f6`.

- [ ] **Step 6: Commit**

```powershell
git add backend/alembic/versions/d4e9b2a7c1f6_add_video_source_metadata.py backend/app/models/video.py backend/app/schemas/video.py frontend/src/types/video.ts backend/tests/test_video_url_api.py
git commit -m "feat: persist video source metadata"
```

### Task 2: Add the Provider Contract and SSRF Guard

**Files:**
- Create: `backend/app/services/video_source/__init__.py`
- Create: `backend/app/services/video_source/base.py`
- Create: `backend/app/services/video_source/url_security.py`
- Test: `backend/tests/test_video_source_security.py`

**Interfaces:**
- Produces: `SourceMetadata(source_type, source_platform, canonical_url, provider_id, title, duration_seconds, thumbnail_url, has_video, has_audio, filesize_approx)`.
- Produces: `AcquiredMedia(path: Path, size: int, metadata: SourceMetadata)`.
- Produces: `VideoSourceProvider` protocol with `supports(url: str) -> bool`, `analyze(url: str) -> SourceMetadata`, and `acquire(url: str, destination: Path, progress: Callable[[SourceProgress], None] | None = None) -> AcquiredMedia`.
- Produces: `ValidatedSourceUrl` and `validate_public_youtube_url(raw_url: str) -> ValidatedSourceUrl`.

- [ ] **Step 1: Write the URL security matrix as failing tests**

Cover valid YouTube watch/short URLs; malformed URLs; URL userinfo; non-default ports; unsupported domains and deceptive suffixes; `file`, `ftp`, `data`, and `javascript`; localhost; IPv4/IPv6 loopback; private, link-local, multicast, reserved, unspecified, and integer/hex/octal IP representations; and DNS results containing any non-global address.

- [ ] **Step 2: Run the security tests and confirm failure**

Run: `backend\.venv\Scripts\python.exe -m pytest backend/tests/test_video_source_security.py -q -p no:cacheprovider`

Expected: FAIL because the validator does not exist.

- [ ] **Step 3: Implement strict parsing, canonicalization, and DNS checks**

Use `urllib.parse`, `socket.getaddrinfo`, `ipaddress.ip_address`, and IDNA normalization. Never fetch an arbitrary generic URL. Return a canonical YouTube URL stripped of fragments and unnecessary tracking parameters.

- [ ] **Step 4: Define provider-neutral dataclasses, errors, and protocol**

Add typed exceptions for invalid URL, unsupported provider, unavailable/protected source, acquisition timeout, limit exceeded, and invalid acquired media. Map these later to sanitized API messages.

- [ ] **Step 5: Run the focused tests**

Expected: all security tests PASS without network access by monkeypatching DNS.

- [ ] **Step 6: Commit**

```powershell
git add backend/app/services/video_source backend/tests/test_video_source_security.py
git commit -m "feat: add secure video source contract"
```

### Task 3: Implement the Public YouTube Provider

**Files:**
- Create: `backend/app/services/video_source/youtube.py`
- Create: `backend/app/services/video_source/service.py`
- Modify: `backend/app/core/config.py:11-111`
- Modify: `backend/requirements.txt`
- Modify: `backend/Dockerfile`
- Modify: `backend/.env.example`
- Modify: `.env.example`
- Test: `backend/tests/test_youtube_source.py`

**Interfaces:**
- Produces: `YouTubeSourceProvider.analyze(url: str) -> SourceMetadata`.
- Produces: `YouTubeSourceProvider.acquire(url: str, destination: Path, progress=None) -> AcquiredMedia`.
- Produces: `VideoSourceService.analyze(url: str) -> SourceMetadata` and `VideoSourceService.acquire_url(source_type: str, url: str, destination: Path, progress=None) -> AcquiredMedia`.
- Configuration: `VIDEO_URL_ANALYZE_TIMEOUT_SECONDS=30`, `VIDEO_URL_ACQUIRE_TIMEOUT_SECONDS=900`, `VIDEO_URL_SOCKET_TIMEOUT_SECONDS=15`, `VIDEO_URL_MAX_RETRIES=2`, and `YTDLP_JS_RUNTIME=node`.

- [ ] **Step 1: Write provider-contract tests with a fake yt-dlp adapter**

Assert metadata-only analysis uses `download=False`; rejects playlists/live/private/age-restricted/unavailable/no-video/no-audio/too-long/known-too-large media; validates the canonical webpage URL again; disables cookies, netrc, subtitles, automatic captions, playlists, proxies, and auto-update; and never uses `shell=True`.

- [ ] **Step 2: Write acquisition cleanup and limit tests**

Assert the provider chooses video+audio, maps real byte progress only when totals exist, stops when downloaded bytes exceed 2 GiB, returns the actual merged path, and removes `.part`, fragments, and incomplete output on failure.

- [ ] **Step 3: Run the focused tests and confirm failure**

Run: `backend\.venv\Scripts\python.exe -m pytest backend/tests/test_youtube_source.py -q -p no:cacheprovider`

- [ ] **Step 4: Add the pinned provider/runtime dependencies**

Add `yt-dlp[default]==2026.8.19`. Keep runtime component downloads disabled; the default extra supplies matching EJS assets. Add Node 24 to the backend Docker image as the configured yt-dlp JavaScript runtime and verify `node --version` in the image.

- [ ] **Step 5: Implement metadata and acquisition through the Python API in `asyncio.to_thread`**

Use fixed application-owned output templates below `STORAGE_ROOT/videos/{video_id}`. Do not pass user titles into paths or shell commands. Use `noplaylist`, bounded retries/timeouts, `max_filesize`, no credentials, and no subtitle/caption download.

- [ ] **Step 6: Run the provider tests**

Expected: PASS with no live internet request.

- [ ] **Step 7: Commit**

```powershell
git add backend/app/services/video_source backend/app/core/config.py backend/requirements.txt backend/Dockerfile backend/.env.example .env.example backend/tests/test_youtube_source.py
git commit -m "feat: add public youtube source provider"
```

### Task 4: Converge Upload and URL Sources on One Local-Media Finalizer

**Files:**
- Create: `backend/app/services/video_source/upload.py`
- Modify: `backend/app/services/video_source/service.py`
- Modify: `backend/app/services/video_service.py:33-270`
- Modify: `backend/app/services/media/file_service.py`
- Modify: `backend/app/services/media/ffmpeg_service.py:91-206`
- Test: `backend/tests/test_api.py`
- Test: `backend/tests/test_video_url_api.py`

**Interfaces:**
- Keeps: existing `VideoService.create(... upload: UploadFile ...) -> Video` and multipart upload behavior.
- Produces: `UploadSourceProvider.acquire(upload: UploadFile, destination: Path) -> AcquiredMedia`, delegating byte-for-byte validation/storage to the existing `FileService.save_video`.
- Produces: `VideoSourceService.acquire_upload(upload, destination) -> AcquiredMedia` and `VideoSourceService.acquire_url(source_type, url, destination, progress=None) -> AcquiredMedia`.
- Produces: `VideoService.register_url_video(db, metadata, title, source_language, targets, user) -> Video`.
- Produces: `VideoService.attach_acquired_media(db, video, acquired: AcquiredMedia) -> Video`.
- Internal shared boundary: a validated local file populates `source_path`, filename, duration, size, dimensions, codec, fps, thumbnail, and original `AudioTrack` identically for both sources.

- [ ] **Step 1: Strengthen upload regression tests before refactoring**

Assert upload still accepts the same multipart contract, stores `source_type="upload"`, creates the original audio track and thumbnail, and rejects corrupt/too-long/too-large media exactly as before.

- [ ] **Step 2: Add failing URL registration/finalization tests**

Assert registration is owner-scoped and creates targets/job without transcript/output or a ready original track; attachment requires an existing file with both video and audio; generated thumbnail and metadata match upload behavior; failure rolls back rows and cleans partial storage.

- [ ] **Step 3: Run focused tests and confirm the new cases fail**

Run: `backend\.venv\Scripts\python.exe -m pytest backend/tests/test_api.py backend/tests/test_video_url_api.py -q -p no:cacheprovider`

- [ ] **Step 4: Add the thin upload provider and extract a private local-media finalization helper without moving AI logic**

The upload adapter must delegate to `FileService.save_video` rather than reimplement it. Reuse `FFmpegService.video_metadata`, `validate_media_file(require_video=True, require_audio=True)`, thumbnail generation, voice resolution, model construction, and cleanup. Preserve the upload endpoint and storage layout.

- [ ] **Step 5: Implement URL registration and attachment**

Store only the canonical public source URL. Before acquisition, use an application-owned destination path; after successful ffprobe validation, persist the actual local path and original audio track atomically.

- [ ] **Step 6: Run focused tests**

Expected: upload regressions and URL finalization tests PASS.

- [ ] **Step 7: Commit**

```powershell
git add backend/app/services/video_source/upload.py backend/app/services/video_source/service.py backend/app/services/video_service.py backend/app/services/media/file_service.py backend/app/services/media/ffmpeg_service.py backend/tests/test_api.py backend/tests/test_video_url_api.py
git commit -m "refactor: share validated local media finalization"
```

### Task 5: Add Authenticated Analyze and Register Endpoints

**Files:**
- Create: `backend/app/schemas/video_source.py`
- Modify: `backend/app/api/v1/endpoints/videos.py:1-180`
- Modify: `backend/app/api/dependencies.py:85-146`
- Test: `backend/tests/test_video_url_api.py`

**Interfaces:**
- Produces: `POST /api/v1/videos/url/analyze` with `{ "url": string }`.
- Produces: `VideoUrlAnalyzeResponse` with `source_type`, `source_platform`, canonical `source_url`, `title`, `duration_seconds`, `thumbnail_url`, `has_video`, `has_audio`, and `available=true`.
- Produces: `POST /api/v1/videos/url` with `url`, `title`, `source_language`, typed `targets`, `generate_subtitles`, and `rights_confirmed=true`; returns the existing `VideoCreatedResponse`.
- Both endpoints require `get_current_user`; analyze creates no database rows and starts no processing.

- [ ] **Step 1: Write API contract and authorization tests**

Cover unauthenticated requests, malformed/unsupported/private URLs, sanitized provider failures, successful metadata, no DB side effects from analyze, rights confirmation, URL re-analysis on register, source persistence, target/voice validation, and no acquisition or AI call during analysis/registration.

- [ ] **Step 2: Add ownership tests with two users**

Assert user B receives 404 for user A's URL video detail/process/result/delete operations, matching the existing `require_video` behavior.

- [ ] **Step 3: Run tests and confirm failure**

Run: `backend\.venv\Scripts\python.exe -m pytest backend/tests/test_video_url_api.py -q -p no:cacheprovider`

- [ ] **Step 4: Implement Pydantic request/response models and route ordering**

Define `/url/analyze` and `/url` before dynamic `/{video_id}` routes. Cap URL length at 2,048 characters. Convert provider exceptions to clear 4xx/502/504 messages without raw paths or yt-dlp diagnostics.

- [ ] **Step 5: Wire cached `VideoSourceService` dependency**

Do not make analysis a public proxy. Keep the current `/videos` multipart route unchanged.

- [ ] **Step 6: Run API tests**

Expected: PASS; successful analyze leaves video/job counts unchanged.

- [ ] **Step 7: Commit**

```powershell
git add backend/app/schemas/video_source.py backend/app/api/v1/endpoints/videos.py backend/app/api/dependencies.py backend/tests/test_video_url_api.py
git commit -m "feat: add video url analysis endpoints"
```

### Task 6: Acquire URL Media Before the Existing Pipeline

**Files:**
- Modify: `backend/app/services/processing_service.py:20-163`
- Modify: `backend/app/services/dubbing/pipeline_service.py:44-95`
- Modify: `backend/app/api/dependencies.py:122-146`
- Modify: `backend/app/schemas/video.py:66-108`
- Test: `backend/tests/test_video_url_processing.py`
- Test: `backend/tests/test_processing_service.py`
- Test: `backend/tests/test_pipeline.py`

**Interfaces:**
- `ProcessingService` receives `VideoSourceService` and `VideoService` in addition to the existing pipeline/settings.
- `ProcessingService.run(video_id, reuse_transcript=False)` ensures an owned URL video has a validated local source, attaches it, then calls the same `DubbingPipelineService.process` once.
- `ProcessingStatusResponse.common_steps` is source-aware: upload retains its current upload step; URL adds `prepare_source` and `acquire_source` before `extract`.
- Actual yt-dlp byte progress maps only to the acquisition slice when a trustworthy total is known; otherwise the UI shows an indeterminate active stage.

- [ ] **Step 1: Write the shared-pipeline integration tests**

Assert successful URL processing calls the fake acquirer once, writes/validates local media, and calls the existing pipeline once with the same `video_id`; uploaded videos never call the URL acquirer.

- [ ] **Step 2: Write progress, retry, and cleanup tests**

Cover preparing/acquiring/validating stages, unknown total size, timeout, unavailable/private media, no audio, size/duration breach, ffprobe failure, partial-file cleanup, acquisition failure marking the job/video failed, retry after failed acquisition, and retry after successful acquisition reusing the local file.

- [ ] **Step 3: Run focused tests and confirm failure**

Run: `backend\.venv\Scripts\python.exe -m pytest backend/tests/test_video_url_processing.py backend/tests/test_processing_service.py backend/tests/test_pipeline.py -q -p no:cacheprovider`

- [ ] **Step 4: Add the source-acquisition prelude to `ProcessingService.run`**

Keep database updates on the event-loop thread; bridge yt-dlp's worker-thread progress safely. If acquisition fails outside the dubbing pipeline, update the latest `ProcessingJob` and `Video` to `failed` with the public fallback message.

- [ ] **Step 5: Prevent pipeline progress regression**

When a URL acquisition has already advanced progress, `DubbingPipelineService` must not reset progress backward before extraction. Do not alter the transcript/translation/TTS/subtitle/mux algorithms.

- [ ] **Step 6: Add dynamic status steps and frontend-compatible nullable step progress**

Every completed checkmark must correspond to an actual backend milestone. Never synthesize elapsed-time progress.

- [ ] **Step 7: Run focused tests**

Expected: all URL processing and existing pipeline tests PASS.

- [ ] **Step 8: Commit**

```powershell
git add backend/app/services/processing_service.py backend/app/services/dubbing/pipeline_service.py backend/app/api/dependencies.py backend/app/schemas/video.py backend/tests/test_video_url_processing.py backend/tests/test_processing_service.py backend/tests/test_pipeline.py
git commit -m "feat: acquire url media before shared pipeline"
```

### Task 7: Add the URL Source Choice to the Existing Create Page

**Files:**
- Create: `frontend/src/components/upload/VideoSourceSelector.tsx`
- Create: `frontend/src/components/upload/VideoUrlInput.tsx`
- Create: `frontend/src/components/upload/VideoUrlPreviewCard.tsx`
- Modify: `frontend/src/pages/CreateVideoPage.tsx:14-291`
- Modify: `frontend/src/api/videos.ts:1-58`
- Modify: `frontend/src/types/video.ts:23-154`

**Interfaces:**
- State: `sourceType: "upload" | "url"`, `sourceUrl: string`, `urlAnalysis: VideoUrlAnalysis | null`, `analyzing: boolean`, and `rightsConfirmed: boolean`.
- Produces: `analyzeVideoUrl(url)` and `createVideoFromUrl(payload)` in `frontend/src/api/videos.ts`.
- Preserves: current `createVideo(file, ...)` and all language/voice/speech-rate/subtitle controls.

- [ ] **Step 1: Add typed API functions and compile-time contracts**

Use the existing authenticated `requestJson` client. Do not use `frontend/src/services/api.ts` or mock fallbacks.

- [ ] **Step 2: Implement mutually exclusive source selection**

Switching to URL revokes/removes any selected local preview; switching to upload clears URL analysis and URL errors. Never submit both.

- [ ] **Step 3: Implement URL analysis UX**

Disable Analyze until the URL is non-empty; show loading; render provider, thumbnail, title, duration, video/audio availability; preserve a user-editable title; and show the exact public-access/upload fallback error on failure.

- [ ] **Step 4: Require rights confirmation and reuse the existing options**

Do not enable Start until analysis succeeded, rights are confirmed, a voice is ready, and the source/target languages are valid. Keep the existing options in the same page/card.

- [ ] **Step 5: Register then start through the existing process endpoint**

For URL mode call `createVideoFromUrl`, then the unchanged `startProcessing(created.id)`, then navigate to `/processing/{id}`. For upload mode execute the current code path unchanged.

- [ ] **Step 6: Run frontend checks**

Run: `npm run lint` from `frontend`.

Run: `npm run build` from `frontend`.

Expected: both PASS with no TypeScript errors.

- [ ] **Step 7: Commit**

```powershell
git add frontend/src/components/upload/VideoSourceSelector.tsx frontend/src/components/upload/VideoUrlInput.tsx frontend/src/components/upload/VideoUrlPreviewCard.tsx frontend/src/pages/CreateVideoPage.tsx frontend/src/api/videos.ts frontend/src/types/video.ts
git commit -m "feat: add video url input to create page"
```

### Task 8: Show Real Source Progress and History Labels

**Files:**
- Modify: `frontend/src/pages/ProcessingPage.tsx:20-245`
- Modify: `frontend/src/components/processing/ProcessingStep.tsx`
- Modify: `frontend/src/pages/MyVideosPage.tsx:22-181`
- Modify: `frontend/src/components/video/VideoCard.tsx:6-185`
- Modify: `frontend/src/pages/VideoPlayerPage.tsx:24-210`
- Modify: `frontend/src/types/video.ts`
- Test: `frontend/src/utils/processing.test.ts`

**Interfaces:**
- URL videos display `Nguồn: YouTube`; uploads display `Nguồn: Tệp tải lên`.
- Processing steps remain driven entirely by `ProcessingApiResponse.common_steps`.
- A nullable progress value means indeterminate; it must not render a fabricated percentage.

- [ ] **Step 1: Add failing utility tests for nullable/real progress**

Cover upload steps, URL preparation/acquisition steps, unknown acquisition total, failed acquisition, and successful transition to extraction.

- [ ] **Step 2: Update source mapping and cards**

Map `source_type`/`source_platform` into `VideoItem` and render a source label without exposing `source_url` or `source_path`.

- [ ] **Step 3: Update processing/result metadata**

Show the source label near duration/language. Keep polling and result navigation unchanged.

- [ ] **Step 4: Run frontend tests, lint, and build**

Run: `node --test src/utils/processing.test.ts` from `frontend`.

Run: `npm run lint` and `npm run build`.

Expected: all PASS.

- [ ] **Step 5: Commit**

```powershell
git add frontend/src/pages/ProcessingPage.tsx frontend/src/components/processing/ProcessingStep.tsx frontend/src/pages/MyVideosPage.tsx frontend/src/components/video/VideoCard.tsx frontend/src/pages/VideoPlayerPage.tsx frontend/src/types/video.ts frontend/src/utils/processing.test.ts
git commit -m "feat: show url source progress and history"
```

### Task 9: Document the Source Boundary, Security Policy, and Deployment Runtime

**Files:**
- Modify: `README.md`
- Modify: `docs/01_Project_Overview.md`
- Modify: `docs/03_System_Architecture.md`
- Modify: `docs/04_Database_Design.md`
- Modify: `docs/07_HTTPS_API.md`
- Modify: `docs/08_AI_Pipeline.md`
- Modify: `docs/09_Testing.md`
- Modify: `docs/10_Deployment.md`

**Interfaces:**
- Documentation must say Phase 1 supports local upload and authorized/public YouTube URLs only.
- Architecture diagram must converge both sources into local media before the existing AI pipeline.
- Deployment docs must explain the pinned yt-dlp/EJS/Node runtime and the no-cookie/no-login/no-DRM policy.

- [ ] **Step 1: Update README input methods and legal/safety limitations**

Include the requested diagram and a clear fallback: if the source is unavailable/protected, upload a permitted local file.

- [ ] **Step 2: Update architecture, database, API, pipeline, test, and deployment docs**

Document `source_type/source_platform`, analyze/register endpoints, source stages, SSRF boundary, storage cleanup, non-durable BackgroundTasks limitation, and opt-in live test.

- [ ] **Step 3: Scan documentation for prohibited claims**

Run: `rg -n -i "bypass|cookies-from-browser|netrc|private video|DRM" README.md docs`

Expected: only explicit prohibitions/limitations, never instructions for bypassing access controls.

- [ ] **Step 4: Commit**

```powershell
git add README.md docs/01_Project_Overview.md docs/03_System_Architecture.md docs/04_Database_Design.md docs/07_HTTPS_API.md docs/08_AI_Pipeline.md docs/09_Testing.md docs/10_Deployment.md
git commit -m "docs: describe authorized video url input"
```

### Task 10: Complete Regression and Authorized Acceptance Verification

**Files:**
- Create: `backend/tests/test_live_video_url.py`
- Modify: `TESTING_REPORT.md`

**Interfaces:**
- Default suite is offline and deterministic.
- Live acceptance runs only when `POLYVOICE_RUN_LIVE_URL=1` and `POLYVOICE_TEST_PUBLIC_VIDEO_URL` is set to a video the tester owns or is authorized to process.

- [ ] **Step 1: Add the opt-in live smoke gate**

The test must skip by default, analyze metadata, acquire a short permitted public video, verify video+audio with ffprobe, and delete its temporary storage. It must not run Whisper/Azure unless a separate explicit end-to-end flag is provided.

- [ ] **Step 2: Run the focused backend suite**

Run: `backend\.venv\Scripts\python.exe -m pytest backend/tests/test_video_source_security.py backend/tests/test_youtube_source.py backend/tests/test_video_url_api.py backend/tests/test_video_url_processing.py backend/tests/test_api.py backend/tests/test_processing_service.py backend/tests/test_pipeline.py -q -p no:cacheprovider`

Expected: PASS, no external network.

- [ ] **Step 3: Run the complete backend suite**

Run: `backend\.venv\Scripts\python.exe -m pytest backend/tests -q -p no:cacheprovider`

Expected: all current and new default tests PASS; live Azure and live URL tests remain skipped unless explicitly enabled.

- [ ] **Step 4: Run the complete frontend verification**

Run from `frontend`:

```powershell
node --test src/network/playbackSync.test.ts src/network/roomSubtitles.test.ts src/utils/subtitles.test.ts src/utils/processing.test.ts
npm run lint
npm run build
```

Expected: all tests, lint, and production build PASS.

- [ ] **Step 5: Verify migration and Docker runtime**

Run Alembic upgrade on a backed-up/staging PostgreSQL database, confirm old rows report `upload`, then build the backend image and verify `ffmpeg`, `ffprobe`, `node`, yt-dlp, and EJS are available. Do not mutate the user's active database without explicit authorization.

- [ ] **Step 6: Run an authorized manual browser acceptance**

Verify: upload UI unchanged; analyze does not create a video; URL preview is accurate; Start shows real preparing/acquiring stages; faster-whisper generates the official transcript; history/result show `YouTube`; deletion removes the downloaded local media; unavailable/private/age-restricted/no-audio/too-long/too-large cases show the upload fallback.

- [ ] **Step 7: Optionally run the authorized live URL smoke**

```powershell
$env:POLYVOICE_RUN_LIVE_URL='1'
$env:POLYVOICE_TEST_PUBLIC_VIDEO_URL='<authorized-public-url>'
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_live_video_url.py -q -p no:cacheprovider
Remove-Item Env:POLYVOICE_RUN_LIVE_URL
Remove-Item Env:POLYVOICE_TEST_PUBLIC_VIDEO_URL
```

- [ ] **Step 8: Record evidence honestly**

Update `TESTING_REPORT.md` with exact commands, pass/fail/skip counts, yt-dlp version, runtime version, test URL ownership basis without sensitive identifiers, and any unrun Docker/live/Azure gates. Never turn skipped or mocked evidence into a PASS claim.

- [ ] **Step 9: Commit**

```powershell
git add backend/tests/test_live_video_url.py TESTING_REPORT.md
git commit -m "test: verify authorized video url workflow"
```

## Stop Condition

This document is analysis and planning only. Do not modify product code until the user explicitly says: **“Implement YouTube URL feature.”**
