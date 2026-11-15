// The only script on kirkeai.org. Everything else on the site is a static file.
//
// The browser never sees the desk's server. This Worker:
//   - serves a finished report from the R2 bucket            GET  /r/:code/:id[/report.pdf | /cN.png]
//   - takes the desk's report files into the bucket           PUT  /api/files/<key>        (desk key)
//     and lets the desk read or remove them                   GET, HEAD /api/files/<key>, DELETE /api/files?prefix=
//   - checks the form and forwards it to the desk's API       POST /api/requests
//   - asks the desk how full the day is                       GET  /api/capacity, GET /api/requests/:token
//
// One shared key (KIRKE_API_KEY, a secret) is used both ways: the Worker sends it to the desk's
// API, and the desk sends it when it stores report files here.

interface R2Object {
  body: ReadableStream;
  size: number;
  httpEtag: string;
  httpMetadata?: { contentType?: string };
}
interface R2Bucket {
  get(key: string): Promise<R2Object | null>;
  head(key: string): Promise<{ size: number } | null>;
  put(key: string, value: ReadableStream | ArrayBuffer | null, options?: { httpMetadata?: { contentType?: string } }): Promise<unknown>;
  delete(keys: string | string[]): Promise<void>;
  list(options: { prefix: string; cursor?: string }): Promise<{ objects: { key: string }[]; truncated: boolean; cursor?: string }>;
}
interface Env {
  ASSETS: { fetch(request: Request): Promise<Response> };
  REPORTS: R2Bucket;
  ASK_LIMITER?: { limit(options: { key: string }): Promise<{ success: boolean }> };
  KIRKE_API_BASE: string;
  KIRKE_API_KEY?: string;
  TURNSTILE_SECRET?: string;
}

const MAX_QUESTION = 600;
const MIN_QUESTION = 10;
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
// u/{code}/{yymmdd}-{rid}/{file}: the bucket layout. Nothing else is ever read or written.
const FOLDER = '[a-z2-7]{8}/\\d{6}-[a-z2-7]{6}';
const FILE_KEY = new RegExp(`^u/${FOLDER}/[A-Za-z0-9._-]{1,64}$`);
const PREFIX = new RegExp(`^u/${FOLDER}/$`);
const REPORT_PATH = new RegExp(`^/r/(${FOLDER})(?:/(report\\.pdf|c\\d{1,2}\\.png))?/?$`);

const json = (body: unknown, status = 200): Response =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' },
  });

function sameKey(given: string, expected: string): boolean {
  if (given.length !== expected.length) return false;
  let diff = 0;
  for (let i = 0; i < given.length; i++) diff |= given.charCodeAt(i) ^ expected.charCodeAt(i);
  return diff === 0;
}

function fromDesk(request: Request, env: Env): boolean {
  const header = request.headers.get('authorization') ?? '';
  return Boolean(env.KIRKE_API_KEY) && header.startsWith('Bearer ') && sameKey(header.slice(7), env.KIRKE_API_KEY!);
}

// ── finished reports, straight from the bucket ──────────────────────────────

async function report(folder: string, file: string | undefined, env: Env): Promise<Response> {
  const object = await env.REPORTS.get(`u/${folder}/${file ?? 'index.html'}`);
  if (!object) return new Response('Not found', { status: 404, headers: { 'x-robots-tag': 'noindex, nofollow' } });
  return new Response(object.body, {
    headers: {
      'content-type': object.httpMetadata?.contentType ?? 'application/octet-stream',
      'cache-control': 'private, max-age=300',
      'x-robots-tag': 'noindex, nofollow',
      'x-content-type-options': 'nosniff',
      etag: object.httpEtag,
    },
  });
}

// ── the desk's report files ─────────────────────────────────────────────────

async function files(request: Request, url: URL, env: Env): Promise<Response> {
  if (!fromDesk(request, env)) return json({ error: 'unauthorized' }, 401);
  if (request.method === 'DELETE') {
    const prefix = url.searchParams.get('prefix') ?? '';
    if (!PREFIX.test(prefix)) return json({ error: 'bad_prefix' }, 400);
    let deleted = 0;
    let cursor: string | undefined;
    do {
      const page = await env.REPORTS.list({ prefix, cursor });
      if (page.objects.length) await env.REPORTS.delete(page.objects.map((o) => o.key));
      deleted += page.objects.length;
      cursor = page.truncated ? page.cursor : undefined;
    } while (cursor);
    return json({ deleted });
  }
  const key = decodeURIComponent(url.pathname.slice('/api/files/'.length));
  if (!FILE_KEY.test(key)) return json({ error: 'bad_key' }, 400);
  if (request.method === 'PUT') {
    const contentType = request.headers.get('content-type') ?? 'application/octet-stream';
    await env.REPORTS.put(key, await request.arrayBuffer(), { httpMetadata: { contentType } });
    return json({ key });
  }
  if (request.method === 'HEAD') return new Response(null, { status: (await env.REPORTS.head(key)) ? 200 : 404 });
  if (request.method === 'GET') {
    const object = await env.REPORTS.get(key);
    if (!object) return json({ error: 'not_found' }, 404);
    return new Response(object.body, {
      headers: { 'content-type': object.httpMetadata?.contentType ?? 'application/octet-stream', 'cache-control': 'no-store' },
    });
  }
  return json({ error: 'method' }, 405);
}

// ── the form, forwarded to the desk ─────────────────────────────────────────

async function human(token: unknown, ip: string, env: Env): Promise<boolean> {
  if (!env.TURNSTILE_SECRET) return true; // not configured yet: the desk's own rules still apply
  if (typeof token !== 'string' || !token) return false;
  const body = new URLSearchParams({ secret: env.TURNSTILE_SECRET, response: token, remoteip: ip });
  const answer = await fetch('https://challenges.cloudflare.com/turnstile/v0/siteverify', { method: 'POST', body });
  return ((await answer.json()) as { success?: boolean }).success === true;
}

async function desk(path: string, env: Env, init: RequestInit = {}): Promise<Response> {
  if (!env.KIRKE_API_KEY) return json({ error: 'desk_closed' }, 503);
  try {
    const answer = await fetch(`${env.KIRKE_API_BASE}${path}`, {
      ...init,
      headers: { ...init.headers, authorization: `Bearer ${env.KIRKE_API_KEY}`, 'content-type': 'application/json' },
    });
    return new Response(answer.body, {
      status: answer.status,
      headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' },
    });
  } catch {
    return json({ error: 'desk_unreachable' }, 502);
  }
}

async function ask(request: Request, env: Env): Promise<Response> {
  const ip = request.headers.get('cf-connecting-ip') ?? 'unknown';
  if (env.ASK_LIMITER && !(await env.ASK_LIMITER.limit({ key: ip })).success) return json({ error: 'too_many' }, 429);

  let form: Record<string, unknown>;
  try {
    form = (await request.json()) as Record<string, unknown>;
  } catch {
    return json({ error: 'bad_request' }, 400);
  }
  const question = typeof form.question === 'string' ? form.question.trim() : '';
  const email = typeof form.email === 'string' ? form.email.trim().toLowerCase() : '';
  const lang = form.lang === 'tr' ? 'tr' : 'en';
  if (question.length < MIN_QUESTION || question.length > MAX_QUESTION) return json({ error: 'question' }, 422);
  if (!EMAIL.test(email) || email.length > 320) return json({ error: 'email' }, 422);
  if (form.consent !== true) return json({ error: 'consent' }, 422);
  if (!(await human(form.turnstile, ip, env))) return json({ error: 'not_human' }, 403);

  return desk('/requests', env, {
    method: 'POST',
    body: JSON.stringify({ question, email, lang, weekly_opt_in: form.weekly === true, consent: true }),
  });
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);
    const { pathname } = url;

    const shown = pathname.match(REPORT_PATH);
    if (shown && (request.method === 'GET' || request.method === 'HEAD')) return report(shown[1], shown[2], env);
    if (pathname.startsWith('/r/')) return new Response('Not found', { status: 404 });

    if (pathname === '/api/files' || pathname.startsWith('/api/files/')) return files(request, url, env);
    if (pathname === '/api/requests' && request.method === 'POST') return ask(request, env);
    if (pathname === '/api/capacity' && request.method === 'GET') return desk('/capacity', env);
    const status = pathname.match(/^\/api\/requests\/([A-Za-z0-9_-]{8,128})$/);
    if (status && request.method === 'GET') return desk(`/requests/${status[1]}`, env);
    if (pathname.startsWith('/api/')) return json({ error: 'not_found' }, 404);
    return env.ASSETS.fetch(request);
  },
};
