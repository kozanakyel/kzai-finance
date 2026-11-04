import { existsSync } from 'node:fs';
import { defineConfig } from 'drizzle-kit';

if (existsSync('.env')) process.loadEnvFile('.env');

const url = process.env.KIRKE_DATABASE_URL;
if (!url) throw new Error('KIRKE_DATABASE_URL is not set');

// Manages kirke-pg only. Mastra creates and owns its own tables in kirke-mastra-pg.
export default defineConfig({
  dialect: 'postgresql',
  schema: './src/shared/db/schema.ts',
  out: './migrations',
  dbCredentials: { url },
});
