// The desk's PUT. R2 throwing (its 10043 Service Unavailable) must come back as JSON 503,
// not as an exception the edge turns into an HTML 500. Run with: node --test worker/put.test.mjs
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import test from 'node:test';

const require = createRequire(import.meta.url);
const here = new URL('.', import.meta.url);

function esbuild() {
  try {
    return require('esbuild');
  } catch {
    return require('wrangler/node_modules/esbuild');
  }
}

const secret = 'a'.repeat(24);
const key = `weekly/drafts/${secret}/report.pdf`;

async function worker() {
  const built = await esbuild().build({
    entryPoints: [new URL('./index.ts', here).pathname],
    bundle: true,
    format: 'esm',
    platform: 'neutral',
    target: 'es2022',
    write: !1,
    logLevel: 'silent',
  });
  const dir = await mkdtemp(join(tmpdir(), 'kirke-worker-'));
  const file = join(dir, 'worker.mjs');
  await writeFile(file, built.outputFiles[0].text);
  try {
    return await import(pathToFileURL(file).href);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
}

function env(put) {
  return {
    KIRKE_API_KEY: 'desk-key',
    KIRKE_API_BASE: 'http://desk.invalid',
    ASSETS: { fetch: async () => new Response('missing', { status: 404 }) },
    REPORTS: {
      put,
      get: async () => null,
      head: async () => null,
      delete: async () => {},
      list: async () => ({ objects: [], truncated: !1 }),
    },
  };
}

function put(body = '%PDF-1.7') {
  return new Request(`https://kirkeai.org/api/files/${key}`, {
    method: 'PUT',
    headers: { authorization: 'Bearer desk-key', 'content-type': 'application/pdf' },
    body,
  });
}

test('an R2 put that throws is a JSON 503', async () => {
  const calls = [];
  const mod = await worker();
  const response = await mod.default.fetch(put(), env(async (stored, body, options) => {
    calls.push({ stored, type: options?.httpMetadata?.contentType, bytes: body.byteLength });
    const error = new Error('Service Unavailable');
    error.code = 10043;
    throw error;
  }));
  assert.equal(response.status, 503);
  assert.match(response.headers.get('content-type') ?? '', /^application\/json/);
  assert.deepEqual(await response.json(), { error: 'storage_unavailable' });
  assert.equal(calls.length, 1);
  assert.equal(calls[0].stored, key);
  assert.equal(calls[0].type, 'application/pdf');
  assert.ok(calls[0].bytes > 0);
});

test('a put R2 accepts is the stored key', async () => {
  const mod = await worker();
  const response = await mod.default.fetch(put('ok'), env(async () => ({ key })));
  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), { key });
});

test('a key outside the layout never reaches R2', async () => {
  let puts = 0;
  const mod = await worker();
  const response = await mod.default.fetch(new Request('https://kirkeai.org/api/files/nope', {
    method: 'PUT',
    headers: { authorization: 'Bearer desk-key' },
    body: 'x',
  }), env(async () => { puts += 1; }));
  assert.equal(response.status, 400);
  assert.deepEqual(await response.json(), { error: 'bad_key' });
  assert.equal(puts, 0);
});
