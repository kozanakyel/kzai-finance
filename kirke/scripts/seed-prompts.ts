import { readdirSync, readFileSync } from 'node:fs';
import { basename, join } from 'node:path';
import { eq } from 'drizzle-orm';
import { closeDb, getDb } from '../src/shared/db/client';
import { prompts } from '../src/shared/db/schema';
import { findSeedPromptsDir } from '../src/shared/prompts/get-active-prompt';

// Loads each seed file once. After that the database is the source of truth,
// so an agent that already has any prompt row is left alone.
const dir = findSeedPromptsDir();
if (!dir) throw new Error('seed/prompts was not found');

const db = getDb();
for (const file of readdirSync(dir).filter((name) => name.endsWith('.md'))) {
  const agent = basename(file, '.md');
  const existing = await db.select({ id: prompts.id }).from(prompts).where(eq(prompts.agent, agent)).limit(1);
  if (existing.length > 0) {
    console.log(`skipped ${agent}: already has a prompt`);
    continue;
  }
  await db.insert(prompts).values({
    agent,
    version: 1,
    body: readFileSync(join(dir, file), 'utf8'),
    status: 'active',
    author: 'seed',
  });
  console.log(`seeded ${agent}`);
}
await closeDb();
