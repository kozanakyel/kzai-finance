import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { and, eq } from 'drizzle-orm';
import { getDb } from '../db/client';
import { prompts } from '../db/schema';

const CACHE_TTL_MS = 5 * 60 * 1000;

const cache = new Map<string, { body: string; expiresAt: number }>();

// Mastra's dev server runs from .mastra/output, so walk up from the working directory.
export function findSeedPromptsDir(start: string = process.cwd()): string | undefined {
  let dir = start;
  for (;;) {
    const candidate = join(dir, 'seed', 'prompts');
    if (existsSync(candidate)) return candidate;
    const parent = dirname(dir);
    if (parent === dir) return undefined;
    dir = parent;
  }
}

function readSeedPrompt(agent: string): string | undefined {
  const dir = findSeedPromptsDir();
  if (!dir) return undefined;
  const file = join(dir, `${agent}.md`);
  return existsSync(file) ? readFileSync(file, 'utf8') : undefined;
}

// Order: fresh cache, active database row, last cached value, seed file.
// An agent is never left without instructions when the table is empty or the database is down.
export async function getActivePrompt(agent: string): Promise<string> {
  const cached = cache.get(agent);
  if (cached && cached.expiresAt > Date.now()) return cached.body;

  try {
    const [row] = await getDb()
      .select({ body: prompts.body })
      .from(prompts)
      .where(and(eq(prompts.agent, agent), eq(prompts.status, 'active')))
      .limit(1);
    if (row) {
      cache.set(agent, { body: row.body, expiresAt: Date.now() + CACHE_TTL_MS });
      return row.body;
    }
  } catch (error) {
    if (cached) return cached.body;
    const seed = readSeedPrompt(agent);
    if (seed) return seed;
    throw new Error(`Could not load a prompt for "${agent}"`, { cause: error });
  }

  const seed = readSeedPrompt(agent);
  if (seed) return seed;
  throw new Error(`No active prompt or seed file for "${agent}"`);
}

export function clearPromptCache(): void {
  cache.clear();
}
