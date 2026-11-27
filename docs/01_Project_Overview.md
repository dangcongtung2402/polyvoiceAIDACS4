# 01 — Project Overview

PolyVoice AI is a client-server system that accepts local uploads or authorized public YouTube URLs, processes videos, generates timestamped speech transcripts, translates subtitles, creates dubbed audio, answers questions grounded in video content, and lets multiple users watch and chat in synchronized rooms. URL media is acquired into application storage and then follows the same AI pipeline as an upload.

```mermaid
flowchart LR
  Desktop[JavaFX desktop] -->|Auth, videos, processing and health| API[FastAPI]
  LAN[Dedicated LAN client] -->|Raw TCP| Net[Network service]
  LAN -.->|UDP discovery/sync| Net
  API <-->|Gateway to the same TCP hub / TLS| Net
  API --> DB[(PostgreSQL)]
  Net --> DB
  API --> AI[Whisper + Translator + Speech + LLM]
  API --> Media[FFmpeg + storage]
```

Primary actors are registered users, room hosts, room members, and the system operator. Existing video behavior remains the core; AI assistant and network capabilities are additive.

The JavaFX application supports signing in, submitting file and YouTube sources, monitoring progress, and saving video and subtitle results. The backend and LAN protocols provide the additional use cases below. [System architecture](architecture/03_System_Architecture.md)

## Use cases

```mermaid
flowchart TB
  User((User)) --> Upload[Upload video]
  User --> Process[Generate subtitles and dubbing]
  User --> Ask[Summarize / ask questions]
  Host((Room host)) --> Create[Create room]
  Host --> Control[Play / pause / seek]
  Member((Room member)) --> Join[Discover and join]
  Member --> Chat[Room chat]
  Control --> Sync[Synchronize viewers]
```
