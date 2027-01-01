// The last build step (npm run build): writes the app's pages as HTML with their content in them, so a
// reader without JavaScript, a crawler or an agent gets the text. The browser hydrates them (src/main.tsx).
//
//   dist/index.html        the home page, pre-rendered (the Worker writes the newest issue's title into it)
//   dist/weekly.html       /weekly, pre-rendered (the list itself comes from /weekly/index.json)
//   dist/how-it-works.html /how-it-works, pre-rendered
//   dist/privacy.html      /privacy, pre-rendered
//   dist/studio.html       /studio, pre-rendered (Kirke Studio and its waitlist)
//   dist/unsubscribe.html  /unsubscribe, empty: it depends on the link's token, so it is drawn in the browser
//
// It needs the server build of the app: `vite build --ssr src/entry-server.tsx --outDir dist-ssr`.
import { readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const DIST = join(ROOT, 'dist');
const SSR = join(ROOT, 'dist-ssr');

const { render } = await import(pathToFileURL(join(SSR, 'entry-server.js')).href);
const template = readFileSync(join(DIST, 'index.html'), 'utf8');
const EMPTY_ROOT = '<div id="root"></div>';

function replaceOnce(html, from, to) {
  if (!html.includes(from)) throw new Error(`prerender: "${from}" is not in dist/index.html`);
  return html.replace(from, () => to);
}

function page(name, body, swaps = []) {
  let html = replaceOnce(template, EMPTY_ROOT, `<div id="root">${body}</div>`);
  for (const [from, to] of swaps) {
    const before = html;
    html = typeof from === 'string' ? html.split(from).join(to) : html.replace(from, () => to);
    if (html === before) throw new Error(`prerender: dist/${name}: ${from} matched nothing`);
  }
  writeFileSync(join(DIST, name), html);
  console.log(`prerender: dist/${name} (${html.length} bytes)`);
}

const home = render('home');
for (const text of ['Behavioural finance.</span></h1>', 'How Kirke works', 'id="ask"', 'data-latest="title"']) {
  if (!home.includes(text)) throw new Error(`prerender: the home page is missing ${text}`);
}
page('index.html', home);

const WEEKLY_DESCRIPTION =
  'A weekly behavioural finance research letter: market events, investor psychology and what KZAI’s simulated investors did, with sources. Every issue, free to read.';
page('weekly.html', render('weekly'), [
  ['<title>Kirke · Real markets. Simulated investors. Behavioural finance.</title>', '<title>Kirke Weekly · A Behavioural Finance Research Letter</title>'],
  ['<link rel="canonical" href="https://kirkeai.org/" />', '<link rel="canonical" href="https://kirkeai.org/weekly" />'],
  ['<meta property="og:url" content="https://kirkeai.org/" />', '<meta property="og:url" content="https://kirkeai.org/weekly" />'],
  ['<meta property="og:title" content="Kirke · Real markets. Simulated investors. Behavioural finance." />', '<meta property="og:title" content="Kirke Weekly · A Behavioural Finance Research Letter" />'],
  ['<meta name="twitter:title" content="Kirke · Real markets. Simulated investors. Behavioural finance." />', '<meta name="twitter:title" content="Kirke Weekly · A Behavioural Finance Research Letter" />'],
  [/<meta name="description" content="[^"]*" \/>/, `<meta name="description" content="${WEEKLY_DESCRIPTION}" />`],
  [/<meta property="og:description" content="[^"]*" \/>/, `<meta property="og:description" content="${WEEKLY_DESCRIPTION}" />`],
  [/<meta name="twitter:description" content="[^"]*" \/>/, `<meta name="twitter:description" content="${WEEKLY_DESCRIPTION}" />`],
]);

const HOW_TITLE = 'Kirke · Method: how a finding is made and tested';
const HOW_DESCRIPTION =
  'How Kirke makes and tests a finding: what is real and what is simulated, how a week is scanned, how a sceptic agent attacks the claim, and what the method cannot show.';
const how = render('how');
if (!how.includes('What the sceptic tries first') || !how.includes('Figure 2.')) throw new Error('prerender: /how-it-works is missing the method');
page('how-it-works.html', how, [
  ['<title>Kirke · Real markets. Simulated investors. Behavioural finance.</title>', `<title>${HOW_TITLE}</title>`],
  ['<link rel="canonical" href="https://kirkeai.org/" />', '<link rel="canonical" href="https://kirkeai.org/how-it-works" />'],
  ['<meta property="og:url" content="https://kirkeai.org/" />', '<meta property="og:url" content="https://kirkeai.org/how-it-works" />'],
  ['<meta property="og:title" content="Kirke · Real markets. Simulated investors. Behavioural finance." />', `<meta property="og:title" content="${HOW_TITLE}" />`],
  ['<meta name="twitter:title" content="Kirke · Real markets. Simulated investors. Behavioural finance." />', `<meta name="twitter:title" content="${HOW_TITLE}" />`],
  [/<meta name="description" content="[^"]*" \/>/, `<meta name="description" content="${HOW_DESCRIPTION}" />`],
  [/<meta property="og:description" content="[^"]*" \/>/, `<meta property="og:description" content="${HOW_DESCRIPTION}" />`],
  [/<meta name="twitter:description" content="[^"]*" \/>/, `<meta name="twitter:description" content="${HOW_DESCRIPTION}" />`],
]);

const PRIVACY_TITLE = 'Kirke · Privacy';
const PRIVACY_DESCRIPTION =
  'Kirke keeps your question and your email address only to reply to you. No cookies. Write to us to have them deleted.';
const privacy = render('privacy');
if (!privacy.includes('Your question and your email') || !privacy.includes('Stopping and deleting')) throw new Error('prerender: /privacy is missing its sections');
page('privacy.html', privacy, [
  ['<title>Kirke · Real markets. Simulated investors. Behavioural finance.</title>', `<title>${PRIVACY_TITLE}</title>`],
  ['<link rel="canonical" href="https://kirkeai.org/" />', '<link rel="canonical" href="https://kirkeai.org/privacy" />'],
  ['<meta property="og:url" content="https://kirkeai.org/" />', '<meta property="og:url" content="https://kirkeai.org/privacy" />'],
  ['<meta property="og:title" content="Kirke · Real markets. Simulated investors. Behavioural finance." />', `<meta property="og:title" content="${PRIVACY_TITLE}" />`],
  ['<meta name="twitter:title" content="Kirke · Real markets. Simulated investors. Behavioural finance." />', `<meta name="twitter:title" content="${PRIVACY_TITLE}" />`],
  [/<meta name="description" content="[^"]*" \/>/, `<meta name="description" content="${PRIVACY_DESCRIPTION}" />`],
  [/<meta property="og:description" content="[^"]*" \/>/, `<meta property="og:description" content="${PRIVACY_DESCRIPTION}" />`],
  [/<meta name="twitter:description" content="[^"]*" \/>/, `<meta name="twitter:description" content="${PRIVACY_DESCRIPTION}" />`],
]);

const STUDIO_TITLE = 'Kirke Studio · Talk to a behavioural finance analyst';
const STUDIO_DESCRIPTION =
  'Kirke Studio is a chat with Kirke: ask why the market moved and it sends its research desks out, reads KZAI’s simulated crowd and answers with sources and charts. Invite only: join the waitlist.';
const studio = render('studio');
if (!studio.includes('Talk to a behavioural finance analyst') || !studio.includes('Join the waitlist')) throw new Error('prerender: /studio is missing its pitch or form');
page('studio.html', studio, [
  ['<title>Kirke · Real markets. Simulated investors. Behavioural finance.</title>', `<title>${STUDIO_TITLE}</title>`],
  ['<link rel="canonical" href="https://kirkeai.org/" />', '<link rel="canonical" href="https://kirkeai.org/studio" />'],
  ['<meta property="og:url" content="https://kirkeai.org/" />', '<meta property="og:url" content="https://kirkeai.org/studio" />'],
  ['<meta property="og:title" content="Kirke · Real markets. Simulated investors. Behavioural finance." />', `<meta property="og:title" content="${STUDIO_TITLE}" />`],
  ['<meta name="twitter:title" content="Kirke · Real markets. Simulated investors. Behavioural finance." />', `<meta name="twitter:title" content="${STUDIO_TITLE}" />`],
  [/<meta name="description" content="[^"]*" \/>/, `<meta name="description" content="${STUDIO_DESCRIPTION}" />`],
  [/<meta property="og:description" content="[^"]*" \/>/, `<meta property="og:description" content="${STUDIO_DESCRIPTION}" />`],
  [/<meta name="twitter:description" content="[^"]*" \/>/, `<meta name="twitter:description" content="${STUDIO_DESCRIPTION}" />`],
]);

page('unsubscribe.html', '', [
  ['<title>Kirke · Real markets. Simulated investors. Behavioural finance.</title>', '<title>Kirke · Stop mails from Kirke</title>'],
  ['<link rel="canonical" href="https://kirkeai.org/" />', '<meta name="robots" content="noindex" />'],
]);

rmSync(SSR, { recursive: true, force: true });
