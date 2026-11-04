import { Agent } from '@mastra/core/agent';
import { Memory } from '@mastra/memory';
import { getActivePrompt } from '../../shared/prompts/get-active-prompt';
import {
  calcIndicators,
  checkTokenSecurity,
  getDerivatives,
  getDexPairs,
  getFearGreed,
  getFredSeries,
  getHolders,
  getKlines,
  getKzaiCrowd,
  getNewListings,
  getNews,
  getPrice,
  getProtocolFees,
  getStablecoinFlows,
  getTvl,
  getYahooQuote,
  scrapePage,
  scrapeSocial,
  webSearch,
} from '../tools/index';

const HAIKU = 'anthropic/claude-haiku-5-5';
const SONNET = 'anthropic/claude-sonnet-5-5';
const MAX_STEPS = 8;

const shared = { webSearch, scrapePage, getKzaiCrowd };

// Without their own memory, sub-agents inherit Kirke's, including the tool that writes the
// profile card. Each delegation is a one-off report, so analysts remember nothing.
const analystMemory = () =>
  new Memory({
    options: { lastMessages: false, semanticRecall: false, workingMemory: { enabled: false } },
  });

export const marketAgent = new Agent({
  id: 'market-agent',
  name: 'market-agent',
  description: 'Current price and market cap, candles, RSI and moving averages, funding rate and open interest for listed coins.',
  instructions: () => getActivePrompt('market-agent'),
  model: HAIKU,
  tools: { getPrice, getKlines, calcIndicators, getDerivatives, ...shared },
  memory: analystMemory(),
  defaultOptions: { maxSteps: MAX_STEPS },
});

export const newcoinAgent = new Agent({
  id: 'newcoin-agent',
  name: 'newcoin-agent',
  description: 'New token listings and DEX pairs, contract security checks, holder concentration and token risk.',
  instructions: () => getActivePrompt('newcoin-agent'),
  model: SONNET,
  tools: { getNewListings, getDexPairs, checkTokenSecurity, getHolders, ...shared },
  memory: analystMemory(),
  defaultOptions: { maxSteps: MAX_STEPS },
});

export const onchainAgent = new Agent({
  id: 'onchain-agent',
  name: 'onchain-agent',
  description: 'DeFi total value locked by protocol and chain, stablecoin supply flows and protocol fees.',
  instructions: () => getActivePrompt('onchain-agent'),
  model: HAIKU,
  tools: { getTvl, getStablecoinFlows, getProtocolFees, ...shared },
  memory: analystMemory(),
  defaultOptions: { maxSteps: MAX_STEPS },
});

export const sentimentAgent = new Agent({
  id: 'sentiment-agent',
  name: 'sentiment-agent',
  description: 'Crypto news, posts on X, the Fear & Greed index and overall crowd mood.',
  instructions: () => getActivePrompt('sentiment-agent'),
  model: HAIKU,
  tools: { getNews, getFearGreed, scrapeSocial, ...shared },
  memory: analystMemory(),
  defaultOptions: { maxSteps: MAX_STEPS },
});

export const macroAgent = new Agent({
  id: 'macro-agent',
  name: 'macro-agent',
  description: 'US stock indices, interest rates, the dollar index, inflation and other economic data.',
  instructions: () => getActivePrompt('macro-agent'),
  model: HAIKU,
  tools: { getYahooQuote, getFredSeries, ...shared },
  memory: analystMemory(),
  defaultOptions: { maxSteps: MAX_STEPS },
});
