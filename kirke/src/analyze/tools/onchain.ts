import { z } from 'zod';
import { getJson } from '../../shared/clients/http';
import { dataTool } from '../../shared/tools/data-tool';

export const getTvl = dataTool({
  id: 'get_tvl',
  description: 'Total value locked for one DeFi protocol, or the top chains by TVL when no protocol is given.',
  source: 'DefiLlama',
  inputSchema: z.object({
    protocol: z.string().optional().describe('DefiLlama protocol slug, for example uniswap or aave'),
    limit: z.number().int().min(1).max(30).default(10),
  }),
  run: async ({ protocol, limit }, signal) => {
    if (protocol) {
      const tvlUsd = await getJson<number>(`https://api.llama.fi/tvl/${encodeURIComponent(protocol)}`, { signal });
      return { protocol, tvlUsd };
    }
    const chains = await getJson<any[]>('https://api.llama.fi/v2/chains', { signal });
    return [...chains]
      .sort((a, b) => (b.tvl ?? 0) - (a.tvl ?? 0))
      .slice(0, limit)
      .map((chain) => ({ chain: chain.name, tokenSymbol: chain.tokenSymbol ?? null, tvlUsd: chain.tvl }));
  },
});

export const getStablecoinFlows = dataTool({
  id: 'get_stablecoin_flows',
  description: 'Total stablecoin supply in USD and how much it changed over 1, 7 and 30 days. Rising supply means capital is entering crypto.',
  source: 'DefiLlama',
  inputSchema: z.object({}),
  run: async (_input, signal) => {
    const rows = await getJson<any[]>('https://stablecoins.llama.fi/stablecoincharts/all', { signal, timeoutMs: 40_000 });
    const supply = (back: number): number | null => rows.at(-1 - back)?.totalCirculatingUSD?.peggedUSD ?? null;
    const current = supply(0);
    if (current === null) throw new Error('DefiLlama returned no stablecoin data');
    const change = (back: number): number | null => {
      const previous = supply(back);
      return previous === null ? null : Math.round(current - previous);
    };
    return {
      date: new Date(Number(rows.at(-1).date) * 1000).toISOString().slice(0, 10),
      totalUsd: Math.round(current),
      change1dUsd: change(1),
      change7dUsd: change(7),
      change30dUsd: change(30),
    };
  },
});

export const getProtocolFees = dataTool({
  id: 'get_protocol_fees',
  description: 'Fees earned by a DeFi protocol over the last 24 hours, 7 days and 30 days.',
  source: 'DefiLlama',
  inputSchema: z.object({ protocol: z.string().min(1).describe('DefiLlama protocol slug, for example uniswap or aave') }),
  run: async ({ protocol }, signal) => {
    const summary = await getJson<any>(`https://api.llama.fi/summary/fees/${encodeURIComponent(protocol)}?dataType=dailyFees&excludeTotalDataChart=true&excludeTotalDataChartBreakdown=true`, {
      signal,
      timeoutMs: 40_000,
    });
    return {
      protocol: summary.name ?? protocol,
      fees24hUsd: summary.total24h ?? null,
      fees7dUsd: summary.total7d ?? null,
      fees30dUsd: summary.total30d ?? null,
      change1dPct: summary.change_1d ?? null,
    };
  },
});
