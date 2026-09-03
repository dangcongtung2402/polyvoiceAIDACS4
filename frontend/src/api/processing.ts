import type { ProcessingApiResponse } from '../types/video';
import { requestJson } from './client';

export function startProcessing(videoId: string): Promise<{ video_id: string; status: string }> {
  return requestJson(`/videos/${encodeURIComponent(videoId)}/process`, {
    method: 'POST',
  });
}

export function getProcessingStatus(videoId: string): Promise<ProcessingApiResponse> {
  return requestJson(`/videos/${encodeURIComponent(videoId)}/processing`);
}
