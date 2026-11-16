# PolyVoice All Phases Implementation Plan

Historical web-phase plan. [Current architecture](../architecture/03_System_Architecture.md)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Extend the existing PolyVoice application with stable dual-subtitle playback, transcript-grounded AI assistance, real TCP/UDP networking, synchronized watch rooms, chat, security, testing, documentation, and a reproducible demo without replacing working functionality.

**Architecture:** Keep React, FastAPI, PostgreSQL, the existing media pipeline, and current models. Add an OpenAI-compatible LLM provider behind a service interface, additive Alembic models, a shared room hub used by browser WebSocket clients and raw TCP clients, and UDP services for discovery and low-latency playback hints. Browser code uses HTTPS/WebSocket only; raw sockets remain in backend and a dedicated Python LAN client.

**Tech Stack:** React 19, TypeScript, FastAPI, SQLAlchemy 2, PostgreSQL, asyncio TCP/UDP, WebSocket, faster-whisper, Azure Translator/Speech, FFmpeg, OpenAI-compatible HTTP API.

**Spec:** `PROJECT_ANALYSIS.md`

## Global Constraints

- Preserve all current working video, subtitle, translation, UI, API, database, and configuration behavior.
- Do not fake AI output or network health.
- Browsers never open arbitrary raw TCP/UDP sockets.
- Add schema only through Alembic migrations.
- Secrets remain environment variables.
- Every phase records changes, files, verification, and remaining limitations in `PHASE_PROGRESS.md`.
- Existing user changes in the dirty worktree must not be overwritten.

## Review Focus

- Invalid or expired network identity must be rejected before room or chat access.
- Lost, duplicated, and out-of-order playback messages must not produce event loops.
- AI answers with invalid transcript citations must be rejected or returned as ungrounded.
- Cross-user owner endpoints remain forbidden; room members receive only the explicitly selected shared video through a member-scoped route.
- Missing provider credentials must produce explicit unavailable responses, never fabricated content.

---

### Task 1: Establish and stabilize the current baseline

**Files:**
- Modify: `frontend/src/components/video/VideoPlayer.tsx`
- Modify: `frontend/src/pages/VideoPlayerPage.tsx`
- Create: `frontend/src/utils/subtitles.ts`
- Test: existing frontend build/lint and backend suite

**Interfaces:**
- Consumes: existing `ApiVideoResult.subtitle_tracks`
- Produces: two independently selectable subtitle URLs rendered as a non-looping overlay

- [x] Verify the current build, lint, and available backend test environment.
- [x] Add parsing and active-cue selection tests or pure functions.
- [x] Extend the player with primary and translated subtitle overlays.
- [x] Verify single-subtitle, dual-subtitle, audio switching, build, and lint.
- [x] Record Phase 1 in `PHASE_PROGRESS.md`.

### Task 2: Add corrected transcripts and transcript-grounded AI

**Files:**
- Create: `backend/app/ai/provider.py`
- Create: `backend/app/ai/service.py`
- Create: `backend/app/models/ai_summary.py`
- Create: `backend/app/models/ai_conversation.py`
- Create: `backend/app/schemas/ai.py`
- Create: `backend/app/api/v1/endpoints/ai.py`
- Create: `backend/alembic/versions/*_add_ai_assistant.py`
- Modify: `backend/app/models/transcript.py`
- Modify: `backend/app/api/dependencies.py`
- Modify: `backend/app/api/v1/router.py`
- Modify: `backend/app/core/config.py`
- Modify: `backend/.env.example`
- Test: `backend/tests/test_ai_service.py`, API authorization tests

**Interfaces:**
- Consumes: owned video and timestamped transcript segments
- Produces: correction, summary/topics/keywords, and answers with validated segment citations

- [x] Write failing provider/service tests for missing configuration, structured output, citations, and empty transcripts.
- [x] Add additive persistence models and migration.
- [x] Implement the provider and service with explicit JSON contracts.
- [x] Add owned-video REST endpoints.
- [x] Integrate correction into processing without deleting recognized text.
- [x] Verify service/API tests and record Phases 2–3.

### Task 3: Add persistent watch-room data and protocol primitives

**Files:**
- Create: `backend/app/models/watch_room.py`
- Create: `backend/app/models/chat_message.py`
- Create: `backend/app/models/video_progress.py`
- Create: `backend/app/schemas/room.py`
- Reuse: existing SQLAlchemy session/service repository conventions (no redundant room repository)
- Create: `backend/app/services/room_service.py`
- Create: `backend/alembic/versions/*_add_watch_rooms.py`
- Create: `backend/app/network/protocol.py`
- Test: `backend/tests/test_room_service.py`, `backend/tests/test_network_protocol.py`

**Interfaces:**
- Produces: authorized room CRUD, membership, durable chat, playback snapshots, and versioned envelopes

- [x] Write failing model/service/protocol tests.
- [x] Add tables with cascade and uniqueness constraints.
- [x] Implement room authorization and lifecycle.
- [x] Implement bounded length-prefixed JSON framing and validation.
- [x] Verify and record the data foundation for Phases 4–7.

### Task 4: Add raw TCP and UDP networking

**Files:**
- Create: `backend/app/network/application.py` (one authoritative TCP hub)
- Create: `backend/app/network/tcp_server.py`
- Create: `backend/app/network/udp_discovery.py`
- Create: `backend/app/network/udp_sync.py`
- Create: `backend/network_server.py`
- Create: `lan-client/polyvoice_client/*`
- Modify: `docker-compose.yml`
- Modify: backend configuration/example environment
- Test: `backend/tests/test_network_transport.py`, `test_network_protocol.py`, `test_udp_session_sync.py`, `test_network_rooms_integration.py`

**Interfaces:**
- Consumes: network ticket and room service
- Produces: concurrent TCP sessions, discovery replies, playback datagrams, heartbeat, cleanup, and logs

- [x] Write failing async loopback tests for framing, concurrent clients, cleanup, discovery, and stale playback packets.
- [x] Implement TCP server with authenticated command dispatch, bounded frames and stalled-send timeout.
- [x] Implement UDP discovery and sync with sequence checks.
- [x] Add a real CLI LAN client for multi-PC testing.
- [x] Verify loopback multi-client scenarios and record Phases 4–6.

### Task 5: Add REST/WebSocket room adapter and frontend Watch Room

**Files:**
- Create: `backend/app/api/v1/endpoints/rooms.py`
- Create: `frontend/src/api/rooms.ts`
- Create: `frontend/src/network/playbackSync.ts`, `roomSubtitles.ts`
- Create: `frontend/src/pages/WatchRoomPage.tsx`
- Reuse: existing player/subtitle selectors in `WatchRoomPage.tsx`
- Modify: `frontend/src/routes/AppRoutes.tsx`
- Modify: `frontend/src/components/video/VideoPlayer.tsx`
- Test: backend API tests and frontend build/lint

**Interfaces:**
- Produces: browser-safe room creation/join, shared playback, participant state, and reliable chat over WebSocket/TCP hub

- [x] Add endpoint and WebSocket authorization tests.
- [x] Add room API and browser WebSocket adapter.
- [x] Expose imperative player state/events with remote-event suppression.
- [x] Build Watch Room chat, participants, video, and measured connection indicators.
- [x] Verify two browser sessions locally and record Phase 7.

### Task 6: Harden deployment and finish the UI

**Files:**
- Modify: `docker-compose.yml`
- Create/Modify: reverse-proxy TLS configuration and environment examples
- Create: `frontend/src/pages/NetworkStatusPage.tsx`
- Modify: layout/navigation and result assistant UI
- Modify: `README.md`

**Interfaces:**
- Produces: explicit HTTP development mode, HTTPS demo mode, secure configuration, and real health/status screens

- [x] Add security configuration tests and cross-user authorization tests.
- [x] Add reverse-proxy/TLS demo configuration without committed secrets.
- [x] Add assistant and measured network status UI.
- [x] Verify frontend build/lint and parse container configuration; record Docker runtime NOT RUN.
- [x] Record Phases 8–9.

### Task 7: Full verification, documentation, and demo

**Files:**
- Create: `TESTING_REPORT.md`
- Create: `docs/01_Project_Overview.md` through `docs/10_Deployment.md`
- Create: `DEMO_GUIDE.md`
- Update: `PHASE_PROGRESS.md`

**Interfaces:**
- Produces: evidence-backed reports and reproducible university demo instructions

- [x] Run backend unit/integration/API/network tests in an available runtime.
- [x] Run frontend lint and production build.
- [x] Parse Compose YAML and run available local smoke tests; Docker runtime remains NOT RUN.
- [x] Write PASS/FAIL results without claiming unavailable three-PC or cloud-provider checks.
- [x] Create all requested Mermaid diagrams and protocol/deployment documentation.
- [x] Write exact demo commands and troubleshooting.
- [x] Self-review all phase requirements and record Phases 10–12.

## Final implementation record — 2026-10-02

Checked items describe implemented/locally verified work. They do not claim deployment/hardware/cloud acceptance. See PHASE_PROGRESS.md and TESTING_REPORT.md for external gates: Docker/PostgreSQL upgrades, live LLM, complete STT/cloud workflow, certificate trust/firewall and three-PC drift/discovery. Final automated suite: 71 backend tests + 11 subtests (1 default live skip), 4 frontend tests, lint/build PASS; Azure live smoke separately PASS. Two-account browser room/player QA and responsive 390px layout inspected with saved screenshots. No commits/pushes or real DB mutations performed.

