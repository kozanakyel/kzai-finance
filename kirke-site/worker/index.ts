// The only script on kirkeai.org. Everything else on the site is a static file.
//
// The browser never sees the desk's server. This Worker:
//   - serves a finished report from the R2 bucket            GET  /r/:code/:id[/report.pdf | /cN.png]
//   - takes the desk's report files into the bucket           PUT  /api/files/<key>        (desk key)
//     and lets the desk read or remove them                   GET, HEAD /api/files/<key>, DELETE /api/files?prefix=
//   - checks the question form and forwards it to the desk    POST /api/requests
//   - forwards the "stop these mails" button to the desk      POST /api/unsubscribe
//   - asks the desk how full the day is                       GET  /api/capacity
//
// The weekly issues (/haftalik/1, ...) are static files; /haftalik and /unsubscribe are pages of the app.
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
const MAX_BODY = 4096; // a 600-character question as JSON, with room to spare
const UNSUB_TOKEN = /^[A-Za-z0-9_-]{16,128}$/;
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

// The page that posts is the site itself (or this Worker run locally with `wrangler dev`).
function sameSite(origin: string, url: URL): boolean {
  try {
    const { hostname } = new URL(origin);
    return hostname === url.hostname || hostname === 'localhost' || hostname === '127.0.0.1';
  } catch {
    return false;
  }
}

// A post from one of the site's own pages: same origin, JSON, small, and not too many a minute.
// Answers the fields, or the refusal to send back.
async function posted(request: Request, url: URL, env: Env): Promise<{ form: Record<string, unknown>; ip: string } | Response> {
  const origin = request.headers.get('origin');
  if (origin && !sameSite(origin, url)) return json({ error: 'origin' }, 403);
  if (!(request.headers.get('content-type') ?? '').toLowerCase().startsWith('application/json')) return json({ error: 'bad_request' }, 415);
  const ip = request.headers.get('cf-connecting-ip') ?? 'unknown';
  if (env.ASK_LIMITER && !(await env.ASK_LIMITER.limit({ key: ip })).success) return json({ error: 'too_many' }, 429);

  const text = await request.text();
  if (text.length > MAX_BODY) return json({ error: 'too_large' }, 413);
  try {
    const form: unknown = JSON.parse(text);
    if (typeof form !== 'object' || form === null || Array.isArray(form)) throw new Error('not an object');
    return { form: form as Record<string, unknown>, ip };
  } catch {
    return json({ error: 'bad_request' }, 400);
  }
}

async function ask(request: Request, url: URL, env: Env): Promise<Response> {
  const post = await posted(request, url, env);
  if (post instanceof Response) return post;
  const { form, ip } = post;
  const question = typeof form.question === 'string' ? form.question.trim() : '';
  const email = typeof form.email === 'string' ? form.email.trim().toLowerCase() : '';
  const lang = form.lang === 'tr' ? 'tr' : 'en';
  if (question.length < MIN_QUESTION || question.length > MAX_QUESTION) return json({ error: 'question' }, 422);
  if (!EMAIL.test(email) || email.length > 320) return json({ error: 'email' }, 422);
  if (form.consent !== true) return json({ error: 'consent' }, 422);
  if (!(await human(form.turnstile, ip, env))) return json({ error: 'not_human' }, 403);

  return desk('/requests', env, {
    method: 'POST',
    body: JSON.stringify({ question, email, lang, weekly_opt_in: form.weekly_opt_in === true, consent: true }),
  });
}

// The link under every mail opens /unsubscribe?token=...; the button on that page posts the token here.
async function unsubscribe(request: Request, url: URL, env: Env): Promise<Response> {
  const post = await posted(request, url, env);
  if (post instanceof Response) return post;
  const token = typeof post.form.token === 'string' ? post.form.token : '';
  if (!UNSUB_TOKEN.test(token)) return json({ error: 'token' }, 422);
  return desk('/unsubscribe', env, { method: 'POST', body: JSON.stringify({ token }) });
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);
    const { pathname } = url;

    const shown = pathname.match(REPORT_PATH);
    if (shown && (request.method === 'GET' || request.method === 'HEAD')) return report(shown[1], shown[2], env);
    if (pathname.startsWith('/r/')) return new Response('Not found', { status: 404 });

    if (pathname === '/api/files' || pathname.startsWith('/api/files/')) return files(request, url, env);
    if (pathname === '/api/requests' && request.method === 'POST') return ask(request, url, env);
    if (pathname === '/api/unsubscribe' && request.method === 'POST') return unsubscribe(request, url, env);
    if (pathname === '/api/capacity' && request.method === 'GET') return desk('/capacity', env);
    if (pathname.startsWith('/api/')) return json({ error: 'not_found' }, 404);
    return env.ASSETS.fetch(request);
  },
};
