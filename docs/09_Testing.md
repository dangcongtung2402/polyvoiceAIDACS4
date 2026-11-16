# 09 — Testing

Run backend tests:

```powershell
cd backend
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
```

Run frontend checks:

```powershell
cd frontend
node --test src/network/*.test.ts src/rooms/*.test.ts src/utils/*.test.ts
npm run lint
npm run build
```

Coverage includes authentication, ownership, uploads, real FFmpeg output, provider retries/caching, corrected transcript export, failed regeneration preserving prior files/rows, bounded AI context/citations, Watch Room ownership/membership/direct WebSocket auth/playback/chat/presence/host transfer, preserved raw TCP/UDP compatibility, signed media expiry/range, and production security settings.

URL-source coverage includes canonical YouTube URL parsing, DNS/private-network rejection, metadata-only analysis, provider hardening, size/duration/audio-video constraints, partial-download cleanup, authenticated registration, one-time acquisition, retry reuse, source-aware progress and upload regressions. Live YouTube analysis is an explicit acceptance check because it requires Internet access; unit tests use a fake yt-dlp adapter and do not contact YouTube.

Live Azure is opt-in and may incur provider charges. In an authorized environment with credentials, run:

```powershell
$env:POLYVOICE_RUN_LIVE = '1'
.venv/Scripts/python.exe -m pytest tests/test_live_azure.py -q -p no:cacheprovider
Remove-Item Env:POLYVOICE_RUN_LIVE
```

Current local evidence (2026-10-04): 115 backend tests passed + 54 subtests, 3 live tests skipped by default; 18 frontend tests passed; lint/build PASS. The Watch Room migration fixture also passed upgrade → downgrade → upgrade while preserving legacy room/member/chat rows. Three-browser/three-PC acceptance has not been run and remains a manual gate.

Resilience tests use the real Azure SDK against a loopback HTTP server: 502 recovery, persistent 503 retry budget and socket read timeout. Cached retry API tests verify ownership, missing-transcript rejection, corrected-text preservation and no STT/audio extraction. Real FFmpeg tests cover small TTS overrun without a redundant synthesis call; WAV duration tests exercise header reads and unsupported-format fallback.

The 119-segment transport regression uses production client construction and asserts API `3.0`, `from`/`to`, JSON array body and all segment results over real HTTP. It failed with SDK 2.0.0 (wire API `2026-06-06`) and passed with pinned SDK 1.0.1. This pin intentionally retains the v3 contract; upgrading requires passing this test and a video-sized live acceptance probe, not only a one-sentence smoke. The public 1.0.1 client cannot accept an explicit `api_version` due to an upstream duplicate-argument constructor bug; no site-packages edits or private client import workaround is used.

`tests/serve_processing_fixture.py` is isolated browser QA on API port 8007 and Vite port 5176 (`VITE_API_BASE_URL=http://127.0.0.1:8007/api/v1`). It uses temporary SQLite, a deliberately rejected first retry and successful synthetic second retry. The fixture disables voice/preview cloud calls; its outputs are not AI results. DEMO_GUIDE.md documents the separate room fixture and three-PC rehearsal. Neither fixture replaces real video/cloud acceptance.

The authoritative execution record is `TESTING_REPORT.md`. Use `DEMO_GUIDE.md` for the real three-PC acceptance test. Record screenshots, firewall state, actual drift, Azure/LLM model names, and failures; do not replace missing evidence with expected results.
