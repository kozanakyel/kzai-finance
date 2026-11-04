import { sql } from 'drizzle-orm';
import { integer, pgEnum, pgTable, serial, text, timestamp, uniqueIndex } from 'drizzle-orm/pg-core';

export const promptStatus = pgEnum('prompt_status', ['candidate', 'active', 'archived']);

// Agent instructions, versioned. A prompt's body never changes: every edit is a new version.
export const prompts = pgTable(
  'prompts',
  {
    id: serial('id').primaryKey(),
    agent: text('agent').notNull(),
    version: integer('version').notNull(),
    body: text('body').notNull(),
    status: promptStatus('status').notNull().default('candidate'),
    author: text('author').notNull(),
    createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow(),
  },
  (table) => [
    uniqueIndex('prompts_agent_version_unique').on(table.agent, table.version),
    uniqueIndex('prompts_one_active_per_agent').on(table.agent).where(sql`${table.status} = 'active'`),
  ],
);
