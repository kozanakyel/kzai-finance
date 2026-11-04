import { getJson, requireEnv } from './http';

// A routed call can try several paid providers, so cap each one well below Treg's $1 default.
const MAX_COST_USD = '0.05';

export async function tregCall<T = any>(endpointId: string, body: unknown, signal?: AbortSignal): Promise<T> {
  const token = requireEnv('TREG_API_KEY');
  const base = process.env.TREG_BASE_URL ?? 'https://treg.to';
  const answer = await getJson<{ output: T }>(`${base}/call/${endpointId}`, {
    method: 'POST',
    headers: { 'X-Treg-Token': token, 'X-Treg-Route-Max-Cost': MAX_COST_USD },
    body,
    signal,
    timeoutMs: 60_000,
  });
  return answer.output;
}
