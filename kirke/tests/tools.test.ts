import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { kzai, kzaiPath, kzaiSkill } from '../src/advise/kzai';
import { renderChart } from '../src/advise/render-chart';
import * as tools from '../src/analyze/tools/index';
import { parseRss } from '../src/analyze/tools/sentiment';

vi.mock('yahoo-finance2', () => ({
  default: class {
    quote = async (symbol: string) => ({ symbol, shortName: 'S&P 500', regularMarketPrice: 5000, regularMarketChangePercent: 1.5, currency: 'USD' });
  },
}));

const run = (tool: any, input: unknown) => tool.execute(input, {});

// Answers each request from the first route whose text appears in the URL.
function mockFetch(routes: Record<string, unknown>) {
  const mock = vi.fn(async (url: string | URL) => {
    const match = Object.keys(routes).find((route) => String(url).includes(route));
    if (!match) return new Response('not found', { status: 404 });
    const body = routes[match];
    return new Response(typeof body === 'string' ? body : JSON.stringify(body), { status: 200 });
  });
  vi.stubGlobal('fetch', mock);
  return mock;
}

const candles = Array.from({ length: 300 }, (_, i) => [i * 86_400_000, '1', '2', '0.5', String(100 + i), '10']);
const RSS = `<rss><channel>
  <item><title>Bitcoin rises</title><link>https://a.test/1</link><pubDate>Tue, 03 Nov 2026 10:00:00 GMT</pubDate><description><![CDATA[<p>BTC up</p>]]></description></item>
  <item><title>Solana news</title><link>https://a.test/2</link><pubDate>Wed, 04 Nov 2026 10:00:00 GMT</pubDate><description>SOL</description></item>
</channel></rss>`;

beforeEach(() => {
  vi.stubEnv('COINGECKO_API_KEY', 'test');
  vi.stubEnv('FRED_API_KEY', 'test-fred-secret');
  vi.stubEnv('TREG_API_KEY', 'test');
  vi.stubEnv('KZAI_API_KEY', 'test');
  vi.stubEnv('WEB_UNLOCKER_BRIGHTDATA_API_KEY', 'test');
  vi.stubEnv('BRIGHTDATA_ZONE', 'zone');
});

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe('market tools', () => {
  it('get_price picks the largest coin that shares a symbol', async () => {
    mockFetch({ 'coins/markets': [{ id: 'fake', market_cap: 1 }, { id: 'bitcoin', symbol: 'btc', current_price: 100, market_cap: 9 }] });
    const result = await run(tools.getPrice, { symbol: 'BTC' });
    expect(result).toMatchObject({ ok: true, source: 'CoinGecko', data: { id: 'bitcoin', priceUsd: 100 } });
    expect(result.asOf).toBeTruthy();
  });

  it('get_klines converts candles', async () => {
    mockFetch({ klines: candles.slice(0, 2) });
    const result = await run(tools.getKlines, { symbol: 'btc', interval: '1d', limit: 2 });
    expect(result.data[0]).toMatchObject({ close: 100, volume: 10 });
  });

  it('get_derivatives works out open interest in USD', async () => {
    mockFetch({ premiumIndex: { markPrice: '100', lastFundingRate: '0.0001', nextFundingTime: 0 }, openInterest: { openInterest: '5' } });
    const result = await run(tools.getDerivatives, { symbol: 'BTC' });
    expect(result.data).toMatchObject({ fundingRate: 0.0001, openInterestUsd: 500 });
  });

  it('calc_indicators returns values from code', async () => {
    mockFetch({ klines: candles });
    const result = await run(tools.calcIndicators, { symbol: 'BTC', interval: '1d' });
    expect(result.data).toMatchObject({ candles: 300, lastClose: 399, rsi14: 100, sma20: 389.5 });
  });
});

describe('new coin tools', () => {
  const goplus = {
    code: 1,
    result: {
      '0xabc0000000000000000000000000000000000000': {
        is_honeypot: '1',
        buy_tax: '0.1',
        holder_count: '50',
        holders: [{ address: '0x1', percent: '0.4', is_contract: 0, is_locked: 1 }, { address: '0x2', percent: '0.1', is_contract: 1, is_locked: 0 }],
      },
    },
  };
  const address = '0xABC0000000000000000000000000000000000000';

  it('get_new_listings trims pools', async () => {
    mockFetch({ new_pools: { data: [{ attributes: { name: 'A / B', address: '0x1', reserve_in_usd: '10' }, relationships: { network: { data: { id: 'eth' } } } }] } });
    const result = await run(tools.getNewListings, { limit: 1 });
    expect(result.data[0]).toMatchObject({ name: 'A / B', network: 'eth', liquidityUsd: 10 });
  });

  it('get_dex_pairs sorts by liquidity', async () => {
    mockFetch({ 'dex/search': { pairs: [{ chainId: 'a', liquidity: { usd: 1 } }, { chainId: 'b', liquidity: { usd: 9 } }] } });
    const result = await run(tools.getDexPairs, { query: 'PEPE', limit: 1 });
    expect(result.data).toHaveLength(1);
    expect(result.data[0].chain).toBe('b');
  });

  it('check_token_security reads GoPlus flags on EVM chains', async () => {
    mockFetch({ token_security: goplus });
    const result = await run(tools.checkTokenSecurity, { chain: 'ethereum', address });
    expect(result.data).toMatchObject({ provider: 'GoPlus', isHoneypot: true, buyTax: 0.1 });
  });

  it('check_token_security uses RugCheck on Solana', async () => {
    mockFetch({ rugcheck: { score_normalised: 7, risks: [{ name: 'Low liquidity', level: 'warn' }] } });
    const result = await run(tools.checkTokenSecurity, { chain: 'solana', address: 'DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263' });
    expect(result.data).toMatchObject({ provider: 'RugCheck', riskScoreNormalised: 7 });
  });

  it('get_holders adds up the top 10', async () => {
    mockFetch({ token_security: goplus });
    const result = await run(tools.getHolders, { chain: 'ethereum', address });
    expect(result.data).toMatchObject({ holderCount: 50, top10Percent: 50 });
    expect(result.data.holders[0]).toMatchObject({ percent: 40, isLocked: true });
  });
});

describe('on-chain tools', () => {
  it('get_tvl handles one protocol and the chain list', async () => {
    mockFetch({ 'tvl/uniswap': 123 });
    expect((await run(tools.getTvl, { protocol: 'uniswap', limit: 3 })).data).toEqual({ protocol: 'uniswap', tvlUsd: 123 });
    mockFetch({ 'v2/chains': [{ name: 'A', tvl: 1 }, { name: 'B', tvl: 2 }] });
    expect((await run(tools.getTvl, { limit: 1 })).data).toEqual([{ chain: 'B', tokenSymbol: null, tvlUsd: 2 }]);
  });

  it('get_stablecoin_flows calculates changes', async () => {
    const rows = Array.from({ length: 31 }, (_, i) => ({ date: String(1_700_000_000 + i), totalCirculatingUSD: { peggedUSD: 1000 + i } }));
    mockFetch({ stablecoincharts: rows });
    const result = await run(tools.getStablecoinFlows, {});
    expect(result.data).toMatchObject({ totalUsd: 1030, change1dUsd: 1, change7dUsd: 7, change30dUsd: 30 });
  });

  it('get_protocol_fees reads totals', async () => {
    mockFetch({ 'summary/fees': { name: 'Uniswap', total24h: 1, total7d: 7, total30d: 30 } });
    expect((await run(tools.getProtocolFees, { protocol: 'uniswap' })).data).toMatchObject({ fees7dUsd: 7 });
  });
});

describe('sentiment tools', () => {
  it('parseRss cleans HTML out of summaries', () => {
    expect(parseRss(RSS, 'Test')[0]).toMatchObject({ feed: 'Test', title: 'Bitcoin rises', summary: 'BTC up' });
  });

  it('get_news merges feeds, filters and keeps going when a feed fails', async () => {
    mockFetch({ 'coindesk.com': RSS, 'decrypt.co': RSS });
    const result = await run(tools.getNews, { keyword: 'solana', limit: 5 });
    expect(result.data.failedFeeds).toEqual(['The Block']);
    expect(result.data.items).toHaveLength(2);
    expect(result.data.items[0].title).toBe('Solana news');
  });

  it('get_fear_greed converts days', async () => {
    mockFetch({ 'alternative.me': { data: [{ value: '20', value_classification: 'Extreme Fear', timestamp: '1700000000' }] } });
    expect((await run(tools.getFearGreed, { days: 1 })).data[0]).toMatchObject({ value: 20, label: 'Extreme Fear' });
  });

  it('scrape_social calls Treg with q and trims posts', async () => {
    const fetchMock = mockFetch({ 'treg.x.search.posts': { output: { posts: [{ text: 'gm', authorUsername: 'a', likeCount: 2 }] } } });
    const result = await run(tools.scrapeSocial, { query: 'btc', limit: 1 });
    expect(result.data[0]).toMatchObject({ text: 'gm', author: 'a', likes: 2 });
    expect(JSON.parse((fetchMock.mock.calls[0] as any)[1].body)).toEqual({ q: 'btc' });
  });
});

describe('macro tools', () => {
  it('get_yahoo_quote trims quotes', async () => {
    const result = await run(tools.getYahooQuote, { symbols: ['^GSPC'] });
    expect(result.data[0]).toMatchObject({ symbol: '^GSPC', price: 5000 });
  });

  it('get_fred_series turns FRED missing values into null', async () => {
    mockFetch({ stlouisfed: { observations: [{ date: '2026-01-01', value: '.' }, { date: '2025-12-01', value: '4.5' }] } });
    const result = await run(tools.getFredSeries, { seriesId: 'DFF', limit: 2 });
    expect(result.data.observations.map((row: any) => row.value)).toEqual([null, 4.5]);
  });
});

describe('common tools', () => {
  it('web_search handles an empty result', async () => {
    mockFetch({ 'treg.web.search.news': { output: { results: null } } });
    expect((await run(tools.webSearch, { query: 'x', news: true, limit: 2 })).data).toEqual([]);
  });

  it('scrape_page truncates long pages', async () => {
    mockFetch({ brightdata: 'x'.repeat(20_000) });
    const result = await run(tools.scrapePage, { url: 'https://example.com' });
    expect(result.data).toMatchObject({ provider: 'Bright Data', truncated: true });
    expect(result.data.text).toHaveLength(12_000);
  });

  it('scrape_page falls back to Treg', async () => {
    mockFetch({ 'treg.web.extract': { output: { pages: [{ text: 'hello' }] } } });
    expect((await run(tools.scrapePage, { url: 'https://example.com' })).data).toMatchObject({ provider: 'Treg', text: 'hello' });
  });

  it('render_chart returns the spec it was given', async () => {
    const spec = { type: 'line', title: 'BTC', series: [{ name: 'price', points: [{ x: 'a', y: 1 }] }], dataSource: 'Binance' };
    expect(await run(renderChart, spec)).toMatchObject({ ok: true, data: spec });
  });
});

describe('failures', () => {
  it('a missing key gives a clear result and no crash', async () => {
    vi.stubEnv('COINGECKO_API_KEY', '');
    expect(await run(tools.getPrice, { symbol: 'BTC' })).toMatchObject({ ok: false, error: 'COINGECKO_API_KEY is not set, so this tool is unavailable' });
  });

  it('an HTTP error never exposes a key from the URL', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('nope', { status: 500 })));
    const result = await run(tools.getFredSeries, { seriesId: 'DFF', limit: 1 });
    expect(result.ok).toBe(false);
    expect(result.error).toContain('HTTP 500');
    expect(result.error).not.toContain('test-fred-secret');
  });

  it('a network failure gives a readable result', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new Error('connection refused'); }));
    expect(await run(tools.getDexPairs, { query: 'x', limit: 1 })).toMatchObject({ ok: false, error: 'connection refused' });
  });
});

describe('kzai', () => {
  it('builds every endpoint path, with the coin and an older crowd when asked', () => {
    expect(kzaiPath('latest', 'btcusdt')).toBe('/crowd/latest/BTCUSDT');
    expect(kzaiPath('story', 'BTCUSDT', '2026-11-08')).toBe('/crowd/story/BTCUSDT/2026-11-08');
    expect(kzaiPath('newspaper', 'BTCUSDT', '2026-11-08')).toBe('/newspaper/BTCUSDT/2026-11-08');
    expect(kzaiPath('record', 'BTCUSDT', undefined, 'crowd-v2')).toBe('/crowd/record/BTCUSDT?population=crowd-v2');
    expect(() => kzaiPath('day', 'BTCUSDT')).toThrow('needs a day');
  });

  it('returns the API answer as it is, and a 404 as a readable failure', async () => {
    mockFetch({ 'crowd/story/BTCUSDT/2026-11-08': { story: { move_pct: -0.1 } } });
    expect(await run(kzai, { endpoint: 'story', symbol: 'BTCUSDT', day: '2026-11-08' })).toMatchObject({ ok: true, source: 'KZAI', data: { story: { move_pct: -0.1 } } });
    const missing = await run(kzai, { endpoint: 'latest', symbol: 'ETHUSDT' });
    expect(missing.ok).toBe(false);
  });

  it('the skill is the repo file without its front matter', () => {
    expect(kzaiSkill.name).toBe('kzai');
    expect(String((kzaiSkill as any).instructions ?? '')).toContain('BTCUSDT only');
  });
});
