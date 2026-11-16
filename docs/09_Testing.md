# 09 — Testing

Run backend tests:

```powershell
cd backend
.venv\Scripts\python.exe -B -m pytest tests/ -q -p no:cacheprovider
```

Build the desktop from the repository root with JDK 17:

```powershell
cd apps/desktop-javafx
.\mvnw.cmd clean package
.\mvnw.cmd javafx:run
```

Coverage includes authentication, ownership, uploads, real FFmpeg output, provider retries/caching, corrected transcript export, failed regeneration preserving prior files/rows, bounded AI context/citations, Watch Room ownership/membership/direct WebSocket auth/playback/chat/presence/host transfer, preserved raw TCP/UDP compatibility, signed media expiry/range, and production security settings.

URL-source coverage includes canonical YouTube URL parsing, DNS/private-network rejection, metadata-only analysis, provider hardening, size/duration/audio-video constraints, partial-download cleanup, authenticated registration, one-time acquisition, retry reuse, source-aware progress and upload regressions. Live YouTube analysis is an explicit acceptance check because it requires Internet access; unit tests use a fake yt-dlp adapter and do not contact YouTube.

Live Azure is opt-in and may incur provider charges. In an authorized environment with credentials, run:

```powershell
$env:POLYVOICE_RUN_LIVE = '1'
.venv/Scripts/python.exe -m pytest tests/test_live_azure.py -q -p no:cacheprovider
Remove-Item Env:POLYVOICE_RUN_LIVE
```

## Architecture refactor verification (2026-11-16)

| Check | Result |
|---|---|
| Backend baseline | 114 passed, 3 skipped, 54 subtests passed. One TLS integration test timed out during shutdown. |
| Backend after refactor | 115 passed, 3 skipped, 54 subtests passed. Both Watch Room WebSocket paths, TCP/UDP, migration fixtures and the synthetic video pipeline ran in the suite. |
| API contract | Full OpenAPI JSON matched the baseline. |
| Azure live smoke | 3 passed, using synthetic inputs for translation and speech. |
| Desktop and native services | Maven build passed on JDK 17. The smoke check launched JavaFX, loaded the theme and Lucide, and exercised search, URL entry, navigation and connection states. The real FastAPI health response reported PostgreSQL, FFmpeg and ffprobe ready. |
| Docker | Base and HTTPS Compose configurations validated. Container startup remains pending because the Docker Engine was unavailable. |
| Field acceptance | Live full-video STT-to-mux, live LLM and the three-PC LAN run remain pending. |

Earlier web-phase results and screenshots are recorded in the [historical testing report](reports/TESTING_REPORT.md).

Resilience tests use the real Azure SDK against a loopback HTTP server: 502 recovery, persistent 503 retry budget and socket read timeout. Cached retry API tests verify ownership, missing-transcript rejection, corrected-text preservation and no STT/audio extraction. Real FFmpeg tests cover small TTS overrun without a redundant synthesis call; WAV duration tests exercise header reads and unsupported-format fallback.

The 119-segment transport regression uses production client construction and asserts API `3.0`, `from`/`to`, JSON array body and all segment results over real HTTP. It failed with SDK 2.0.0 (wire API `2026-06-06`) and passed with pinned SDK 1.0.1. This pin intentionally retains the v3 contract; upgrading requires passing this test and a video-sized live acceptance probe, not only a one-sentence smoke. The public 1.0.1 client cannot accept an explicit `api_version` due to an upstream duplicate-argument constructor bug; no site-packages edits or private client import workaround is used.

`tests/serve_processing_fixture.py` starts an isolated API on port 8007 with temporary SQLite. It simulates a rejected first retry and a successful second retry. The room fixture and the historical three-PC web rehearsal are documented separately. [Historical demo guide](reports/DEMO_GUIDE.md)

For a LAN acceptance run, record screenshots, firewall state, measured drift and the configured Azure/LLM model names alongside the results.
