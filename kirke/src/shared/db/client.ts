import { drizzle } from 'drizzle-orm/node-postgres';
import pg from 'pg';
import * as schema from './schema';

export type KirkeDb = ReturnType<typeof drizzle<typeof schema>>;

let pool: pg.Pool | undefined;
let db: KirkeDb | undefined;

// Connects on first use, so importing this module never needs a database.
export function getDb(): KirkeDb {
  if (db) return db;
  const connectionString = process.env.KIRKE_DATABASE_URL;
  if (!connectionString) throw new Error('KIRKE_DATABASE_URL is not set');
  pool = new pg.Pool({ connectionString });
  db = drizzle(pool, { schema });
  return db;
}

export async function closeDb(): Promise<void> {
  await pool?.end();
  pool = undefined;
  db = undefined;
}
