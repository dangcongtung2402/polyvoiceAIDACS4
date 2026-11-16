# PHASE 0 — PROJECT ANALYSIS

This is the web-era baseline. [Current desktop and backend architecture](03_System_Architecture.md)

## 0. Executive summary

PolyVoice AI is an existing full-stack web application for authenticated video upload, speech-to-text, subtitle generation, multilingual translation, text-to-speech dubbing, media synchronization, and result playback. The current system already provides most of the requested AI processing foundation. It should be extended, not rebuilt.

The safest target architecture keeps the current React/FastAPI/PostgreSQL application as the core system, introduces AI correction/summary/question-answering as isolated backend services, and adds the networking demonstration as a separate network subsystem. Because the existing client is a browser, raw TCP and UDP must not be implemented in React. A small desktop/LAN client or local network agent should own raw TCP/UDP and expose a loopback WebSocket/HTTP bridge to the existing browser UI. The central server remains authoritative for users, rooms, messages, and playback state.

Phase 0 changes documentation only. No application source, schema, dependency, or runtime configuration is changed.

## 1. Existing architecture

### 1.1 Runtime topology

```mermaid
flowchart LR
    Browser[React browser client<br/>port 5173] -->|HTTP REST + Bearer JWT| API[FastAPI backend<br/>port 8000]
    API --> DB[(PostgreSQL<br/>host port 5433)]
    API --> Storage[(Local/Docker file storage)]
    API --> Whisper[faster-whisper]
    API --> Translator[Azure AI Translator]
    API --> Speech[Azure AI Speech]
    API --> FFmpeg[FFmpeg / ffprobe]
    API -->|/media static files| Browser
```

Docker Compose defines three services:

| Service | Implementation | Published port | Purpose |
|---|---|---:|---|
| `frontend` | Nginx serving a Vite production build | `5173:80` | Browser UI |
| `backend` | FastAPI/Uvicorn | `8000:8000` | REST API, processing and media serving |
| `db` | PostgreSQL 18 | `5433:5432` | Persistent application data |

The backend stores uploaded and generated media below `STORAGE_ROOT`. At startup it creates `videos`, `audio`, `uploads`, `work`, `temp`, `outputs`, `subtitles`, `thumbnails`, and `previews`. The entire storage root is exposed as `/media` by FastAPI.

### 1.2 Backend layers

The backend follows a recognizable layered design:

```text
app/main.py
  └── api/v1/endpoints
        └── services
              ├── dubbing pipeline
              ├── speech / translation / TTS providers
              └── media / subtitle services
                    └── repositories
                          └── SQLAlchemy models / PostgreSQL
```

- `app/main.py` configures FastAPI, CORS, exception mapping, media hosting, and health checks.
- `app/api/dependencies.py` wires service instances and authenticates Bearer tokens.
- `app/api/v1/endpoints/` contains active authentication, user, voice, and video routes.
- `app/services/dubbing/pipeline_service.py` coordinates common transcription and per-language processing.
- `app/services/dubbing/target_processing_service.py` coordinates translation, TTS, synchronization, subtitle creation, and output muxing for a target language.
- `app/repositories/` owns database queries and updates.
- `app/models/` defines the SQLAlchemy persistence model.
- Alembic manages schema migrations.

Processing currently runs inside the FastAPI process through `BackgroundTasks`; there is no durable external job queue or worker.

### 1.3 Frontend layers

```text
src/main.tsx
  └── App / AuthProvider
        └── AppRoutes
              ├── pages
              ├── components
              ├── api
              ├── auth
              ├── types
              └── data
```

The active frontend API layer is `frontend/src/api/`. It resolves `VITE_API_BASE_URL`, attaches the stored Bearer token, normalizes API errors, and constructs absolute media URLs. Page components call this layer directly.

`frontend/src/services/api.ts` is an older mock/fallback implementation with hard-coded localhost and demo data. No current page imports it. It should be removed only after Phase 1 proves it is unused; Phase 0 leaves it untouched.

## 2. Existing features

### 2.1 Implemented application features

| Capability | Status | Evidence/notes |
|---|---|---|
| Registration and login | Implemented | PBKDF2-SHA256 passwords and signed bearer tokens |
| User-owned video library | Implemented | Video queries are scoped by authenticated `user_id` |
| Video upload and validation | Implemented | MIME/metadata validation, size and duration limits |
| Video metadata and thumbnail | Implemented | ffprobe metadata and FFmpeg thumbnail generation |
| Speech-to-text | Implemented | `faster-whisper`, lazy model loading and segment progress |
| Source-language auto detection | Implemented | Whisper result is normalized and stored |
| Source transcript persistence | Implemented | Ordered timestamped transcript segments |
| Subtitle generation | Implemented | UTF-8 SRT generation followed by VTT conversion |
| Subtitle translation | Implemented | Azure batch translation per transcript segment |
| AI voice selection and preview | Implemented | Azure voice listing, filtering, preview, and caching |
| Multilingual dubbing | Implemented | Azure TTS per segment plus FFmpeg synchronization/muxing |
| Processing status | Implemented | Overall and per-language state/progress/error fields |
| Partial success | Implemented | One target can fail while completed targets remain usable |
| Video playback | Implemented | Custom HTML5 video controls |
| Audio-language switching | Implemented | Switches between generated video tracks and preserves playback position |
| Subtitle switching | Implemented | Selectable VTT text track, including off state |
| Video export/download | Implemented | Result UI exposes the selected output video |
| Docker development/demo stack | Implemented | PostgreSQL, backend, and frontend compose services |
| Automated tests | Present | API, services, pipeline, FFmpeg, subtitle and media E2E tests |

### 2.2 Current routes

Frontend routes:

- `/login`
- `/register`
- `/create`
- `/processing/:id`
- `/video/:id`
- `/videos`

Active REST endpoints under `/api/v1`:

- `POST /auth/register`
- `POST /auth/login`
- `GET /auth/me`
- `GET /users/me`
- `GET /voices`
- `POST /voices/preview`
- `POST /videos`
- `POST /videos/{video_id}/process`
- `GET /videos/{video_id}/processing`
- `GET /videos/{video_id}/result`
- `GET /videos`
- `GET /videos/{video_id}`
- `DELETE /videos/{video_id}`

Health endpoints are available at `/api/health` and `/api/health/database`.

### 2.3 Supported languages

The UI declares 20 output languages: Vietnamese, English, Japanese, Korean, Simplified Chinese, Traditional Chinese, French, German, Spanish, Portuguese, Italian, Russian, Thai, Indonesian, Malay, Filipino, Arabic, Hindi, Dutch, and Turkish. Provider-specific aliases are normalized in backend language configuration.

## 3. Technologies and libraries

### 3.1 Frontend

- React 19 and React DOM
- TypeScript 6
- Vite 8
- React Router 7
- Tailwind CSS 4
- Framer Motion
- Lucide React
- `clsx` and `tailwind-merge`
- Oxlint
- Native HTML5 `<video>` and `<track>` APIs

### 3.2 Backend and AI

- Python 3.12 container image
- FastAPI and Uvicorn
- Pydantic 2 and pydantic-settings
- SQLAlchemy 2, psycopg 3, and Alembic
- faster-whisper
- Azure AI Translation Text SDK
- Azure Cognitive Services Speech SDK
- FFmpeg and ffprobe
- aiofiles and python-multipart

### 3.3 Persistence and files

- PostgreSQL 18 in Docker Compose
- Named volume for PostgreSQL data
- Named volume for the Hugging Face/Whisper model cache
- Bind-mounted backend media storage

## 4. Existing data model

```mermaid
erDiagram
    USER ||--o{ VIDEO : owns
    VIDEO ||--o{ TRANSCRIPT_SEGMENT : contains
    VIDEO ||--o{ VIDEO_TARGET_LANGUAGE : requests
    VIDEO ||--o{ AUDIO_TRACK : exposes
    VIDEO ||--o{ SUBTITLE_TRACK : exposes
    VIDEO ||--o{ PROCESSING_JOB : records
    VIDEO_TARGET_LANGUAGE ||--o{ TRANSLATED_SEGMENT : contains
    TRANSCRIPT_SEGMENT ||--o{ TRANSLATED_SEGMENT : translated_as

    USER {
      uuid id PK
      string email UK
      string display_name
      string password_hash
    }
    VIDEO {
      uuid id PK
      uuid user_id FK
      string source_language
      string detected_language
      string status
      int overall_progress
    }
    TRANSCRIPT_SEGMENT {
      uuid id PK
      uuid video_id FK
      int segment_index
      float start_time
      float end_time
      text text
    }
    VIDEO_TARGET_LANGUAGE {
      uuid id PK
      uuid video_id FK
      string target_language
      string voice_id
      string status
    }
    TRANSLATED_SEGMENT {
      uuid id PK
      uuid target_language_id FK
      uuid transcript_segment_id FK
      float start_time
      float end_time
      text translated_text
    }
```

The existing model already covers `User`, `Video`, source subtitles/transcripts, translations, generated audio tracks, subtitle tracks, target-language state, and processing history. It should be migrated incrementally rather than replaced.

The requested entities not yet represented are:

- AI summaries and their generation metadata.
- AI conversations, questions, answers, citations, and timestamp references.
- Watch rooms and authoritative playback state.
- Room membership/presence.
- Chat messages.
- Per-user or per-room video progress.

`SubtitleLanguage` does not need to become a separate lookup table unless product requirements require language administration. The current normalized language code plus `SubtitleTrack`/`VideoTargetLanguage` design is sufficient and avoids unnecessary migration.

## 5. Environment variables and configuration

The backend example environment currently defines:

- Application: `APP_NAME`, `APP_ENV`, `API_V1_PREFIX`, `CORS_ORIGINS`
- Authentication: `SECRET_KEY`, `ACCESS_TOKEN_EXPIRE_SECONDS`
- Database: `DATABASE_URL`
- Azure Translator: `AZURE_TRANSLATOR_KEY`, `AZURE_TRANSLATOR_REGION`, `AZURE_TRANSLATOR_ENDPOINT`
- Azure Speech: `AZURE_SPEECH_KEY`, `AZURE_SPEECH_REGION`
- Whisper: `WHISPER_MODEL`, `WHISPER_DEVICE`, `WHISPER_COMPUTE_TYPE`, `WHISPER_BEAM_SIZE`
- Concurrency: `TTS_CONCURRENCY`, `FFMPEG_SEGMENT_CONCURRENCY`, `FFMPEG_TIMELINE_BATCH_SIZE`
- Media: `FFMPEG_PATH`, `FFPROBE_PATH`, `FFMPEG_VIDEO_ENCODER`, `STORAGE_ROOT`
- Provider retry: `AZURE_MAX_RETRIES`, `AZURE_RETRY_BASE_SECONDS`

The frontend uses `VITE_API_BASE_URL` at build time.

Future phases will require explicit network/AI variables such as bind host, TCP port, UDP discovery port, WebSocket bridge URL, public HTTPS origin, TLS certificate/key paths, room timing thresholds, and the selected LLM provider/model. Those values should first be added to example files with safe defaults; secrets must never be committed.

## 6. What can be reused

The following should remain the foundation of future phases:

1. Existing React routes, layout, authentication context, API error handling, and reusable controls.
2. The current video player and language selector components, extended for dual subtitles and room events.
3. The entire upload/metadata/storage path.
4. Transcript and translated-segment tables as the grounding corpus for correction, summaries, and Q&A.
5. The provider abstractions used for translation and TTS as the pattern for future LLM providers.
6. Existing language normalization and voice-selection logic.
7. Subtitle generation and SRT-to-VTT conversion.
8. FFmpeg extraction, synchronization, concatenation, and muxing services.
9. Processing progress models and frontend polling UI.
10. JWT user identity for REST, TCP session authorization, room ownership, and chat attribution.
11. Repository/service/dependency-injection conventions.
12. Alembic migration history and PostgreSQL database.
13. Existing unit, integration, API, and media E2E test structure.
14. Docker Compose as the base deployment/demo mechanism.

## 7. Missing or incomplete capabilities

### 7.1 Required additions

- Subtitle correction is not implemented.
- Summary, topic extraction, and keyword extraction are not implemented.
- Transcript-grounded Q&A with timestamp citations is not implemented.
- There is no LLM provider abstraction or configuration.
- There are no watch-room models, services, REST endpoints, or UI.
- There is no TCP server, message protocol, authentication handshake, heartbeat, or multi-client connection registry.
- There is no UDP discovery service or playback datagram protocol.
- There is no browser-to-local-agent bridge.
- There is no room chat, membership, presence, or playback synchronization.
- HTTPS/TLS termination is not configured.
- Network health indicators do not exist.
- The final documentation and LAN test report do not exist.

### 7.2 Incomplete or risky existing areas

- The result player displays only one subtitle track at a time; dual subtitles are not supported.
- Background processing is in-process and not durable across backend restarts.
- There is no cancellation, resumable upload, or durable worker lease.
- Processing target languages are currently presented as “one language per run” in the UI even though backend structures support multiple targets.
- The older `frontend/src/services/api.ts` silently falls back to mock data and uses fixed localhost URLs. It appears unused but should be confirmed and retired carefully.
- API documentation and README examples do not consistently match the active upload contract. The backend expects a JSON string in multipart field `targets`, not repeated `target_languages` fields.
- The default development `SECRET_KEY` is unsafe for a shared or production deployment.
- CORS is configured, but HTTPS, trusted proxy behavior, and secure deployment headers are not.
- Static media access relies on unguessable paths rather than explicit authorization. A shared multi-user/LAN deployment may require protected download/stream endpoints or signed URLs.
- Raw generated files and provider error text may expose filesystem/provider details unless errors are normalized.
- Custom JWT code validates signature and expiry but currently has no issuer, audience, token ID, refresh-token, or revocation strategy.
- Processing status has polling but no push channel.
- Room/video synchronization cannot safely use browser UDP directly.

## 8. Possible conflicts and constraints

1. **Browser networking constraint:** React in a normal browser cannot open arbitrary raw TCP or UDP sockets. Implementing them in frontend JavaScript would be fake and must be rejected.
2. **UDP reliability:** UDP is suitable for discovery and low-latency playback hints, but it cannot be the sole authoritative source for room membership or playback state. TCP/database state must repair loss and reordering.
3. **Authentication across protocols:** REST JWTs cannot simply be trusted when copied into arbitrary UDP datagrams. TCP should authenticate a session and establish a short-lived room/session identity; UDP messages need a session token/MAC or server-side endpoint binding.
4. **Multiple server processes:** an in-memory TCP room registry conflicts with multi-worker FastAPI deployment. The first demo can use one network service process; later scaling requires shared state/pub-sub.
5. **Background processing load:** Whisper and FFmpeg are CPU/GPU intensive. Running them in the same process as room/network handling could cause latency and disconnects.
6. **Playback source switching:** changing dubbed video sources while preserving current playback time is already handled locally, but room synchronization must suppress feedback loops when applying remote play/pause/seek.
7. **Clock differences:** playback datagrams need monotonic server sequencing and measured clock offset rather than trusting client wall clocks.
8. **TLS terminology:** the current project uses HTTP, not HTTPS. HTTPS requires a reverse proxy/certificate for the LAN demo or a documented development certificate workflow.
9. **Database evolution:** new entities must be added through forward-only Alembic migrations without renaming or replacing current video/transcript tables.
10. **Working tree state:** the repository already contains uncommitted edits in backend pipeline/provider/media files, frontend player files, tests, and Docker entrypoint. Future phases must preserve and review these user changes before modifying overlapping files.

## 9. Proposed final architecture

### 9.1 Components

```mermaid
flowchart TB
    subgraph PC_A[Client computer A]
      WebA[Existing React UI]
      AgentA[Local LAN client/agent]
      WebA <-->|Loopback WebSocket/HTTP| AgentA
    end

    subgraph PC_B[Client computer B]
      WebB[Existing React UI]
      AgentB[Local LAN client/agent]
      WebB <-->|Loopback WebSocket/HTTP| AgentB
    end

    subgraph Server[Central server]
      Proxy[HTTPS reverse proxy]
      API[FastAPI REST API]
      Worker[AI/media worker]
      Net[TCP + UDP network service]
      DB[(PostgreSQL)]
      Files[(Media storage)]
    end

    WebA & WebB -->|HTTPS REST/media| Proxy
    Proxy --> API
    AgentA & AgentB <-->|Raw persistent TCP| Net
    AgentA & AgentB -.->|UDP discovery + sync| Net
    API --> DB
    Net --> DB
    API --> Worker
    Worker --> DB
    Worker --> Files
```

Recommended responsibilities:

- **React web client:** retain the current UI, video element, REST authentication, upload, AI panels, room/chat views, and visible network state received from the local agent.
- **Local LAN client/agent:** a small Python application is the lowest-risk fit for the current stack. It broadcasts UDP discovery, owns raw TCP and UDP sockets, reconnects/heartbeats, and exposes only loopback WebSocket/HTTP to the browser. An Electron wrapper is an alternative, but would add a second desktop runtime and packaging burden.
- **FastAPI REST API:** remains responsible for authentication, users, videos, subtitles, AI requests, room CRUD, authorization, and database access.
- **Network service:** an asyncio Python process owns persistent TCP connections and UDP sockets. It validates an API-issued network ticket, maintains active connections, sends reliable room/chat/control events, and publishes authoritative room state.
- **AI/media worker:** isolates Whisper, LLM, Azure, and FFmpeg work from interactive network services. A durable queue should be introduced before production-like multi-client testing.
- **PostgreSQL:** authoritative durable state for users, videos, AI artifacts, rooms, membership history, messages, and playback snapshots.
- **Reverse proxy:** terminates HTTPS, routes `/api`, `/media`, and optionally WebSocket traffic, and serves the frontend.

### 9.2 Protocol allocation

| Protocol | Correct use |
|---|---|
| HTTPS/REST | Login/register, videos, upload/download metadata, subtitles, AI requests, room CRUD, database-backed operations |
| TCP | Authenticated persistent client session, room commands, chat, membership/presence, selected video/subtitle, authoritative state, heartbeat/notifications |
| UDP broadcast | Discover available PolyVoice servers on a LAN |
| UDP unicast/multicast | Low-latency play/pause/seek/timestamp hints with sequence numbers; never sole authority |
| Loopback WebSocket/HTTP | Safe bridge between browser React UI and the local raw-socket agent |

### 9.3 TCP message framing

Use UTF-8 JSON with a 4-byte unsigned big-endian length prefix. Every envelope should include:

```json
{
  "version": 1,
  "type": "CHAT",
  "requestId": "uuid",
  "roomId": "ROOM001",
  "sentAt": "2026-10-02T10:00:00Z",
  "payload": {}
}
```

The server should acknowledge state-changing commands, reject invalid state transitions with structured errors, enforce a maximum frame size, and make disconnect cleanup idempotent.

### 9.4 UDP synchronization envelope

Playback packets should include protocol version, room/session identity, action, media position, monotonically increasing sequence number, server timestamp, and an authentication tag. Clients must ignore stale/out-of-order packets. TCP remains the source for joining state and periodic repair snapshots.

## 10. Proposed folder structure

The structure below adds focused modules while preserving all current paths:

```text
backend/
  app/
    ai/
      providers/                 # LLM interface and concrete provider
      correction_service.py
      summary_service.py
      qa_service.py
      retrieval_service.py
    network/
      protocol.py                # Shared envelopes, validation and framing
      auth.py                    # Short-lived network ticket validation
      tcp_server.py
      connection_manager.py
      room_runtime.py
      udp_discovery.py
      udp_sync.py
    api/v1/endpoints/
      ai.py
      rooms.py
      subtitles.py
    models/
      ai_summary.py
      ai_conversation.py
      ai_message.py
      watch_room.py
      room_member.py
      chat_message.py
      video_progress.py
    repositories/
      ai_repository.py
      room_repository.py
      chat_repository.py
    services/
      ai_service.py
      room_service.py
    workers/
      processing_worker.py
    schemas/
      ai.py
      room.py
      network.py
  tests/
    network/
    ai/
    api/
    integration/
  network_server.py             # Dedicated process entry point

lan-client/
  polyvoice_client/
    discovery.py
    tcp_client.py
    udp_sync.py
    bridge_server.py
    state.py
  tests/
  pyproject.toml

frontend/src/
  api/
    ai.ts
    rooms.ts
  network/
    bridgeClient.ts
    networkContext.tsx
    playbackSync.ts
  components/
    ai/
    rooms/
    network/
  pages/
    AIAssistantPage.tsx          # Or an integrated player panel
    WatchRoomPage.tsx
    NetworkStatusPage.tsx

docs/
  01_Project_Overview.md
  02_Requirements.md
  03_System_Architecture.md
  04_Database_Design.md
  05_TCP_Protocol.md
  06_UDP_Protocol.md
  07_HTTPS_API.md
  08_AI_Pipeline.md
  09_Testing.md
  10_Deployment.md
```

Exact filenames should be confirmed in the relevant phase before implementation; this plan intentionally follows current backend naming and avoids a broad refactor.

## 11. Development roadmap

Each phase is a separate acceptance gate. Do not continue until its tests pass and the user explicitly says to continue.

### Phase 1 — Stabilize the current video system

- Establish a reproducible Python environment and run the existing backend suite.
- Run PostgreSQL/Alembic and API integration tests.
- Exercise upload → process → playback with configured Azure/Whisper/FFmpeg dependencies.
- Confirm or fix API contract/documentation drift.
- Add dual-subtitle rendering without replacing the player.
- Confirm the old mock API module is unused before removal.

Acceptance: current upload, processing, translation, subtitle switching, dubbing, playback, deletion, frontend build, lint, and relevant tests pass.

### Phase 2 — Complete and clarify the AI video pipeline

- Add a subtitle-correction stage through a provider abstraction.
- Preserve original recognized text and corrected text separately or with revision metadata.
- Add explicit subtitle/transcript endpoints where needed.
- Make progress stages match the documented pipeline.
- Add failure/retry tests for each provider boundary.

Acceptance: timestamped transcript, corrected source subtitles, translations, and stored outputs are traceable and regression-tested.

### Phase 3 — AI video assistant

- Add summary/topic/keyword persistence and idempotent generation.
- Ground Q&A only in transcript segments.
- Return cited segment IDs, timestamps, and relevant text.
- Add an assistant panel to the current result page.
- Test prompt injection in transcript content, empty transcripts, long videos, and unsupported provider states.

Acceptance: no fake answers; every answer is grounded or explicitly states insufficient evidence.

### Phase 4 — TCP client/server

- Freeze and document the versioned length-prefixed JSON protocol.
- Build the asyncio TCP server and dedicated local client/agent.
- Add network tickets derived from authenticated HTTPS sessions.
- Add connection registry, room commands, chat transport, heartbeat, cleanup, limits, logs, and concurrency tests.

Acceptance: multiple real client processes connect, authenticate, exchange reliable events, and clean up correctly.

### Phase 5 — UDP LAN discovery

- Define a versioned discovery request/response and dedicated port.
- Implement broadcast discovery in the local agent and responses in the network service.
- Support timeout, multiple results, deduplication, manual IP fallback, and actionable firewall diagnostics.

Acceptance: two LAN clients discover a real server without a hard-coded IP.

### Phase 6 — Watch Together

- Add room persistence and authoritative playback state.
- Use TCP for join/snapshot/repair and UDP for low-latency playback hints.
- Add sequence numbers, drift thresholds, rate limiting, and remote-event suppression.
- Integrate with the existing HTML5 video element through a narrow player event interface.

Acceptance: two or more clients converge after play, pause, seek, packet loss, and reconnect without feedback loops.

### Phase 7 — Watch-room chat

- Persist messages and deliver them over TCP.
- Add online/offline presence and membership-aware authorization.
- Add the room chat panel and optional timestamped subtitle sharing.

Acceptance: only room members exchange ordered, attributed messages and reconnect safely.

### Phase 8 — HTTPS REST API and security

- Organize missing subtitle, AI, and room endpoints while keeping compatible routes.
- Add TLS termination and secure deployment instructions.
- Protect media access as required for the shared deployment.
- Harden secrets, origins, token/network-ticket lifecycle, limits, and logs.

Acceptance: no committed secrets, production/demo traffic uses HTTPS, authorization tests cover cross-user access.

### Phase 9 — Final UI/UX

- Add Home/Profile/Assistant/Watch Room/Network Status experiences without rewriting working pages.
- Display only measured REST/TCP/UDP states.
- Improve responsive dual-subtitle, assistant, participant, and chat layouts.

Acceptance: all displayed statuses derive from actual health/session events and the UI remains responsive.

### Phase 10 — Testing

- Add protocol unit tests, multi-process integration tests, packet loss/reordering tests, REST authorization tests, and AI grounding tests.
- Execute the specified three-PC LAN scenario.
- Record exact inputs, expected result, actual result, evidence, and PASS/FAIL in `TESTING_REPORT.md`.

Acceptance: critical scenario passes on real LAN hardware or limitations are explicitly marked FAIL with evidence.

### Phase 11 — Documentation

- Create the ten requested documents and Mermaid diagrams from the implemented system, not the proposal alone.
- Keep protocol schemas, ports, routes, database fields, and deployment commands synchronized with code.

Acceptance: a new operator can install, run, test, and explain the architecture from the documents.

### Phase 12 — Final demo mode

- Add deterministic startup/health checks and demo data/setup where legitimate.
- Run the complete demo rehearsal on server plus two clients.
- Create `DEMO_GUIDE.md` with exact commands, expected screens, troubleshooting, and required screenshots.

Acceptance: the documented sequence is reproducible without fake AI or fake network indicators.

## 12. Phase 0 verification status

Checks performed on 2026-10-02:

| Check | Result | Evidence |
|---|---|---|
| Frontend production build | PASS | TypeScript build and Vite production bundle completed successfully; 1,857 modules transformed |
| Frontend lint | PASS | Oxlint completed with exit code 0 |
| Backend automated tests | NOT RUN | The system `python` command is unavailable and the Windows `py` launcher points to a missing Python 3.12 executable |
| Backend runtime/API | NOT VERIFIED IN PHASE 0 | Requires a working Python/Docker runtime, PostgreSQL, FFmpeg, migrations, and configuration |
| Azure translation/TTS | NOT VERIFIED LIVE | Requires valid external credentials and network access |
| Whisper processing | NOT VERIFIED LIVE | Requires working Python runtime and model availability |
| Source regression risk from Phase 0 | NONE | Only this Markdown analysis file was added |

The repository contains meaningful backend tests for authentication, upload validation, video lifecycle, translation, voice caching, processing retries, partial failure, Whisper progress, subtitle timestamps, FFmpeg integration, and media pipeline output. Their presence is encouraging but does not replace executing them in Phase 1.

## 13. Immediate recommendation for Phase 1

Before adding any new feature, repair or select a usable Python environment, install `backend/requirements-dev.txt`, run the complete backend suite, start the Docker stack, apply Alembic migrations, and test one real short video end-to-end. Phase 1 should then address only failures observed in that baseline plus dual subtitles and the confirmed stale frontend API module. Networking, new AI features, and schema additions should remain out of scope until that gate passes.

