# 03 — System Architecture

```mermaid
flowchart TB
  subgraph Clients
    A[Browser A]
    B[Browser B]
    C[Python LAN client]
  end
  G[HTTPS Nginx :8443]
  UI[React / Nginx :5173]
  API[FastAPI :8000]
  N[Shared TCP hub :5000]
  D[Discovery UDP :5001]
  S[Signed sync UDP :5002]
  DB[(PostgreSQL)]
  M[(Protected media storage)]
  A & B --> G
  G --> UI
  G <-->|REST / WebSocket| API
  API --> DB
  C <-->|Framed TCP / TLS| N
  C <-.-> D
  C <-.-> S
  S <-->|Authoritative commands and notifications| N
  N --> DB
  API --> M
```

The browser does not open raw TCP/UDP sockets. Watch Room V1 uses a direct authenticated FastAPI WebSocket and an in-process connection registry; PostgreSQL stores membership, chat and canonical playback state. The existing raw TCP/UDP LAN client remains available independently. Watch Room runs one backend replica in V1; scaling it requires a shared broker and distributed presence.

## Activity diagram

```mermaid
flowchart TD
  A[Authenticated upload or public YouTube URL] --> B[Analyze/acquire and validate local media]
  B --> C[Extract WAV]
  C --> D[Whisper transcript]
  D --> E{Correction enabled?}
  E -->|Yes| F[Configured LLM correction]
  E -->|No| G[Preserve existing transcript pipeline]
  F --> H[Export source subtitle]
  G --> H
  H --> I[Azure translation]
  I --> J[Subtitles / TTS / synchronization / mux]
  J --> K[Play / summarize / ask / share in room]
```

## Browser Watch Room sequence

```mermaid
sequenceDiagram
  participant A as Host browser
  participant API as FastAPI REST / WS
  participant DB as Database
  participant B as Guest browser
  A->>API: POST /rooms with owned ready video
  B->>API: POST /rooms/join with six-character code
  A->>API: WebSocket AUTH first frame
  B->>API: WebSocket AUTH first frame
  API-->>A: ROOM_STATE and MEMBERS
  API-->>B: ROOM_STATE and MEMBERS
  A->>API: PLAY / PAUSE / SEEK / SYNC
  API->>DB: Persist canonical state and server sequence
  API-->>A: Canonical playback event
  API-->>B: Canonical playback event
  B->>API: CHAT
  API->>DB: Persist message
  API-->>A: CHAT
  API-->>B: CHAT
```

## Watch Room synchronization

```mermaid
sequenceDiagram
  participant H as Host LAN client
  participant UDP as Signed UDP sync
  participant N as TCP room hub / DB
  participant P as Passive LAN client
  H->>N: AUTH, JOIN_ROOM
  P->>N: AUTH, JOIN_ROOM
  N-->>H: Session ID and UDP key over TCP/TLS
  N-->>P: Session ID and UDP key over TCP/TLS
  H->>UDP: Signed REGISTER
  P->>UDP: Signed REGISTER
  H->>UDP: Signed PLAY / PAUSE / SEEK
  UDP->>N: Validate host; allocate authoritative revision
  UDP-->>P: Per-recipient signed PLAYBACK
  Note over H,P: Legacy LAN transport is preserved separately from browser Watch Room V1
```
