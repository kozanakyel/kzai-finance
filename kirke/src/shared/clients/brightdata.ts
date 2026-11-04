import { getText, requireEnv } from './http';

export async function fetchPageMarkdown(url: string, signal?: AbortSignal): Promise<string> {
  const key = requireEnv('WEB_UNLOCKER_BRIGHTDATA_API_KEY');
  const zone = requireEnv('BRIGHTDATA_ZONE');
  return getText('https://api.brightdata.com/request', {
    method: 'POST',
    headers: { Authorization: `Bearer ${key}` },
    body: { zone, url, format: 'raw', data_format: 'markdown' },
    signal,
    timeoutMs: 90_000,
  });
}
