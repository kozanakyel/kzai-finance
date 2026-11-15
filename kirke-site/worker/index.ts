// The only script on kirkeai.org. The browser never sees the desk's server: this Worker
// checks the form, checks the visitor is human (Turnstile), and forwards the request to the
// desk's API with a shared key. Everything else on the site is a static file.
//
//   POST /api/requests        { question, email, lang, weekly, consent, turnstile } -> desk POST /requests
//   GET  /api/requests/:token                                                       -> desk GET  /requests/:token
//   GET  /api/capacity                                                              -> desk GET  /capacity

interface Env {
  ASSETS: { fetch(request: Request): Promise<Response> };
  ASK_LIMITER?: { limit(options: { key: string }): Promise<{ success: boolean }> };
  KIRKE_API_BASE: string;
  KIRKE_API_KEY?: string;
  TURNSTILE_SECRET?: string;
}

const MAX_QUESTION = 600;
const MIN_QUESTION = 10;
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

const json = (body: unknown, status = 200): Response =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' },
  });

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
    const { pathname } = new URL(request.url);
    if (pathname === '/api/requests' && request.method === 'POST') return ask(request, env);
    if (pathname === '/api/capacity' && request.method === 'GET') return desk('/capacity', env);
    const status = pathname.match(/^\/api\/requests\/([A-Za-z0-9_-]{8,128})$/);
    if (status && request.method === 'GET') return desk(`/requests/${status[1]}`, env);
    if (pathname.startsWith('/api/')) return json({ error: 'not_found' }, 404);
    return env.ASSETS.fetch(request);
  },
};
