import { z } from 'zod';
import { getJson } from '../../shared/clients/http';
import { dataTool } from '../../shared/tools/data-tool';

const EVM_CHAIN_IDS: Record<string, number> = {
  ethereum: 1,
  bsc: 56,
  polygon: 137,
  arbitrum: 42161,
  optimism: 10,
  base: 8453,
  avalanche: 43114,
};

const chainInput = z.enum(['solana', ...(Object.keys(EVM_CHAIN_IDS) as [string, ...string[]])]);
const addressInput = z.string().min(20).describe('Token contract or mint address');

const bool = (value: unknown): boolean | null => (value === '1' ? true : value === '0' ? false : null);
const num = (value: unknown): number | null => (value === undefined || value === null || value === '' ? null : Number(value));

async function goPlusToken(chain: string, address: string, signal?: AbortSignal): Promise<any> {
  const chainId = EVM_CHAIN_IDS[chain];
  const key = address.toLowerCase();
  const answer = await getJson<any>(`https://api.gopluslabs.io/api/v1/token_security/${chainId}?contract_addresses=${key}`, { signal });
  const token = answer.result?.[key];
  if (answer.code !== 1 || !token) throw new Error(`GoPlus has no data for this token on ${chain}`);
  return token;
}

export const getNewListings = dataTool({
  id: 'get_new_listings',
  description: 'Newest DEX pools across networks, or on one network, with liquidity and volume. New pools are high risk by default.',
  source: 'GeckoTerminal',
  inputSchema: z.object({
    network: z.string().optional().describe('GeckoTerminal network id, for example eth, solana, base or bsc'),
    limit: z.number().int().min(1).max(20).default(10),
  }),
  run: async ({ network, limit }, signal) => {
    const path = network ? `networks/${encodeURIComponent(network)}/new_pools` : 'networks/new_pools';
    const answer = await getJson<any>(`https://api.geckoterminal.com/api/v2/${path}?page=1`, { signal });
    return answer.data.slice(0, limit).map((pool: any) => ({
      name: pool.attributes.name,
      network: pool.relationships?.network?.data?.id ?? network ?? null,
      dex: pool.relationships?.dex?.data?.id ?? null,
      poolAddress: pool.attributes.address,
      baseTokenId: pool.relationships?.base_token?.data?.id ?? null,
      createdAt: pool.attributes.pool_created_at,
      priceUsd: num(pool.attributes.base_token_price_usd),
      liquidityUsd: num(pool.attributes.reserve_in_usd),
      volume24hUsd: num(pool.attributes.volume_usd?.h24),
      fdvUsd: num(pool.attributes.fdv_usd),
    }));
  },
});

export const getDexPairs = dataTool({
  id: 'get_dex_pairs',
  description: 'Finds DEX trading pairs by token name, ticker or address, sorted by liquidity.',
  source: 'DexScreener',
  inputSchema: z.object({
    query: z.string().min(1),
    limit: z.number().int().min(1).max(10).default(5),
  }),
  run: async ({ query, limit }, signal) => {
    const answer = await getJson<any>(`https://api.dexscreener.com/latest/dex/search?q=${encodeURIComponent(query)}`, { signal });
    return [...(answer.pairs ?? [])]
      .sort((a: any, b: any) => (b.liquidity?.usd ?? 0) - (a.liquidity?.usd ?? 0))
      .slice(0, limit)
      .map((p: any) => ({
        chain: p.chainId,
        dex: p.dexId,
        pair: `${p.baseToken?.symbol}/${p.quoteToken?.symbol}`,
        tokenName: p.baseToken?.name,
        tokenAddress: p.baseToken?.address,
        url: p.url,
        priceUsd: num(p.priceUsd),
        liquidityUsd: p.liquidity?.usd ?? null,
        volume24hUsd: p.volume?.h24 ?? null,
        change24hPct: p.priceChange?.h24 ?? null,
        fdvUsd: p.fdv ?? null,
        createdAt: p.pairCreatedAt ? new Date(p.pairCreatedAt).toISOString() : null,
      }));
  },
});

export const checkTokenSecurity = dataTool({
  id: 'check_token_security',
  description: 'Checks a token contract for scam signs: honeypot, taxes, mint and owner powers, and risk flags. Uses GoPlus for EVM chains and RugCheck for Solana.',
  source: 'GoPlus (EVM) / RugCheck (Solana)',
  inputSchema: z.object({ chain: chainInput, address: addressInput }),
  run: async ({ chain, address }, signal) => {
    if (chain === 'solana') {
      const report = await getJson<any>(`https://api.rugcheck.xyz/v1/tokens/${encodeURIComponent(address)}/report/summary`, { signal });
      return {
        provider: 'RugCheck',
        riskScoreNormalised: report.score_normalised ?? null,
        lpLockedPct: report.lpLockedPct ?? null,
        risks: (report.risks ?? []).map((risk: any) => ({ name: risk.name, level: risk.level, description: risk.description })),
      };
    }
    const token = await goPlusToken(chain, address, signal);
    return {
      provider: 'GoPlus',
      name: token.token_name ?? null,
      symbol: token.token_symbol ?? null,
      isHoneypot: bool(token.is_honeypot),
      isOpenSource: bool(token.is_open_source),
      isProxy: bool(token.is_proxy),
      isMintable: bool(token.is_mintable),
      hiddenOwner: bool(token.hidden_owner),
      canTakeBackOwnership: bool(token.can_take_back_ownership),
      transferPausable: bool(token.transfer_pausable),
      cannotSellAll: bool(token.cannot_sell_all),
      buyTax: num(token.buy_tax),
      sellTax: num(token.sell_tax),
      holderCount: num(token.holder_count),
    };
  },
});

export const getHolders = dataTool({
  id: 'get_holders',
  description: 'Top holders of a token and the share held by the top 10. Uses GoPlus for EVM chains and RugCheck for Solana.',
  source: 'GoPlus (EVM) / RugCheck (Solana)',
  inputSchema: z.object({ chain: chainInput, address: addressInput }),
  run: async ({ chain, address }, signal) => {
    if (chain === 'solana') {
      const report = await getJson<any>(`https://api.rugcheck.xyz/v1/tokens/${encodeURIComponent(address)}/report`, { signal, timeoutMs: 40_000 });
      const holders = (report.topHolders ?? []).slice(0, 10).map((holder: any) => ({
        address: holder.owner ?? holder.address,
        percent: holder.pct ?? null,
        isInsider: holder.insider ?? null,
      }));
      return {
        provider: 'RugCheck',
        holderCount: report.totalHolders ?? null,
        top10Percent: Number(holders.reduce((sum: number, holder: any) => sum + (holder.percent ?? 0), 0).toFixed(2)),
        holders,
      };
    }
    const token = await goPlusToken(chain, address, signal);
    const holders = (token.holders ?? []).slice(0, 10).map((holder: any) => ({
      address: holder.address,
      percent: Number((Number(holder.percent) * 100).toFixed(2)),
      tag: holder.tag || null,
      isContract: holder.is_contract === 1,
      isLocked: holder.is_locked === 1,
    }));
    return {
      provider: 'GoPlus',
      holderCount: num(token.holder_count),
      top10Percent: Number(holders.reduce((sum: number, holder: any) => sum + holder.percent, 0).toFixed(2)),
      holders,
    };
  },
});
