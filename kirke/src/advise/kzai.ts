import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { createSkill } from '@mastra/core/skills';
import { z } from 'zod';
import { kzaiGet } from '../shared/clients/kzai';
import { dataTool } from '../shared/tools/data-tool';

// The KZAI read-only API (https://api.kzai.org). Every path names the coin; the API picks
// the live crowd when no population is given.
const PATHS = {
  latest: (s: string) => `/crowd/latest/${s}`,
  record: (s: string) => `/crowd/record/${s}`,
  people: (s: string) => `/crowd/people/${s}`,
  beliefs: (s: string) => `/crowd/beliefs/${s}`,
  day: (s: string, d: string) => `/crowd/days/${s}/${d}`,
  story: (s: string, d: string) => `/crowd/story/${s}/${d}`,
  messages: (s: string, d: string) => `/crowd/messages/${s}/${d}`,
  'tool-calls': (s: string, d: string) => `/crowd/tool-calls/${s}/${d}`,
  newspaper: (s: string, d: string) => `/newspaper/${s}/${d}`,
} as const;
const NEEDS_DAY = new Set(['day', 'story', 'messages', 'tool-calls', 'newspaper']);

export function kzaiPath(endpoint: keyof typeof PATHS, symbol: string, day?: string, population?: string): string {
  if (NEEDS_DAY.has(endpoint) && !day) throw new Error(`The ${endpoint} endpoint needs a day (YYYY-MM-DD)`);
  const path = (PATHS[endpoint] as (s: string, d: string) => string)(symbol.toUpperCase(), day ?? '');
  return population ? `${path}?population=${encodeURIComponent(population)}` : path;
}

export const kzai = dataTool({
  id: 'kzai',
  description:
    "KZAI's simulated crowd of 38 people: the day's verdict and flows, a day in full, the day's story of mistakes, the newspaper they read, their messages, the record. Load the kzai skill first for what each endpoint returns.",
  source: 'KZAI',
  inputSchema: z.object({
    endpoint: z.enum(['latest', 'day', 'story', 'newspaper', 'messages', 'record', 'people', 'beliefs', 'tool-calls']),
    symbol: z.string().default('BTCUSDT').describe('Trading pair, e.g. BTCUSDT. Only BTCUSDT has a crowd today.'),
    day: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional().describe('UTC day, needed by day, story, newspaper, messages, tool-calls'),
    population: z.string().optional().describe('Only for an older crowd: crowd-v2 or crowd-v1'),
  }),
  run: async ({ endpoint, symbol, day, population }, signal) => kzaiGet(kzaiPath(endpoint, symbol, day, population), signal),
});

// The skill file lives in the repo at skills/kzai/SKILL.md; Mastra's dev server runs from
// .mastra/output, so walk up from the working directory to find it.
function readSkillFile(name: string, start: string = process.cwd()): string {
  for (let dir = start; ; dir = dirname(dir)) {
    const file = join(dir, 'skills', name, 'SKILL.md');
    if (existsSync(file)) return readFileSync(file, 'utf8');
    if (dirname(dir) === dir) throw new Error(`skills/${name}/SKILL.md was not found`);
  }
}

export function kzaiSkillBody(): string {
  return readSkillFile('kzai').replace(/^---[\s\S]*?---\s*/, '');
}

export const kzaiSkill = createSkill({
  name: 'kzai',
  description: 'How to read KZAI, the simulated crypto crowd, its daily newspaper and its record through the kzai tool. Load before the first KZAI call in a conversation.',
  instructions: kzaiSkillBody(),
});
