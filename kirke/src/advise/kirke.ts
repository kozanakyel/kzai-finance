import { Agent } from '@mastra/core/agent';
import { macroAgent, marketAgent, newcoinAgent, onchainAgent, sentimentAgent } from '../analyze/agents/index';
import { getActivePrompt } from '../shared/prompts/get-active-prompt';
import { kirkeMemory } from './memory';
import { kzai, kzaiSkill } from './kzai';
import { renderChart } from './render-chart';

export const kirke = new Agent({
  id: 'kirke',
  name: 'Kirke',
  description: 'Kirke, a crypto research agent: pins down the coin and the question, gathers evidence from her analysts and KZAI, and answers briefly with sources.',
  instructions: () => getActivePrompt('kirke'),
  model: 'anthropic/claude-sonnet-5-5',
  agents: { marketAgent, newcoinAgent, onchainAgent, sentimentAgent, macroAgent },
  tools: { renderChart, kzai },
  skills: [kzaiSkill],
  memory: kirkeMemory,
  defaultOptions: {
    maxSteps: 12,
    // Analysts see only Kirke's request: it is cheaper and keeps the user's chat and profile out of their runs.
    delegation: { messageFilter: () => [] },
  },
});
