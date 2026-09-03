import type { Voice } from '../types/voice';
import { absoluteMediaUrl, requestJson } from './client';

export function getVoices(languageCode: string): Promise<Voice[]> {
  return requestJson<Voice[]>(
    `/voices?language=${encodeURIComponent(languageCode)}`,
  );
}

export async function createVoicePreview(
  languageCode: string,
  voiceId: string,
  rate: number,
): Promise<string> {
  const result = await requestJson<{ preview_url: string }>(
    '/voices/preview',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        language_code: languageCode,
        voice_id: voiceId,
        rate,
      }),
    },
  );
  return absoluteMediaUrl(result.preview_url);
}
