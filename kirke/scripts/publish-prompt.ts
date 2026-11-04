import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { and, desc, eq } from 'drizzle-orm';
import { closeDb, getDb } from '../src/shared/db/client';
import { prompts } from '../src/shared/db/schema';
import { findSeedPromptsDir } from '../src/shared/prompts/get-active-prompt';

// Publishes seed/prompts/<agent>.md as a new active version and archives the old one.
// Usage: npm run prompt:publish -- kirke
const agent = process.argv[2];
if (!agent) throw new Error('Usage: npm run prompt:publish -- <agent>');
const dir = findSeedPromptsDir();
if (!dir) throw new Error('seed/prompts was not found');
const body = readFileSync(join(dir, `${agent}.md`), 'utf8');

const message = await getDb().transaction(async (tx) => {
  const [latest] = await tx.select().from(prompts).where(eq(prompts.agent, agent)).orderBy(desc(prompts.version)).limit(1);
  if (latest?.body === body && latest.status === 'active') return `${agent}: v${latest.version} is already this text`;
  await tx
    .update(prompts)
    .set({ status: 'archived' })
    .where(and(eq(prompts.agent, agent), eq(prompts.status, 'active')));
  const version = (latest?.version ?? 0) + 1;
  await tx.insert(prompts).values({ agent, version, body, status: 'active', author: 'seed' });
  return `${agent}: published v${version}`;
});
console.log(message);
await closeDb();
