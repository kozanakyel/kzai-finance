import { mkdirSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { eq } from 'drizzle-orm';
import { closeDb, getDb } from '../src/shared/db/client';
import { prompts } from '../src/shared/db/schema';

// Copies the active prompts from the database to .prompts/ for reading locally.
// Prompts changed in the database are updated, and prompts no longer active are removed.
const dir = '.prompts';
mkdirSync(dir, { recursive: true });

const rows = await getDb().select({ agent: prompts.agent, version: prompts.version, body: prompts.body }).from(prompts).where(eq(prompts.status, 'active'));

const current = new Set(rows.map((row) => `${row.agent}.md`));
for (const file of readdirSync(dir)) {
  if (file.endsWith('.md') && !current.has(file)) {
    rmSync(join(dir, file));
    console.log(`removed ${file}`);
  }
}
for (const row of rows) {
  writeFileSync(join(dir, `${row.agent}.md`), row.body);
  console.log(`${row.agent}.md (v${row.version})`);
}
await closeDb();
