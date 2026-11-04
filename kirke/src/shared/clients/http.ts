export class HttpError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = 'HttpError';
  }
}

export class MissingKeyError extends Error {
  constructor(name: string) {
    super(`${name} is not set, so this tool is unavailable`);
    this.name = 'MissingKeyError';
  }
}

export function requireEnv(name: string): string {
  const value = process.env[name];
  if (!value) throw new MissingKeyError(name);
  return value;
}

export type RequestOptions = {
  method?: 'GET' | 'POST';
  headers?: Record<string, string>;
  body?: unknown;
  signal?: AbortSignal;
  timeoutMs?: number;
};

const USER_AGENT = 'Mozilla/5.0 (compatible; Kirke/0.1)';

async function send(url: string, options: RequestOptions): Promise<Response> {
  const timeout = AbortSignal.timeout(options.timeoutMs ?? 20_000);
  const response = await fetch(url, {
    method: options.method ?? 'GET',
    headers: {
      'user-agent': USER_AGENT,
      ...(options.body === undefined ? {} : { 'content-type': 'application/json' }),
      ...options.headers,
    },
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
    signal: options.signal ? AbortSignal.any([options.signal, timeout]) : timeout,
  });
  if (!response.ok) {
    // Origin and path only: query strings can hold API keys.
    const { origin, pathname } = new URL(url);
    throw new HttpError(`${origin}${pathname} returned HTTP ${response.status}`, response.status);
  }
  return response;
}

export async function getJson<T = any>(url: string, options: RequestOptions = {}): Promise<T> {
  return (await send(url, options)).json() as Promise<T>;
}

export async function getText(url: string, options: RequestOptions = {}): Promise<string> {
  return (await send(url, options)).text();
}
