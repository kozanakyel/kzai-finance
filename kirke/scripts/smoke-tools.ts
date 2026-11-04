import * as tools from '../src/analyze/tools/index';

// Calls every tool against the real APIs and prints a status and the top-level data shape, never values.
// Some calls spend a little Treg and Bright Data balance.
const PEPE = '0x6982508145454ce325ddbe47a25d4ec3d2311933';
const BONK = 'DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263';

const cases: [string, { execute?: (input: any, context: any) => Promise<any> }, Record<string, unknown>][] = [
  ['get_price', tools.getPrice, { symbol: 'BTC' }],
  ['get_klines', tools.getKlines, { symbol: 'BTC', interval: '1d', limit: 3 }],
  ['get_derivatives', tools.getDerivatives, { symbol: 'BTC' }],
  ['calc_indicators', tools.calcIndicators, { symbol: 'BTC', interval: '1d' }],
  ['get_new_listings', tools.getNewListings, { limit: 3 }],
  ['get_dex_pairs', tools.getDexPairs, { query: 'PEPE', limit: 2 }],
  ['check_token_security evm', tools.checkTokenSecurity, { chain: 'ethereum', address: PEPE }],
  ['check_token_security sol', tools.checkTokenSecurity, { chain: 'solana', address: BONK }],
  ['get_holders evm', tools.getHolders, { chain: 'ethereum', address: PEPE }],
  ['get_holders sol', tools.getHolders, { chain: 'solana', address: BONK }],
  ['get_tvl protocol', tools.getTvl, { protocol: 'uniswap' }],
  ['get_tvl chains', tools.getTvl, { limit: 3 }],
  ['get_stablecoin_flows', tools.getStablecoinFlows, {}],
  ['get_protocol_fees', tools.getProtocolFees, { protocol: 'uniswap' }],
  ['get_news', tools.getNews, { limit: 3 }],
  ['get_fear_greed', tools.getFearGreed, { days: 2 }],
  ['scrape_social', tools.scrapeSocial, { query: 'bitcoin', limit: 2 }],
  ['get_yahoo_quote', tools.getYahooQuote, { symbols: ['^GSPC', 'DX-Y.NYB'] }],
  ['get_fred_series', tools.getFredSeries, { seriesId: 'DFF', limit: 2 }],
  ['web_search', tools.webSearch, { query: 'bitcoin etf flows', limit: 2 }],
  ['web_search news', tools.webSearch, { query: 'bitcoin', news: true, limit: 2 }],
  ['scrape_page', tools.scrapePage, { url: 'https://example.com' }],
  ['get_kzai_crowd', tools.getKzaiCrowd, {}],
];

const describe = (data: unknown): string => {
  const sample = Array.isArray(data) ? data[0] : data;
  const nulls = sample && typeof sample === 'object' ? Object.entries(sample).filter(([, value]) => value === null || value === '').map(([key]) => key) : [];
  const size = Array.isArray(data) ? `array(${data.length})` : typeof data;
  const keys = sample && typeof sample === 'object' ? Object.keys(sample).join(',') : '';
  return `${size} {${keys}}${nulls.length ? ` EMPTY: ${nulls.join(',')}` : ''}`;
};

let failures = 0;
for (const [name, tool, input] of cases) {
  const result = await tool.execute!(input, {});
  if (result?.ok) {
    console.log(`ok    ${name}: ${describe(result.data)}`);
  } else {
    failures++;
    console.log(`FAIL  ${name}: ${result?.error ?? result?.message ?? 'invalid result'}`);
  }
}
console.log(`${cases.length - failures}/${cases.length} passed`);
process.exit(failures ? 1 : 0);
