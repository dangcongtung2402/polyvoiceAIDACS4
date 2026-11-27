# 03 — System Architecture

```mermaid
flowchart TB
  subgraph Clients
    A[JavaFX desktop]
    C[Python LAN client]
  end
  G[HTTPS Nginx :8443]
  API[FastAPI :8000]
  V[Video use cases]
  N[TCP room hub :5000]
  D[Discovery UDP :5001]
  S[Signed sync UDP :5002]
  DB[(PostgreSQL)]
  M[(Protected media storage)]
  A -->|REST and media| G
  A -->|REST and media on localhost| API
  G <-->|REST / WebSocket| API
  C -->|Network ticket| API
  API --> V
  API <-->|Room-code WebSocket bridge| N
  V --> DB
  V --> M
  API --> DB
  C <-->|Framed TCP / TLS| N
  C <-.-> D
  C <-.-> S
  S <-->|Authoritative commands and notifications| N
  N --> DB
  API --> M
```

The desktop uses the Python API for health, authentication, video creation, library search and processing status. It saves video and subtitle output from signed media URLs. The direct Watch Room WebSocket `/api/v1/ws/rooms/{room_id}` uses FastAPI's in-process connection registry. The room-code endpoint `/api/v1/rooms/ws/{code}` forwards to the TCP hub. PostgreSQL stores membership, chat and canonical playback state. Running more than one Watch Room replica requires shared event distribution and presence.

## Repository boundaries

| Package or directory | Responsibility |
|---|---|
| `apps/desktop-javafx` | JavaFX feature views and ViewModels. The dashboard binds navigation and backend health state. `features/video` handles the signed-in creation flow, the library, job polling and result downloads. `core/backend` provides shared address handling and the asynchronous health client. `shared/ui` renders Lucide icons. |
| `apps/lan-client` | Python CLI for framed TCP/TLS and signed UDP. |
| `backend/app/api` | HTTP and WebSocket contracts, authenticated dependency wiring. |
| `backend/app/application/video` | Ingestion, processing, results and dubbing orchestration. Existing use cases receive provider adapters through the API dependency wiring. Application code still uses the existing SQLAlchemy unit of work and response schemas. |
| `backend/app/domain` | Audio/subtitle timeline value types and subtitle validation that depend only on the Python standard library. |
| `backend/app/services` | Media, input-source, STT, translation and TTS adapters alongside existing feature services for auth, subtitles and Watch Room. SQLAlchemy persistence uses `db/`, `models/` and `repositories/`. |
| `deploy/` and root Compose files | Nginx gateway, backend/network containers and database. Backend configuration and video storage resolve under the existing backend location. |

For startup and verification commands, see the [desktop guide](../../apps/desktop-javafx/README.md), [deployment guide](../10_Deployment.md) and [test guide](../09_Testing.md).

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

## Direct Watch Room WebSocket sequence

```mermaid
sequenceDiagram
  participant A as Host API client
  participant API as FastAPI REST / WS
  participant DB as Database
  participant B as Guest API client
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
  Note over H,P: The signed UDP transport delivers playback events through the TCP room hub
```
