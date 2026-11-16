# 04 — Database Design

```mermaid
erDiagram
  USER ||--o{ VIDEO : owns
  VIDEO ||--o{ TRANSCRIPT : contains
  VIDEO ||--o{ SUBTITLE_TRACK : exports
  VIDEO ||--o{ AUDIO_TRACK : exports
  VIDEO ||--o{ PROCESSING_JOB : processes
  VIDEO ||--o{ TARGET_LANGUAGE : requests
  TARGET_LANGUAGE ||--o{ TRANSLATION : contains
  VIDEO ||--o| AI_SUMMARY : has
  USER ||--o{ AI_CONVERSATION : asks
  AI_CONVERSATION ||--o{ AI_MESSAGE : contains
  USER ||--o{ WATCH_ROOM : owns
  WATCH_ROOM ||--o{ ROOM_MEMBER : contains
  WATCH_ROOM ||--o{ CHAT_MESSAGE : contains
  VIDEO o|--o{ WATCH_ROOM : selected_in
  USER ||--o{ VIDEO_PROGRESS : tracks
  VIDEO ||--o{ VIDEO_PROGRESS : tracks
```

Existing video/transcript/translation/audio/subtitle/job tables are retained. `corrected_text` is nullable so recognized text remains auditable. AI summaries are one-per-video and conversations/messages preserve user interactions and evidence. Room codes are unique; `(room_id,user_id)` and `(user_id,video_id)` constraints prevent duplicates.

Requested Subtitle/SubtitleLanguage concepts map to the existing SubtitleTrack and its language_code plus centralized supported-language configuration; no redundant language table is introduced. Playback JSON includes revision, position, pause state and persisted host primary/secondary subtitle codes. Membership authorization uses left_at, while online state is a connection-presence concern. VideoProgress records the host's latest controlled position.

Migrations are ordered:

1. Existing pipeline and user migrations.
2. `f1a7b4c2d9e0_add_ai_assistant.py`.
3. `a2b8c5d3e1f4_add_watch_rooms.py`.
