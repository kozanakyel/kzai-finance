// Moves issue 1 of the weekly from this repository into the R2 bucket, where the Worker now serves
// every issue: public/weekly/1.html becomes weekly/1/index.html, and issue 1 is put into
// weekly/index.json (any issues already listed there are kept). Nothing else is written.
//
// Run it once, before the Worker that serves the weekly from R2 is deployed:
//
//   node scripts/move-issue-1.mjs --remote    the production bucket kirke-reports (needs `npx wrangler login`)
//   node scripts/move-issue-1.mjs --local     the local bucket of `npm run preview:worker`, to try the site first
//
// Without one of the two flags it does nothing. After the move public/weekly/1.html can be deleted.
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const WRANGLER = join(ROOT, 'node_modules', 'wrangler', 'bin', 'wrangler.js');
const BUCKET = 'kirke-reports';
const PAGE = join(ROOT, 'public', 'weekly', '1.html');

// As the desk's publish_issue writes an entry (app/documents/store.py).
const ISSUE_1 = {
  number: 1,
  title: 'Stop-loss orders did the selling',
  dek:
    "KZAI's simulated crowd sold $746,259 in the week of 8–14 November, and 94.4% of that, $704,311, came from " +
    'stop-loss orders set in advance. In the same week at least 25 people in the crowd read the day bearish every ' +
    'day, but the reading rarely turned into selling.',
  window_start: '2026-11-08',
  window_end: '2026-11-14',
  published_at: '2026-11-15T15:53:40Z',
  url: 'https://kirkeai.org/weekly/1',
  pdf_url: null,
};

const where = process.argv.includes('--remote') ? '--remote' : process.argv.includes('--local') ? '--local' : null;
if (!where) {
  console.error('Say which bucket: --remote (production, kirke-reports) or --local (wrangler dev).');
  process.exit(2);
}

const wrangler = (...args) =>
  execFileSync(process.execPath, [WRANGLER, ...args, where], { cwd: ROOT, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] });

const scratch = mkdtempSync(join(tmpdir(), 'kirke-issue-1-'));
try {
  const page = readFileSync(PAGE);
  if (!page.includes('Stop-loss orders did the selling')) throw new Error(`${PAGE} is not issue 1`);

  // The list as it is now, if there is one.
  let issues = [];
  const current = join(scratch, 'current.json');
  try {
    wrangler('r2', 'object', 'get', `${BUCKET}/weekly/index.json`, '--file', current);
    const data = JSON.parse(readFileSync(current, 'utf8'));
    issues = Array.isArray(data.issues) ? data.issues : [];
  } catch {
    issues = [];
  }
  issues = [...issues.filter((issue) => issue.number !== 1), ISSUE_1].sort((a, b) => b.number - a.number);
  const index = join(scratch, 'index.json');
  writeFileSync(index, JSON.stringify({ issues }, null, 1), 'utf8');

  wrangler('r2', 'object', 'put', `${BUCKET}/weekly/1/index.html`, '--file', PAGE, '--content-type', 'text/html; charset=utf-8');
  wrangler('r2', 'object', 'put', `${BUCKET}/weekly/index.json`, '--file', index, '--content-type', 'application/json; charset=utf-8');

  // Read the page back: the bucket must hold exactly the file.
  const back = join(scratch, 'back.html');
  wrangler('r2', 'object', 'get', `${BUCKET}/weekly/1/index.html`, '--file', back);
  if (!readFileSync(back).equals(page)) throw new Error('weekly/1/index.html in the bucket differs from the file');

  console.log(`Issue 1 is in ${BUCKET} (${where.slice(2)}): weekly/1/index.html (${page.length} bytes), weekly/index.json (${issues.length} issue${issues.length === 1 ? '' : 's'}).`);
} catch (error) {
  console.error(`Issue 1 was not moved: ${error instanceof Error ? error.message : error}`);
  if (error && typeof error === 'object' && 'stderr' in error && error.stderr) console.error(String(error.stderr));
  process.exitCode = 1;
} finally {
  rmSync(scratch, { recursive: true, force: true });
}
