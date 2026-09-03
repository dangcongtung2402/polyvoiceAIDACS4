const configuredBaseUrl = (import.meta.env.VITE_API_BASE_URL ?? '').trim().replace(/\/$/, '');

export const API_BASE_URL = configuredBaseUrl
  ? configuredBaseUrl.endsWith('/api/v1')
    ? configuredBaseUrl
    : `${configuredBaseUrl}/api/v1`
  : '/api/v1';

const MEDIA_ORIGIN = /^https?:\/\//i.test(API_BASE_URL)
  ? new URL(API_BASE_URL).origin
  : '';

const ACCESS_TOKEN_KEY = 'polyvoice_access_token';

export function getAccessToken(): string {
  return localStorage.getItem(ACCESS_TOKEN_KEY) ?? '';
}

export function setAccessToken(token: string): void {
  if (token) localStorage.setItem(ACCESS_TOKEN_KEY, token);
  else localStorage.removeItem(ACCESS_TOKEN_KEY);
}

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

async function responseError(response: Response): Promise<ApiError> {
  try {
    const body = (await response.json()) as { detail?: string | Array<{ msg?: string }> };
    const detail = Array.isArray(body.detail)
      ? body.detail.map((item) => item.msg).filter(Boolean).join('; ')
      : body.detail;
    return new ApiError(detail || `Yêu cầu thất bại (${response.status})`, response.status);
  } catch {
    return new ApiError(`Yêu cầu thất bại (${response.status})`, response.status);
  }
}

export async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  const headers = new Headers(init?.headers);
  const token = getAccessToken();
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
  } catch {
    throw new ApiError('Không thể kết nối tới PolyVoice API. Hãy kiểm tra backend đang chạy.', 0);
  }
  if (!response.ok) {
    if (response.status === 401 && token) {
      window.dispatchEvent(new Event('polyvoice:unauthorized'));
    }
    throw await responseError(response);
  }
  return response.json() as Promise<T>;
}

export function absoluteMediaUrl(path: string | null | undefined): string {
  if (!path) return '';
  if (/^https?:\/\//i.test(path)) return path;
  return `${MEDIA_ORIGIN}${path}`;
}
