import { randomUUID } from 'node:crypto';
import { kirke } from '../src/advise/kirke';
import { mastra } from '../src/mastra/index';

// Talks to Kirke from the terminal and shows which analysts and tools she used.
// Usage: npm run chat -- --thread <id> --user <id> "message" ["next message" ...]
const args = process.argv.slice(2);
const take = (flag: string): string | undefined => {
  const index = args.indexOf(flag);
  if (index === -1) return undefined;
  return args.splice(index, 2)[1];
};
const thread = take('--thread') ?? randomUUID();
const resource = take('--user') ?? 'local-user';

void mastra;
for (const message of args) {
  const startedAt = Date.now();
  const result = await kirke.generate(message, { memory: { thread, resource } });
  const used = result.steps.flatMap((step: any) => (step.toolCalls ?? []).map((call: any) => call.payload?.toolName ?? call.toolName));
  console.log(`\nYOU: ${message}`);
  console.log(`KIRKE: ${result.text}`);
  console.log(`[${((Date.now() - startedAt) / 1000).toFixed(1)}s | used: ${used.join(', ') || 'nothing'} | tokens: ${result.usage?.totalTokens ?? '?'}]`);
}
console.log(`\nthread: ${thread}`);
process.exit(0);
