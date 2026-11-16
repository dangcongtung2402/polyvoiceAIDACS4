# 07 — HTTPS REST API and media security

The FastAPI server listens on port 8000. The optional HTTPS gateway uses port 8443, with TCP TLS on port 5000. Desktop health checks use `GET /api/health`.

| Method | Route | Purpose |
|---|---|---|
| POST | /auth/register, /auth/login | Authentication |
| GET | /auth/me | Current account |
| POST / GET | /videos | Multipart upload / owned library |
| POST | /videos/url/analyze | Authenticated metadata-only analysis of a public YouTube URL |
| POST | /videos/url | Register an analyzed URL video after rights confirmation |
| GET / DELETE | /videos/{id} | Owned detail / safe deletion |
| POST | /videos/{id}/process | Background pipeline; optional reuse_transcript=true skips common transcription work |
| GET | /videos/{id}/processing, /result | Progress / signed result URLs |
| POST | /videos/{id}/ai/correct | Preserve original text, correct transcript, export corrected source subtitles |
| POST | /videos/{id}/ai/regenerate | Background translation/TTS/subtitle rebuild from existing corrected transcript |
| GET / POST | /videos/{id}/ai/summary | Cached / generated summary |
| POST | /videos/{id}/ai/ask | Transcript-grounded question and citations |
| POST | /rooms, /rooms/join | Create with owned playable video / join by 6-character code (legacy 8-character codes remain joinable) |
| GET | /rooms/{room_id}, /members, /messages, /video | Member-scoped metadata, online-capable membership, latest 50 messages and selected video |
| POST | /rooms/{room_id}/leave | Idempotent explicit leave |
| WS | /ws/rooms/{room_id} | Direct authenticated Watch Room socket |
| WS | /rooms/ws/{code} | Authenticated bridge to the TCP room hub |
| POST | /network/ticket | Two-minute network-only ticket |
| GET | /network/status | Active reachability and API transport probes |
| GET / POST | /voices, /voices/preview | Existing Azure voice operations |

All routes above use the /api/v1 prefix. Upload preserves its multipart targets JSON and one output language per processing run. Summary/Q&A/correction remain owner-scoped. Room membership allows only the selected shared video result, not the host's entire library.

URL analysis is not an open proxy: only canonical public YouTube watch/short links are accepted, DNS must resolve only to global addresses, and private/local addresses, credentials, non-default ports, playlists, live/private/age-restricted media and sources without both video and audio are rejected. Analysis does not create a database row or download media. Registration re-analyzes the URL, stores only the canonical source URL, and processing acquires the media once before the existing pipeline.

The processing response includes `can_resume`: true for failed/partially completed owned videos with detected language and saved transcript segments. POST `/videos/{id}/process?reuse_transcript=true` retains the raw/corrected transcript, selected model and voice, and rebuilds target outputs without audio extraction/STT. It returns 409 if no transcript is available or another job is already processing. Omit the query for the original full pipeline. Existing output publication remains versioned and atomic; failed regeneration does not replace the prior successful output.

Media URLs are expiring read-only signed capabilities issued by authorized result/room endpoints. /media verifies expiry, signature and path before streaming; unsigned, tampered and expired URLs return 403. HTTP range seeking is preserved. Private work/temp/upload/audio processing directories cannot be exported. Anyone holding a valid URL can read that file until expiry (default four hours): treat it as sensitive, do not log/share it outside the intended room, and reload the result page to refresh an expired URL.

Production rejects default/placeholder/short secrets and wildcard CORS. WebSocket tokens are in the first `AUTH` frame, never URL query parameters; origins are validated and identity always comes from the token. Only the host can send playback commands. Subtitle selection never enters the room protocol. Certificate/key files stay ignored. The gateway allows 2 GiB uploads and long WebSocket connections. Internet hardening still needs rate limiting, refresh/revocation, durable workers, backups and operational monitoring.
