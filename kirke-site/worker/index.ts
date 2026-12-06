// The only script on kirkeai.org. It runs first for every request (wrangler.jsonc, run_worker_first).
//
// The browser never sees the desk's server. This Worker:
//   - sends http:// to https:// and www.kirkeai.org to kirkeai.org (301, path and query kept)
//   - puts the security headers on every page (HSTS, CSP, X-Frame-Options, Referrer-Policy)
//   - serves the app's pages from the build                  GET  /, /weekly, /how-it-works, /privacy,
//                                                                  /unsubscribe
//     (pre-rendered; the home page gets the newest issue's title written in) and its files
//   - answers crawlers and agents                             GET  /robots.txt, /sitemap.xml, /llms.txt,
//                                                                  /llms-full.txt
//   - serves the weekly from the R2 bucket                    GET  /weekly/index.json, /weekly/latest,
//                                                                  /weekly/:n[/report.pdf | /page-{1,2,3}.jpg]
//     (an issue page gets its canonical, Open Graph and Article tags written into its head)
//   - serves an unlisted draft or answer from the bucket      GET  /weekly/drafts/:secret[/report.pdf],
//                                                                  /a/:code/:secret[/report.pdf]
//   - serves an old report from the bucket                    GET  /r/:code/:id[/report.pdf | /cN.png]
//   - takes the desk's files into the bucket                  PUT  /api/files/<key>        (desk key)
//     when R2 cannot take a file, the answer is JSON 503      {"error":"storage_unavailable"}
//     and lets the desk read or remove them                   GET, HEAD /api/files/<key>, DELETE /api/files?prefix=
//   - checks the question form and forwards it to the desk    POST /api/requests
//   - forwards the "stop these mails" button to the desk      POST /api/unsubscribe
//   - asks the desk how full the day is                       GET  /api/capacity
//
// Any other address is a 404 page with status 404. Nothing under runs/ is ever served: that is the
// desk's record of each run.
//
// One shared key (KIRKE_API_KEY, a secret) is used both ways: the Worker sends it to the desk's
// API, and the desk sends it when it stores files here.

import { weekOf } from '../src/week';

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
// The parts of the Workers runtime's HTMLRewriter used here.
interface RewrittenElement {
  getAttribute(name: string): string | null;
  setAttribute(name: string, value: string): void;
  before(content: string, options?: { html: boolean }): void;
  after(content: string, options?: { html: boolean }): void;
  append(content: string, options?: { html: boolean }): void;
  replace(content: string, options?: { html: boolean }): void;
  setInnerContent(content: string, options?: { html: boolean }): void;
  remove(): void;
  removeAndKeepContent(): void;
}
declare class HTMLRewriter {
  on(selector: string, handlers: { element?(element: RewrittenElement): void }): HTMLRewriter;
  transform(response: Response): Response;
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

const ISSUE_PATH = new RegExp(`^/weekly/(${ISSUE})(?:/(report\\.pdf|page-[1-3]\\.jpg))?/?$`);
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

// ── security headers ────────────────────────────────────────────────────────

const SITE = 'https://kirkeai.org';
const HOSTS = new Set(['kirkeai.org', 'www.kirkeai.org']);

// The app: its own scripts, styles and fonts (the fontsource files are bundled), inline style
// attributes (the design is styled inline, and the pre-rendered HTML carries them), the form's
// fetch to /api. Cloudflare Web Analytics is allowed in case it is switched on; it is off today.
const APP_CSP = [
  "default-src 'self'",
  "script-src 'self' https://static.cloudflareinsights.com",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data:",
  "font-src 'self' data:",
  "connect-src 'self' https://cloudflareinsights.com",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join('; ');

// The issues, drafts and answers from the bucket: one self-contained page each, with inline CSS and
// SVG and the Google Fonts stylesheet; no script of their own.
const REPORT_CSP = [
  "default-src 'none'",
  "script-src https://static.cloudflareinsights.com",
  "style-src 'unsafe-inline' https://fonts.googleapis.com",
  "img-src 'self' data:",
  "font-src https://fonts.gstatic.com data:",
  "connect-src https://cloudflareinsights.com",
  "base-uri 'none'",
  "form-action 'none'",
  "frame-ancestors 'none'",
].join('; ');

// Every answer gets HSTS and nosniff; every page also gets a CSP (the app's, unless the page set its
// own), no framing, a referrer policy (unlisted pages keep their no-referrer) and no device access.
function secure(response: Response): Response {
  const out = new Response(response.body, response);
  const headers = out.headers;
  headers.set('strict-transport-security', 'max-age=31536000');
  headers.set('x-content-type-options', 'nosniff');
  if ((headers.get('content-type') ?? '').startsWith('text/html')) {
    if (!headers.has('content-security-policy')) headers.set('content-security-policy', APP_CSP);
    headers.set('x-frame-options', 'DENY');
    if (!headers.has('referrer-policy')) headers.set('referrer-policy', 'strict-origin-when-cross-origin');
    headers.set('permissions-policy', 'camera=(), microphone=(), geolocation=()');
  }
  return out;
}

// ── pages and PDFs, straight from the bucket ────────────────────────────────

// Public: the issues. Unlisted: drafts and answers, which only their link opens; they are never
// indexed, never cached on the way, and send no referrer to the sources they link.
const PUBLIC = { 'cache-control': 'public, max-age=300' };
const UNLISTED = { 'cache-control': 'private, no-store', 'x-robots-tag': 'noindex, nofollow', 'referrer-policy': 'no-referrer' };
// An issue's page images (weekly/{n}/page-1..3.jpg, the home page's fan) change only if re-published.
const IMAGES = { 'cache-control': 'public, max-age=604800' };

// The 404 page, for any address the site does not have.
function notFound(unlisted: boolean): Response {
  const page = `<!doctype html><html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex"><title>Kirke · Not found</title>
<link rel="icon" href="/favicon.ico" sizes="any"><link rel="icon" href="/favicon.svg" type="image/svg+xml"></head>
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

// A page, its PDF or a page image from the bucket, public or unlisted; the PDF opens in the browser
// under a plain name. `rewrite` changes a page on its way out (an issue's head tags).
async function serve(
  request: Request,
  env: Env,
  key: string,
  unlisted: boolean,
  pdfName: string,
  rewrite?: (page: Response) => Promise<Response>,
): Promise<Response> {
  const head = request.method === 'HEAD';
  const object: R2Head | null = head ? await env.REPORTS.head(key) : await env.REPORTS.get(key);
  if (!object) return notFound(unlisted);
  const image = key.endsWith('.jpg');
  const contentType = image ? 'image/jpeg' : (object.httpMetadata?.contentType ?? 'application/octet-stream');
  const html = contentType.startsWith('text/html');
  const page = new Response(head ? null : (object as R2Object).body, {
    headers: {
      'content-type': contentType,
      // A page that is rewritten on the way out depends on more than the stored file: no etag.
      ...(rewrite && html ? {} : { etag: object.httpEtag }),
      ...(unlisted ? UNLISTED : image ? IMAGES : PUBLIC),
      ...(html ? { 'content-security-policy': REPORT_CSP } : {}),
      ...(key.endsWith('.pdf') ? { 'content-disposition': `inline; filename="${pdfName}"` } : {}),
    },
  });
  return rewrite && !head && html ? rewrite(page) : page;
}

// One entry of weekly/index.json, as the desk's publish_issue writes it.
interface Issue {
  number: number;
  title?: string;
  dek?: string;
  window_start?: string;
  window_end?: string;
  published_at?: string;
}

// The published issues, newest first; none if the list is missing or unreadable.
async function issues(env: Env): Promise<Issue[]> {
  const object = await env.REPORTS.get(INDEX);
  if (!object) return [];
  try {
    const data = JSON.parse(await object.text()) as { issues?: Issue[] };
    if (!Array.isArray(data.issues)) return [];
    return data.issues.filter((issue) => issue && Number.isInteger(issue.number) && issue.number > 0);
  } catch {
    return [];
  }
}

const DAY = /^\d{4}-\d{2}-\d{2}$/;
// 'Issue 1 · 8–14 November 2026', as the home page and the list print it.
function issueLine(issue: Issue): string {
  const { window_start: start, window_end: end } = issue;
  return start && end && DAY.test(start) && DAY.test(end) ? `Issue ${issue.number} · ${weekOf({ window_start: start, window_end: end })}` : `Issue ${issue.number}`;
}

const attr = (text: string): string => text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
// JSON inside <script>: nothing in it may close the element.
const scriptJson = (data: unknown): string => JSON.stringify(data).replace(/</g, '\\u003c');

const KIRKE = { '@type': 'Organization', '@id': `${SITE}/#organization`, name: 'Kirke', url: `${SITE}/`, logo: { '@type': 'ImageObject', url: `${SITE}/apple-touch-icon.png`, width: 180, height: 180 } };
const OG_IMAGE = `${SITE}/og/kirke-og.png`;
const ISSUE_DESCRIPTION = "Kirke Weekly, a research letter on Bitcoin: the record of KZAI's simulated crowd beside real market data. Not investment advice.";

// What an issue page is given in its head: canonical, Open Graph, Twitter card and JSON-LD Article.
// The stored page is left as it is; the tags are written in on the way out, so every issue has them.
function issueTags(number: number, issue: Issue | undefined): string {
  const url = `${SITE}/weekly/${number}`;
  const title = issue?.title ? `Kirke Weekly · Issue ${number}: ${issue.title}` : `Kirke Weekly · Issue ${number}`;
  const description = issue?.dek || ISSUE_DESCRIPTION;
  const published = issue?.published_at && !Number.isNaN(Date.parse(issue.published_at)) ? issue.published_at : undefined;
  const article = {
    '@context': 'https://schema.org',
    '@type': 'Article',
    '@id': `${url}#article`,
    headline: (issue?.title ?? `Kirke Weekly, Issue ${number}`).slice(0, 110),
    alternativeHeadline: issue ? issueLine(issue) : undefined,
    description,
    url,
    mainEntityOfPage: url,
    image: OG_IMAGE,
    inLanguage: 'en',
    isAccessibleForFree: true,
    about: 'Bitcoin',
    ...(published ? { datePublished: published, dateModified: published } : {}),
    author: KIRKE,
    publisher: KIRKE,
    isPartOf: { '@type': 'WebSite', '@id': `${SITE}/#website`, name: 'Kirke', url: `${SITE}/` },
  };
  const meta = (key: 'property' | 'name', name: string, value: string) => `<meta ${key}="${name}" content="${attr(value)}">`;
  return [
    `<link rel="canonical" href="${url}">`,
    meta('property', 'og:type', 'article'),
    meta('property', 'og:site_name', 'Kirke'),
    meta('property', 'og:locale', 'en_US'),
    meta('property', 'og:url', url),
    meta('property', 'og:title', title),
    meta('property', 'og:description', description),
    meta('property', 'og:image', OG_IMAGE),
    meta('property', 'og:image:width', '1200'),
    meta('property', 'og:image:height', '630'),
    meta('property', 'og:image:alt', 'Kirke · A weekly research letter on Bitcoin'),
    ...(published ? [meta('property', 'article:published_time', published)] : []),
    meta('name', 'twitter:card', 'summary_large_image'),
    meta('name', 'twitter:title', title),
    meta('name', 'twitter:description', description),
    meta('name', 'twitter:image', OG_IMAGE),
    `<script type="application/ld+json">${scriptJson(article)}</script>`,
  ].join('\n');
}

// Writes an issue's tags into its head, after taking out any such tags the stored page already has.
function withIssueTags(env: Env, number: number) {
  return async (page: Response): Promise<Response> => {
    const issue = (await issues(env)).find((entry) => entry.number === number);
    const remove = { element: (element: RewrittenElement) => element.remove() };
    const out = new HTMLRewriter()
      .on('head link[rel="canonical"]', remove)
      .on('head meta[property^="og:"]', remove)
      .on('head meta[property^="article:"]', remove)
      .on('head meta[name^="twitter:"]', remove)
      .on('head script[type="application/ld+json"]', remove)
      .on('head', { element: (element) => element.append(`\n${issueTags(number, issue)}\n`, { html: true }) })
      .transform(page);
    return out;
  };
}

// The weekly: the list's data, the newest issue, an issue with its PDF and page images, a draft.
// Anything else under /weekly/ that is not one of these is not found; /weekly itself is the app's list page.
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
  if (issue) {
    const number = Number(issue[1]);
    return serve(request, env, `weekly/${number}/${issue[2] ?? 'index.html'}`, false, `kirke-weekly-${number}.pdf`, withIssueTags(env, number));
  }
  const draft = pathname.match(DRAFT_PATH);
  if (draft) return serve(request, env, `weekly/drafts/${draft[1]}/${draft[2] ?? 'index.html'}`, true, 'kirke-weekly-draft.pdf');
  return notFound(pathname.startsWith('/weekly/drafts'));
}

// ── the app's pages ─────────────────────────────────────────────────────────

// The home page is pre-rendered at build time with a generic latest-issue section; the newest issue's
// heading and title are written into it here, so the HTML names the issue before any script runs.
async function home(request: Request, url: URL, env: Env): Promise<Response> {
  // Asked for in full every time: a 304 for the build's file would keep yesterday's issue in a browser.
  const page = await env.ASSETS.fetch(new Request(url.toString(), { method: request.method }));
  if (!page.ok || !(page.headers.get('content-type') ?? '').startsWith('text/html')) return page;
  const out = new Response(page.body, page);
  out.headers.delete('etag');
  out.headers.set('cache-control', 'public, max-age=0, must-revalidate');
  const newest = request.method === 'GET' ? (await issues(env))[0] : undefined;
  if (!newest) return out;
  return new HTMLRewriter()
    .on('[data-latest="heading"]', { element: (element) => element.setInnerContent(issueLine(newest)) })
    .on('[data-latest="title"]', { element: (element) => element.setInnerContent(newest.title ?? '') })
    .transform(out);
}

// ── for crawlers and agents ─────────────────────────────────────────────────

const text = (body: string, contentType: string, request: Request, cache = 'public, max-age=300'): Response =>
  new Response(request.method === 'HEAD' ? null : body, { headers: { 'content-type': contentType, 'cache-control': cache } });

const AGENTS = ['GPTBot', 'ChatGPT-User', 'OAI-SearchBot', 'ClaudeBot', 'Claude-User', 'PerplexityBot', 'Google-Extended', 'Applebot-Extended', 'CCBot'];
const CLOSED = ['/weekly/drafts/', '/a/', '/r/', '/api/'];

function robots(request: Request): Response {
  const rules = ['Allow: /', ...CLOSED.map((path) => `Disallow: ${path}`)].join('\n');
  const body = `# kirkeai.org: Kirke Weekly, a research letter on Bitcoin. People, search engines and AI agents are welcome to read it.
# Drafts, answers to readers and the API are private.

User-agent: *
${rules}

# AI crawlers and assistants, named so that it is plain they are allowed.
${AGENTS.map((agent) => `User-agent: ${agent}`).join('\n')}
${rules}

Sitemap: ${SITE}/sitemap.xml
`;
  return text(body, 'text/plain; charset=utf-8', request, 'public, max-age=3600');
}

const xml = (value: string): string => value.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const lastmod = (issue: Issue | undefined): string | undefined =>
  issue?.published_at && !Number.isNaN(Date.parse(issue.published_at)) ? issue.published_at : undefined;

async function sitemap(request: Request, env: Env): Promise<Response> {
  const list = await issues(env);
  const newest = lastmod(list[0]);
  const entry = (path: string, modified?: string) =>
    `  <url><loc>${xml(SITE + path)}</loc>${modified ? `<lastmod>${xml(modified)}</lastmod>` : ''}</url>`;
  const body = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${[entry('/', newest), entry('/weekly', newest), entry('/how-it-works'), entry('/privacy'), ...list.map((issue) => entry(`/weekly/${issue.number}`, lastmod(issue)))].join('\n')}
</urlset>
`;
  return text(body, 'application/xml; charset=utf-8', request);
}

async function llms(request: Request, env: Env): Promise<Response> {
  const list = await issues(env);
  const lines = list.map((issue) => `- [${issueLine(issue)}${issue.title ? `: ${issue.title}` : ''}](${SITE}/weekly/${issue.number})${issue.dek ? `: ${issue.dek}` : ''}`);
  const body = `# Kirke

> Kirke Weekly is a weekly research letter on Bitcoin. Its own source is the daily record of KZAI's simulated crowd (38 simulated investors, not real people), set beside real on-chain, ETF, derivatives and macro data with the source of every number. It is written by a newsroom of AI agents and a person reads every issue before it goes out. It is research, not investment advice: it never says buy or sell and gives no price forecasts.

Kirke publishes one issue a week, on Sunday, for the week that just ended. Each issue has three parts: what the simulated crowd read and did, what the real market did, and where the two part ways. KZAI's crowd is a simulation: treat what it did as a model's record, never as the behaviour of real investors.

Readers can leave a question at the question desk. A person reads each one and replies by email within two days; some questions are answered in the weekly. Nothing is answered automatically.

## Issues

${lines.length ? lines.join('\n') : '- The first issue is on its way.'}

## The site

- [Every issue of the weekly](${SITE}/weekly): the list, newest first
- [The newest issue](${SITE}/weekly/latest): redirects to it
- [Full text of the newest issue](${SITE}/llms-full.txt): plain text
- [How Kirke works](${SITE}/how-it-works): one editor, seven research desks, writers, a fact-check, and a person who says yes
- [Leave a question](${SITE}/#ask): the question desk

## Optional

- [KZAI](https://kzai.org): where the simulated crowd and its daily record live
`;
  return text(body, 'text/plain; charset=utf-8', request);
}

const ENTITIES: Record<string, string> = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ', mdash: '—', ndash: '–', hellip: '…', rsquo: '’', lsquo: '‘', rdquo: '”', ldquo: '“', middot: '·', times: '×', minus: '−' };
function decode(value: string): string {
  return value.replace(/&(#x[0-9a-f]+|#\d+|[a-z]+);/gi, (whole, name: string) => {
    if (name[0] === '#') {
      const code = name[1].toLowerCase() === 'x' ? parseInt(name.slice(2), 16) : parseInt(name.slice(1), 10);
      return Number.isFinite(code) && code > 0 && code <= 0x10ffff ? String.fromCodePoint(code) : whole;
    }
    return ENTITIES[name.toLowerCase()] ?? whole;
  });
}

// An issue page as plain text: headings marked with #, paragraphs, list items, table rows, and the
// address of every outside link (the sources). The charts (SVG), styles and the site's navigation go.
async function plainText(page: Response): Promise<string> {
  const PARA = '\u0001';
  const LINE = '\u0002';
  const block = { element: (element: RewrittenElement) => { element.before(PARA); element.after(PARA); } };
  const heading = (marks: string) => ({ element: (element: RewrittenElement) => { element.before(`${PARA}${marks} `); element.after(PARA); } });
  const marked = await new HTMLRewriter()
    .on('head', { element: (element) => element.remove() })
    .on('script', { element: (element) => element.remove() })
    .on('style', { element: (element) => element.remove() })
    .on('svg', { element: (element) => element.remove() })
    .on('nav', { element: (element) => element.remove() })
    .on('.brand', { element: (element) => element.remove() })
    .on('h1', heading('#'))
    .on('h2', heading('##'))
    .on('h3', heading('###'))
    .on('h4', heading('####'))
    .on('p', block)
    .on('div', block)
    .on('section', block)
    .on('header', block)
    .on('footer', block)
    .on('figure', block)
    .on('figcaption', block)
    .on('blockquote', block)
    .on('table', block)
    .on('ol', block)
    .on('ul', block)
    .on('dl', block)
    .on('li', { element: (element) => { element.before(`${LINE}- `); element.after(LINE); } })
    .on('dt', { element: (element) => { element.before(LINE); element.after(': '); } })
    .on('dd', { element: (element) => element.after(LINE) })
    .on('tr', { element: (element) => { element.before(LINE); element.after(LINE); } })
    .on('td', { element: (element) => element.after(' | ') })
    .on('th', { element: (element) => element.after(' | ') })
    .on('br', { element: (element) => element.replace(LINE) })
    // The issue template's pieces that sit side by side on the page: footnote marks, the part
    // labels, the figures strip, the sources list, the footer.
    .on('sup', { element: (element) => { element.before('['); element.after(']'); } })
    .on('sup a', { element: (element) => element.after(',') })
    .on('.part > span', { element: (element) => { element.before(`${PARA}Part `); element.after('. '); } })
    .on('.part b', { element: (element) => element.after(': ') })
    .on('.strip > div > span', { element: (element) => element.before(' ') })
    .on('.strip > div > i', { element: (element) => element.before(' · ') })
    .on('li > b', { element: (element) => element.after('. ') })
    .on('li > i', { element: (element) => element.before(' · ') })
    .on('footer > span', block)
    .on('a[href^="http"]', { element: (element) => element.after(` <${element.getAttribute('href') ?? ''}>`) })
    .on('*', { element: (element) => element.removeAndKeepContent() })
    .transform(page)
    .text();
  // What is left of markup is the doctype and comments (text keeps its entities, so has no raw '<').
  return decode(marked.replace(/<!--[\s\S]*?-->/g, '').replace(/<![^>]*>/g, ''))
    .replace(/[\s\u0001\u0002]+/g, (run) => (run.includes(PARA) ? '\n\n' : run.includes(LINE) ? '\n' : ' '))
    .replace(/ *\| *(?=\n|$)/g, '')
    .replace(/,\]/g, ']')
    .trim();
}

// The newest issue in full, as plain text, for language models.
async function llmsFull(request: Request, env: Env): Promise<Response> {
  const newest = (await issues(env))[0];
  const object = newest ? await env.REPORTS.get(`weekly/${newest.number}/index.html`) : null;
  if (!newest || !object) return text('The first issue of Kirke Weekly is on its way.\n', 'text/plain; charset=utf-8', request, 'public, max-age=60');
  const body = await plainText(new Response(object.body, { headers: { 'content-type': 'text/html; charset=utf-8' } }));
  const header = [
    `# Kirke Weekly · ${issueLine(newest)}${newest.title ? `: ${newest.title}` : ''}`,
    '',
    `URL: ${SITE}/weekly/${newest.number}`,
    ...(lastmod(newest) ? [`Published: ${lastmod(newest)}`] : []),
    `Every issue: ${SITE}/weekly · About Kirke: ${SITE}/llms.txt`,
    "Research on Bitcoin, written by Kirke's AI agents and read by a person before publication. KZAI's crowd is simulated, not real investors. Not investment advice.",
    '',
    '---',
    '',
  ].join('\n');
  return text(`${header}${body}\n`, 'text/plain; charset=utf-8', request);
}

async function report(folder: string, file: string | undefined, env: Env): Promise<Response> {
  const object = await env.REPORTS.get(`u/${folder}/${file ?? 'index.html'}`);
  if (!object) return new Response('Not found', { status: 404, headers: { 'x-robots-tag': 'noindex, nofollow' } });
  return new Response(object.body, {
    headers: {
      'content-type': object.httpMetadata?.contentType ?? 'application/octet-stream',
      'cache-control': 'private, max-age=300',
      'x-robots-tag': 'noindex, nofollow',
      'content-security-policy': REPORT_CSP,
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
    const body = await request.arrayBuffer();
    try {
      await env.REPORTS.put(key, body, { httpMetadata: { contentType } });
    } catch (error) {
      // R2 answers a transient outage (code 10043, Service Unavailable) by throwing, and a thrown
      // error becomes Cloudflare's HTML 500. The desk retries a JSON 503; it cannot retry that page.
      const detail = error instanceof Error ? error.message : String(error);
      console.error(JSON.stringify({ event: 'reports_put_failed', key, detail }));
      return json({ error: 'storage_unavailable' }, 503);
    }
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

// The site's own pages, apart from the weekly's: the app (pre-rendered) and the files for crawlers.
async function site(request: Request, url: URL, env: Env): Promise<Response> {
  const { pathname } = url;
  if (pathname === '/') return home(request, url, env);
  if (pathname === '/robots.txt') return robots(request);
  if (pathname === '/sitemap.xml') return sitemap(request, env);
  if (pathname === '/llms.txt') return llms(request, env);
  if (pathname === '/llms-full.txt') return llmsFull(request, env);
  // /how-it-works, /privacy and /unsubscribe are their .html files in the build; everything
  // else that is a file of the build (scripts, styles, fonts, images) is served as it is.
  const asset = await env.ASSETS.fetch(request);
  return asset.status === 404 ? notFound(false) : asset;
}

async function route(request: Request, url: URL, env: Env): Promise<Response> {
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
  if (!reading) return json({ error: 'method' }, 405);
  return site(request, url, env);
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);
    // One address for the site: https://kirkeai.org, the path and query kept.
    if (HOSTS.has(url.hostname) && (url.protocol === 'http:' || url.hostname !== 'kirkeai.org')) {
      const to = new URL(url.toString());
      to.protocol = 'https:';
      to.hostname = 'kirkeai.org';
      to.port = '';
      return new Response(null, { status: 301, headers: { location: to.toString(), 'cache-control': 'public, max-age=86400' } });
    }
    return secure(await route(request, url, env));
  },
};
