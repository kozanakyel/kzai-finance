import { z } from 'zod';
import { getJson, requireEnv } from '../../shared/clients/http';
import { dataTool } from '../../shared/tools/data-tool';
import { ema, percentChange, rsi, sma } from './indicators';

const BINANCE_SPOT = 'https://data-api.binance.vision/api/v3';
const BINANCE_FUTURES = 'https://fapi.binance.com/fapi/v1';

const pair = (symbol: string): string => `${symbol.toUpperCase().replace(/USDT$/, '')}USDT`;

const symbolInput = z.string().min(1).describe('Coin ticker, for example BTC or SOL');
const intervalInput = z.enum(['15m', '1h', '4h', '1d', '1w']).default('1d');

type Candle = { time: string; open: number; high: number; low: number; close: number; volume: number };

async function fetchCandles(symbol: string, interval: string, limit: number, signal?: AbortSignal): Promise<Candle[]> {
  const rows = await getJson<unknown[][]>(`${BINANCE_SPOT}/klines?symbol=${pair(symbol)}&interval=${interval}&limit=${limit}`, { signal });
  return rows.map((row) => ({
    time: new Date(Number(row[0])).toISOString(),
    open: Number(row[1]),
    high: Number(row[2]),
    low: Number(row[3]),
    close: Number(row[4]),
    volume: Number(row[5]),
  }));
}

export const getPrice = dataTool({
  id: 'get_price',
  description: 'Current USD price, market cap, rank, 24h volume and 24h change for one coin.',
  source: 'CoinGecko',
  inputSchema: z.object({ symbol: symbolInput }),
  run: async ({ symbol }, signal) => {
    const key = requireEnv('COINGECKO_API_KEY');
    const rows = await getJson<any[]>(
      `https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&symbols=${encodeURIComponent(symbol.toLowerCase())}`,
      { headers: { 'x-cg-demo-api-key': key }, signal },
    );
    const coin = [...rows].sort((a, b) => (b.market_cap ?? 0) - (a.market_cap ?? 0))[0];
    if (!coin) throw new Error(`CoinGecko has no coin with the symbol ${symbol}`);
    return {
      id: coin.id,
      symbol: coin.symbol,
      name: coin.name,
      priceUsd: coin.current_price,
      marketCapUsd: coin.market_cap,
      marketCapRank: coin.market_cap_rank,
      volume24hUsd: coin.total_volume,
      change24hPct: coin.price_change_percentage_24h,
      high24h: coin.high_24h,
      low24h: coin.low_24h,
      lastUpdated: coin.last_updated,
    };
  },
});

export const getKlines = dataTool({
  id: 'get_klines',
  description: 'Recent price candles for a coin listed on Binance.',
  source: 'Binance',
  inputSchema: z.object({
    symbol: symbolInput,
    interval: intervalInput,
    limit: z.number().int().min(1).max(120).default(30),
  }),
  run: ({ symbol, interval, limit }, signal) => fetchCandles(symbol, interval, limit, signal),
});

export const getDerivatives = dataTool({
  id: 'get_derivatives',
  description: 'Perpetual futures funding rate and open interest for a coin on Binance.',
  source: 'Binance Futures',
  inputSchema: z.object({ symbol: symbolInput }),
  run: async ({ symbol }, signal) => {
    const [premium, interest] = await Promise.all([
      getJson<any>(`${BINANCE_FUTURES}/premiumIndex?symbol=${pair(symbol)}`, { signal }),
      getJson<any>(`${BINANCE_FUTURES}/openInterest?symbol=${pair(symbol)}`, { signal }),
    ]);
    const markPrice = Number(premium.markPrice);
    const openInterest = Number(interest.openInterest);
    return {
      markPrice,
      fundingRate: Number(premium.lastFundingRate),
      nextFundingTime: new Date(Number(premium.nextFundingTime)).toISOString(),
      openInterest,
      openInterestUsd: Math.round(openInterest * markPrice),
    };
  },
});

export const calcIndicators = dataTool({
  id: 'calc_indicators',
  description: 'Calculates RSI(14), SMA 20/50/200, EMA 20 and recent percentage changes from Binance candles. Use this for all indicator values.',
  source: 'Binance, calculated by Kirke',
  inputSchema: z.object({ symbol: symbolInput, interval: intervalInput }),
  run: async ({ symbol, interval }, signal) => {
    const candles = await fetchCandles(symbol, interval, 300, signal);
    const closes = candles.map((candle) => candle.close);
    return {
      interval,
      candles: closes.length,
      lastClose: closes.at(-1) ?? null,
      rsi14: rsi(closes, 14),
      sma20: sma(closes, 20),
      sma50: sma(closes, 50),
      sma200: sma(closes, 200),
      ema20: ema(closes, 20),
      change7PeriodsPct: percentChange(closes, 7),
      change30PeriodsPct: percentChange(closes, 30),
    };
  },
});
