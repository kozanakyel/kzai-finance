import { ModelRouterEmbeddingModel } from '@mastra/core/llm';
import { Memory } from '@mastra/memory';
import { PgVector, PostgresStore } from '@mastra/pg';
import { z } from 'zod';

const field = <T extends z.ZodType>(value: T) =>
  z
    .object({
      value,
      source: z.enum(['stated', 'inferred']).describe('stated: the user said it. inferred: you concluded it.'),
      confidence: z.number().min(0).max(1),
    })
    .optional();

export const profileCard = z.object({
  risk: field(z.enum(['low', 'medium', 'high'])),
  horizon: field(z.enum(['active trading', 'swing', 'long term'])),
  experience: field(z.enum(['beginner', 'intermediate', 'expert'])),
  focus: field(z.string()).describe('What they follow, for example new Solana tokens'),
  style: field(z.string()).describe('How they like answers, for example short and technical'),
  red_lines: field(z.array(z.string())).describe('Things never to suggest, for example leverage'),
});

const connectionString = process.env.KIRKE_MASTRA_DATABASE_URL;
if (!connectionString) throw new Error('KIRKE_MASTRA_DATABASE_URL is not set');

export const kirkeMemory = new Memory({
  storage: new PostgresStore({ id: 'kirke-memory-storage', connectionString }),
  vector: new PgVector({ id: 'kirke-memory-vector', connectionString }),
  embedder: new ModelRouterEmbeddingModel('openai/text-embedding-3-small'),
  options: {
    lastMessages: 20,
    semanticRecall: { topK: 4, messageRange: 2, scope: 'resource' },
    workingMemory: { enabled: true, scope: 'resource', schema: profileCard },
  },
});
