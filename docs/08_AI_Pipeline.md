# 08 — AI Pipeline

```mermaid
flowchart TD
  V[Video] --> A[FFmpeg extraction]
  A --> W[faster-whisper STT]
  W --> T[(Original timestamped transcript)]
  T --> C{SUBTITLE_CORRECTION_ENABLED}
  C -->|Configured| L[LLM punctuation / grammar / recognition correction]
  C -->|Disabled| O[Original text]
  L --> CT[(corrected_text; original unchanged)]
  CT --> S[Source SRT / VTT]
  O --> S
  CT & O --> TR[Azure translation]
  TR --> TS[Translated SRT / VTT]
  TR --> TTS[Azure Speech segments]
  TTS --> SYNC[Duration synchronization]
  SYNC --> MUX[FFmpeg dubbed video]
  CT & O --> SUM[Summary / topics / keywords]
  CT & O --> QA[Transcript-only Q&A]
  QA --> E[Validated segment IDs and timestamps]
```

Automatic correction is optional to preserve the working pipeline without LLM credentials. Enable SUBTITLE_CORRECTION_ENABLED only with LLM_API_KEY, LLM_BASE_URL and LLM_MODEL configured. It executes before source subtitle export, translation and TTS. An enabled but unavailable provider fails explicitly; it does not fabricate output.

For URL sources, processing first acquires the selected video+audio file with bounded retries, timeouts, size and duration limits, validates it with ffprobe, and creates the original local track. From audio extraction onward it uses the same faster-whisper transcript and downstream translation/TTS/subtitle/mux code as uploads. YouTube captions are intentionally not used as the official transcript.

Manual POST /ai/correct preserves recognized text and timestamps, writes corrected source subtitles, and invalidates the cached summary. Existing translated audio is not silently replaced. The UI offers /ai/regenerate to deliberately rebuild translations/subtitles/dubbing from the preserved corrected transcript without running STT again. Busy videos reject conflicting operations.

LLM requests use a configurable OpenAI-compatible chat-completions JSON endpoint. Output is validated by the application: correction returns every ID exactly once; summaries require typed fields; Q&A citations must belong to the supplied context. Invalid provider data becomes an explicit error. Timestamp validation prevents malformed subtitle files.

Long transcripts are split by LLM_CONTEXT_CHARS. Corrections merge by segment ID; summaries are map-reduced; Q&A evaluates chunks and returns supported answers with their evidence. This increases provider calls for long videos. Text/citations are validated structurally, not a mathematical guarantee of factual accuracy: assess actual grounding in the live LLM acceptance test.

Provider compatibility was checked against [official OpenAI structured-output documentation](https://developers.openai.com/api/docs/guides/structured-outputs). JSON mode guarantees JSON syntax, not this application's schema; application validation remains necessary.
