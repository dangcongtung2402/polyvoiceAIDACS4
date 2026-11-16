# 02 — Requirements

## Functional requirements

1. Authenticate users and isolate owned videos.
2. Upload, validate, store, list, play, and delete videos.
3. Generate transcript, SRT/VTT, translations, synthesized speech, and muxed outputs.
4. Preserve recognized transcript while optionally storing AI correction.
5. Generate real summaries/topics/keywords and transcript-grounded answers with timestamps.
6. Create/join rooms, synchronize playback, show presence, and exchange durable chat.
7. Demonstrate HTTPS/REST, persistent raw TCP, UDP discovery/sync, and multiple clients.
8. Never report simulated AI or network state as real.

## Non-functional requirements

- Additive Alembic migrations and backward-compatible APIs.
- Length-bounded/versioned messages, validated JSON, authentication, cleanup, and logs.
- Responsive JavaFX Dashboard. The LAN client uses the dedicated TCP/UDP transport.
- Secrets and certificate private keys remain outside Git.
- Provider/network failures return explicit errors and preserve completed artifacts.

## Acceptance constraints

Release acceptance includes a three-PC LAN rehearsal, TLS trust, and live provider verification. [Historical testing report](reports/TESTING_REPORT.md)
