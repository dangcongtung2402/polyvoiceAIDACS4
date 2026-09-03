import type { ProcessingStatus } from './language';

export interface VideoLanguageTrack {
  code: string;
  name: string;
  flag: string;
  status: 'original' | 'ready' | 'processing' | 'failed';
  audioUrl?: string;
  subtitleUrl?: string;
  videoUrl?: string;
  voiceId?: string;
  voiceDisplayName?: string;
}

export interface SelectedVideoFile {
  file: File;
  name: string;
  size: string;
  duration: string;
  previewUrl: string;
}

export interface CreatedVideo {
  id: string;
  title: string;
  status: string;
  source_language: string;
  duration_seconds: number;
  file_size: number;
  thumbnail_url: string | null;
}

export interface ApiVideoListItem {
  id: string;
  title: string;
  status: ProcessingStatus;
  source_language: string;
  detected_language: string | null;
  duration_seconds: number;
  file_size: number;
  thumbnail_url: string | null;
  original_video_url: string;
  overall_progress: number;
  current_step: string | null;
  created_at: string;
  target_languages: string[];
}

export interface ApiVideoDetail extends ApiVideoListItem {
  width: number | null;
  height: number | null;
  codec: string | null;
  fps: number | null;
  error_message: string | null;
}

export interface ProcessingApiResponse {
  video_id: string;
  title: string;
  thumbnail_url: string | null;
  source_language: string;
  detected_language: string | null;
  duration_seconds: number;
  status: ProcessingStatus;
  overall_progress: number;
  current_step: string | null;
  error_message: string | null;
  updated_at: string;
  common_steps: Array<{
    key: string;
    title: string;
    status: ProcessingStatus;
    progress: number;
  }>;
  languages: Array<{
    language_code: string;
    status: ProcessingStatus;
    progress: number;
    current_step: string | null;
    error_message: string | null;
  }>;
}

export interface ApiVideoResult {
  id: string;
  title: string;
  status: ProcessingStatus;
  source_language: string;
  detected_language: string | null;
  duration_seconds: number;
  file_size: number;
  width: number | null;
  height: number | null;
  thumbnail_url: string | null;
  created_at: string;
  audio_tracks: Array<{
    language_code: string;
    is_original: boolean;
    voice_id: string | null;
    voice_display_name: string | null;
    video_url: string;
  }>;
  subtitle_tracks: Array<{
    language_code: string;
    is_original: boolean;
    url: string;
  }>;
}

export interface SubtitleCue {
  startTime: number; // in seconds
  endTime: number; // in seconds
  text: string;
}

export interface MultilingualSubtitles {
  [languageCode: string]: SubtitleCue[];
}

export interface VideoItem {
  id: string;
  title: string;
  description?: string;
  thumbnail: string;
  videoUrl: string;
  duration: string; // e.g. "04:15"
  fileSize: string; // e.g. "148 MB"
  createdAt: string; // e.g. "2026-09-01"
  originalLanguage: {
    code: string;
    name: string;
    flag: string;
  };
  targetLanguages: string[]; // e.g. ['en', 'ja', 'fr']
  status: ProcessingStatus;
  progressPercentage: number;
  currentStepMessage?: string;
  languageTracks: VideoLanguageTrack[];
  subtitles: MultilingualSubtitles;
  locationTag?: string; // e.g. "Hội An, Quảng Nam"
}
