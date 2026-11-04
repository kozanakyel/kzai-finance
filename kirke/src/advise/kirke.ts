import { Agent } from '@mastra/core/agent';
import { macroAgent, marketAgent, newcoinAgent, onchainAgent, sentimentAgent } from '../analyze/agents/index';
import { getActivePrompt } from '../shared/prompts/get-active-prompt';
import { kirkeMemory } from './memory';
import { renderChart } from './render-chart';

export const kirke = new Agent({
  id: 'kirke',
  name: 'Kirke',
  description: 'Kirke, the sorceress of Aiaia: a crypto counsellor who talks with the user and weaves her analysts\' reports into honest counsel.',
  instructions: () => getActivePrompt('kirke'),
  model: 'anthropic/claude-sonnet-5-5',
  agents: { marketAgent, newcoinAgent, onchainAgent, sentimentAgent, macroAgent },
  tools: { renderChart },
  memory: kirkeMemory,
  defaultOptions: {
    maxSteps: 12,
    // Analysts see only Kirke's request: it is cheaper and keeps the user's chat and profile out of their runs.
    delegation: { messageFilter: () => [] },
  },
});
