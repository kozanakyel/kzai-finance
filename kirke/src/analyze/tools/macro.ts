import YahooFinance from 'yahoo-finance2';
import { z } from 'zod';
import { getJson, requireEnv } from '../../shared/clients/http';
import { dataTool } from '../../shared/tools/data-tool';

const yahoo = new YahooFinance({ suppressNotices: ['yahooSurvey'] });

export const getYahooQuote = dataTool({
  id: 'get_yahoo_quote',
  description: 'Latest quote for market symbols, such as ^GSPC (S&P 500), ^IXIC (Nasdaq), DX-Y.NYB (dollar index), ^TNX (10-year yield) and GC=F (gold).',
  source: 'Yahoo Finance',
  inputSchema: z.object({ symbols: z.array(z.string().min(1)).min(1).max(10) }),
  run: async ({ symbols }) => {
    const quotes = await Promise.all(symbols.map((symbol) => yahoo.quote(symbol)));
    return quotes.map((quote) => ({
      symbol: quote.symbol,
      name: quote.shortName ?? null,
      price: quote.regularMarketPrice ?? null,
      changePct: quote.regularMarketChangePercent ?? null,
      currency: quote.currency ?? null,
      marketTime: quote.regularMarketTime ?? null,
    }));
  },
});

export const getFredSeries = dataTool({
  id: 'get_fred_series',
  description: 'Latest values of a US economic series from FRED, such as DFF (fed funds rate), CPIAUCSL (inflation index), DGS10 (10-year yield), M2SL (money supply) or UNRATE (unemployment).',
  source: 'FRED',
  inputSchema: z.object({
    seriesId: z.string().min(1),
    limit: z.number().int().min(1).max(60).default(12),
  }),
  run: async ({ seriesId, limit }, signal) => {
    const key = requireEnv('FRED_API_KEY');
    const params = new URLSearchParams({ series_id: seriesId, api_key: key, file_type: 'json', sort_order: 'desc', limit: String(limit) });
    const answer = await getJson<any>(`https://api.stlouisfed.org/fred/series/observations?${params}`, { signal });
    return {
      seriesId,
      observations: answer.observations.map((row: any) => ({ date: row.date, value: row.value === '.' ? null : Number(row.value) })),
    };
  },
});
