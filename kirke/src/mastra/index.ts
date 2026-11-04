import { Mastra } from '@mastra/core/mastra';
import { PinoLogger } from '@mastra/loggers';
import { PostgresStore } from '@mastra/pg';
import { kirke } from '../advise/kirke';
import { macroAgent, marketAgent, newcoinAgent, onchainAgent, sentimentAgent } from '../analyze/agents/index';

const connectionString = process.env.KIRKE_MASTRA_DATABASE_URL;
if (!connectionString) throw new Error('KIRKE_MASTRA_DATABASE_URL is not set');

export const mastra = new Mastra({
  agents: { kirke, marketAgent, newcoinAgent, onchainAgent, sentimentAgent, macroAgent },
  storage: new PostgresStore({ id: 'kirke-mastra-storage', connectionString }),
  logger: new PinoLogger({ name: 'kirke', level: 'info' }),
  // Another project on this machine uses Mastra's default port, 4111.
  server: { port: 4115 },
});
