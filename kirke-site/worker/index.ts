// The only script on kirkeai.org. Everything else on the site is a static file.
//
// The browser never sees the desk's server. This Worker:
//   - serves the weekly from the R2 bucket                    GET  /weekly/index.json, /weekly/latest,
//                                                                  /weekly/:n[/report.pdf]
//   - serves an unlisted draft or answer from the bucket      GET  /weekly/drafts/:secret[/report.pdf],
//                                                                  /a/:code/:secret[/report.pdf]
//   - serves an old report from the bucket                    GET  /r/:code/:id[/report.pdf | /cN.png]
//   - takes the desk's files into the bucket                  PUT  /api/files/<key>        (desk key)
//     and lets the desk read or remove them                   GET, HEAD /api/files/<key>, DELETE /api/files?prefix=
//   - checks the question form and forwards it to the desk    POST /api/requests
//   - forwards the "stop these mails" button to the desk      POST /api/unsubscribe
//   - asks the desk how full the day is                       GET  /api/capacity
//
// /, /weekly (the list of issues, read from /weekly/index.json) and /unsubscribe are pages of the app.
// Nothing under runs/ is ever served: that is the desk's record of each run.
//
// One shared key (KIRKE_API_KEY, a secret) is used both ways: the Worker sends it to the desk's
// API, and the desk sends it when it stores files here.

interface R2Head {
  size: number;
  httpEtag: string;
  httpMetadata?: { contentType?: string };
}
interface R2Object extends R2Head {
  body: ReadableStream;
  text(): Promise<string>;
}
interface R2Bucket {
  get(key: string): Promise<R2Object | null>;
  head(key: string): Promise<R2Head | null>;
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

// The bucket layout (the desk's app/infra/storage/base.py):
//   weekly/index.json, weekly/{n}/..., weekly/drafts/{secret}/...   the weekly and its drafts
//   answers/{code}/{secret}/...                                      the answer to one question
//   runs/{run_id}/...                                                the desk's record; never served
//   u/{code}/{yymmdd}-{rid}/...                                      the old per-reader reports
// {code} is a reader's eight base32 characters, {secret} 24 (120 bits).
const CODE = '[a-z2-7]{8}';
const SECRET = '[a-z2-7]{24}';
const ISSUE = '[1-9]\\d{0,5}';
const OLD = `${CODE}/\\d{6}-[a-z2-7]{6}`;
const INDEX = 'weekly/index.json';

const ISSUE_PATH = new RegExp(`^/weekly/(${ISSUE})(?:/(report\\.pdf))?/?$`);
const OLD_ISSUE_PATH = new RegExp(`^/weekly/(${ISSUE})\\.html$`);
const DRAFT_PATH = new RegExp(`^/weekly/drafts/(${SECRET})(?:/(report\\.pdf))?/?$`);
const ANSWER_PATH = new RegExp(`^/a/(${CODE})/(${SECRET})(?:/(report\\.pdf))?/?$`);
const REPORT_PATH = new RegExp(`^/r/(${OLD})(?:/(report\\.pdf|c\\d{1,2}\\.png))?/?$`);

// What the desk may write: these four top folders, plain names, nothing that climbs. The old
// per-reader layout keeps its exact shape.
const TOP = new Set(['weekly', 'answers', 'runs', 'u']);
const SEGMENT = /^(?!\.{1,2}$)[A-Za-z0-9._-]{1,128}$/;
const OLD_FILE = new RegExp(`^u/${OLD}/[A-Za-z0-9._-]{1,64}$`);
// What the desk may delete at once: one folder, never a whole top folder.
const PREFIXES = [
  new RegExp(`^u/${OLD}/$`),
  new RegExp(`^weekly/(${ISSUE}|drafts/${SECRET})/$`),
  new RegExp(`^answers/${CODE}/${SECRET}/$`),
  /^runs\/\d{1,12}\/$/,
];

function storable(key: string): boolean {
  if (key.length > 512 || key.includes('..')) return false;
  const parts = key.split('/');
  if (parts.length < 2 || parts.length > 6 || !TOP.has(parts[0]) || !parts.every((part) => SEGMENT.test(part))) return false;
  return parts[0] !== 'u' || OLD_FILE.test(key);
}

function deletable(prefix: string): boolean {
  return !prefix.includes('..') && PREFIXES.some((pattern) => pattern.test(prefix));
}

const json = (body: unknown, status = 200, cache = 'no-store'): Response =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': cache },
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

// ── pages and PDFs, straight from the bucket ────────────────────────────────

// Public: the issues. Unlisted: drafts and answers, which only their link opens; they are never
// indexed, never cached on the way, and send no referrer to the sources they link.
const PUBLIC = { 'cache-control': 'public, max-age=300' };
const UNLISTED = { 'cache-control': 'private, no-store', 'x-robots-tag': 'noindex, nofollow', 'referrer-policy': 'no-referrer' };

function notFound(unlisted: boolean): Response {
  const page = `<!doctype html><html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex"><title>Kirke · Not found</title></head>
<body style="margin:0;background:#f2e9d8;color:#17120e;font:17px/1.55 Inter,system-ui,sans-serif">
<main style="max-width:640px;margin:0 auto;padding:72px 28px">
<p style="font:500 13px ui-monospace,monospace;letter-spacing:.14em;color:#a8441f;margin:0">KIRKE</p>
<h1 style="font:600 34px/1.1 Georgia,serif;margin:16px 0 0">This page is not here.</h1>
<p style="color:#4a4038">The address may be mistyped, or the page was taken down.</p>
<p><a href="/weekly" style="color:#17120e;font-weight:600">Every issue of the weekly</a> · <a href="/" style="color:#17120e">Home</a></p>
</main></body></html>`;
  return new Response(page, {
    status: 404,
    headers: { 'content-type': 'text/html; charset=utf-8', ...(unlisted ? UNLISTED : { 'cache-control': 'public, max-age=60' }) },
  });
}

// A page or its PDF from the bucket, public or unlisted; the PDF opens in the browser under a plain name.
async function serve(request: Request, env: Env, key: string, unlisted: boolean, pdfName: string): Promise<Response> {
  const head = request.method === 'HEAD';
  const object: R2Head | null = head ? await env.REPORTS.head(key) : await env.REPORTS.get(key);
  if (!object) return notFound(unlisted);
  return new Response(head ? null : (object as R2Object).body, {
    headers: {
      'content-type': object.httpMetadata?.contentType ?? 'application/octet-stream',
      'x-content-type-options': 'nosniff',
      etag: object.httpEtag,
      ...(unlisted ? UNLISTED : PUBLIC),
      ...(key.endsWith('.pdf') ? { 'content-disposition': `inline; filename="${pdfName}"` } : {}),
    },
  });
}

async function issues(env: Env): Promise<{ number: number }[]> {
  const object = await env.REPORTS.get(INDEX);
  if (!object) return [];
  try {
    const data = JSON.parse(await object.text()) as { issues?: { number: number }[] };
    return Array.isArray(data.issues) ? data.issues : [];
  } catch {
    return [];
  }
}

// The weekly: the list's data, the newest issue, an issue and its PDF, a draft. Anything else under
// /weekly/ that is not one of these is not found; /weekly itself is the app's list page.
async function weekly(request: Request, url: URL, env: Env): Promise<Response> {
  const { pathname } = url;
  if (pathname === '/weekly' || pathname === '/weekly/') return env.ASSETS.fetch(request);
  if (pathname === '/weekly/index.json') {
    const object = await env.REPORTS.get(INDEX);
    if (!object) return json({ issues: [] }, 200, 'public, max-age=60');
    return new Response(request.method === 'HEAD' ? null : object.body, {
      headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'public, max-age=60', etag: object.httpEtag },
    });
  }
  if (pathname === '/weekly/latest' || pathname === '/weekly/latest/') {
    const newest = (await issues(env))[0];
    return new Response(null, {
      status: 302,
      headers: { location: newest ? `/weekly/${newest.number}` : '/weekly', 'cache-control': 'public, max-age=60' },
    });
  }
  const old = pathname.match(OLD_ISSUE_PATH);
  if (old) return Response.redirect(new URL(`/weekly/${old[1]}`, url).toString(), 301);
  const issue = pathname.match(ISSUE_PATH);
  if (issue) return serve(request, env, `weekly/${issue[1]}/${issue[2] ?? 'index.html'}`, false, `kirke-weekly-${issue[1]}.pdf`);
  const draft = pathname.match(DRAFT_PATH);
  if (draft) return serve(request, env, `weekly/drafts/${draft[1]}/${draft[2] ?? 'index.html'}`, true, 'kirke-weekly-draft.pdf');
  return notFound(pathname.startsWith('/weekly/drafts'));
}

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

// ── the desk's files ────────────────────────────────────────────────────────

async function files(request: Request, url: URL, env: Env): Promise<Response> {
  if (!fromDesk(request, env)) return json({ error: 'unauthorized' }, 401);
  if (request.method === 'DELETE') {
    const prefix = url.searchParams.get('prefix') ?? '';
    if (!deletable(prefix)) return json({ error: 'bad_prefix' }, 400);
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
  let key: string;
  try {
    key = decodeURIComponent(url.pathname.slice('/api/files/'.length));
  } catch {
    return json({ error: 'bad_key' }, 400);
  }
  if (!storable(key)) return json({ error: 'bad_key' }, 400);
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
    const reading = request.method === 'GET' || request.method === 'HEAD';

    if (pathname === '/weekly' || pathname.startsWith('/weekly/')) {
      return reading ? weekly(request, url, env) : json({ error: 'method' }, 405);
    }
    if (pathname.startsWith('/a/')) {
      const answer = pathname.match(ANSWER_PATH);
      if (answer && reading) {
        return serve(request, env, `answers/${answer[1]}/${answer[2]}/${answer[3] ?? 'index.html'}`, true, 'kirke-answer.pdf');
      }
      return notFound(true);
    }

    const shown = pathname.match(REPORT_PATH);
    if (shown && reading) return report(shown[1], shown[2], env);
    if (pathname.startsWith('/r/')) return new Response('Not found', { status: 404 });

    if (pathname === '/api/files' || pathname.startsWith('/api/files/')) return files(request, url, env);
    if (pathname === '/api/requests' && request.method === 'POST') return ask(request, url, env);
    if (pathname === '/api/unsubscribe' && request.method === 'POST') return unsubscribe(request, url, env);
    if (pathname === '/api/capacity' && request.method === 'GET') return desk('/capacity', env);
    if (pathname.startsWith('/api/')) return json({ error: 'not_found' }, 404);
    return env.ASSETS.fetch(request);
  },
};
