import { createTool } from '@mastra/core/tools';
import type { z } from 'zod';

export type DataToolResult =
  | { ok: true; source: string; asOf: string; data: unknown }
  | { ok: false; source: string; asOf: string; error: string };

type DataToolOptions<TSchema extends z.ZodObject> = {
  id: string;
  description: string;
  source: string;
  inputSchema: TSchema;
  run: (input: z.infer<TSchema>, signal?: AbortSignal) => Promise<unknown>;
};

// Every tool answers with its source and a timestamp. A failure comes back as a readable
// result the agent can explain, so a missing key or a dead API never crashes the app.
export function dataTool<TSchema extends z.ZodObject>({ id, description, source, inputSchema, run }: DataToolOptions<TSchema>) {
  return createTool({
    id,
    description,
    inputSchema,
    execute: async (input: any, context: any): Promise<DataToolResult> => {
      const asOf = new Date().toISOString();
      try {
        return { ok: true, source, asOf, data: await run(input, context?.abortSignal) };
      } catch (error) {
        return { ok: false, source, asOf, error: error instanceof Error ? error.message : String(error) };
      }
    },
  });
}
