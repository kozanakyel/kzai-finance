import { getJson, requireEnv } from './http';

export async function kzaiGet<T = any>(path: string, signal?: AbortSignal): Promise<T> {
  const key = requireEnv('KZAI_API_KEY');
  const base = process.env.KZAI_API_BASE ?? 'https://api.kzai.org';
  return getJson<T>(`${base}${path}`, { headers: { Authorization: `Bearer ${key}` }, signal });
}
