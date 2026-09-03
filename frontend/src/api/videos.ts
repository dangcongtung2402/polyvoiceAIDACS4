import type { TargetVoiceSetting } from '../types/voice';
import type {
  ApiVideoDetail,
  ApiVideoListItem,
  ApiVideoResult,
  CreatedVideo,
} from '../types/video';
import { requestJson } from './client';

export async function createVideo(
  file: File,
  title: string,
  sourceLanguage: string,
  selectedLanguages: string[],
  voiceSettings: Record<string, TargetVoiceSetting>,
  generateSubtitles: boolean,
): Promise<CreatedVideo> {
  const targets = selectedLanguages.map((languageCode) => ({
    language_code: languageCode,
    voice_id: voiceSettings[languageCode]?.voiceId || null,
    speech_rate: voiceSettings[languageCode]?.speechRate ?? 0,
    generate_subtitle: generateSubtitles,
  }));
  const form = new FormData();
  form.append('file', file);
  form.append('title', title);
  form.append('source_language', sourceLanguage);
  form.append('targets', JSON.stringify(targets));
  form.append('generate_subtitles', String(generateSubtitles));
  return requestJson<CreatedVideo>('/videos', {
    method: 'POST',
    body: form,
  });
}

export function listVideos(search = '', status = ''): Promise<ApiVideoListItem[]> {
  const params = new URLSearchParams();
  if (search.trim()) params.set('search', search.trim());
  if (status) params.set('status', status);
  const query = params.toString();
  return requestJson<ApiVideoListItem[]>(`/videos${query ? `?${query}` : ''}`);
}

export function getVideo(id: string): Promise<ApiVideoDetail> {
  return requestJson<ApiVideoDetail>(`/videos/${encodeURIComponent(id)}`);
}

export function getVideoResult(id: string): Promise<ApiVideoResult> {
  return requestJson<ApiVideoResult>(
    `/videos/${encodeURIComponent(id)}/result`,
  );
}

export function deleteVideo(id: string): Promise<{
  id: string;
  deleted: boolean;
  freed_bytes: number;
}> {
  return requestJson(`/videos/${encodeURIComponent(id)}`, { method: 'DELETE' });
}
