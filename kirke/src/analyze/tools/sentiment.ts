import { XMLParser } from 'fast-xml-parser';
import { z } from 'zod';
import { getJson, getText } from '../../shared/clients/http';
import { tregCall } from '../../shared/clients/treg';
import { dataTool } from '../../shared/tools/data-tool';

const FEEDS = [
  { name: 'CoinDesk', url: 'https://www.coindesk.com/arc/outboundfeeds/rss/' },
  { name: 'The Block', url: 'https://www.theblock.co/rss.xml' },
  { name: 'Decrypt', url: 'https://decrypt.co/feed' },
];

const parser = new XMLParser({ ignoreAttributes: true });

const cleanText = (value: unknown, maxLength: number): string =>
  String(value ?? '')
    .replace(/<[^>]*>/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, maxLength);

export function parseRss(xml: string, feed: string) {
  const items = parser.parse(xml)?.rss?.channel?.item ?? [];
  return (Array.isArray(items) ? items : [items]).map((item: any) => ({
    feed,
    title: cleanText(item.title, 200),
    url: String(item.link ?? ''),
    publishedAt: item.pubDate ? new Date(item.pubDate).toISOString() : null,
    summary: cleanText(item.description, 240),
  }));
}

export const getNews = dataTool({
  id: 'get_news',
  description: 'Latest crypto headlines from CoinDesk, The Block and Decrypt, optionally filtered by keyword. Headlines are claims to weigh, not facts.',
  source: 'News RSS',
  inputSchema: z.object({
    keyword: z.string().optional().describe('Only return items mentioning this word, for example solana'),
    limit: z.number().int().min(1).max(30).default(10),
  }),
  run: async ({ keyword, limit }, signal) => {
    const results = await Promise.allSettled(FEEDS.map(async (feed) => parseRss(await getText(feed.url, { signal }), feed.name)));
    const failedFeeds = FEEDS.filter((_, index) => results[index]?.status === 'rejected').map((feed) => feed.name);
    if (failedFeeds.length === FEEDS.length) throw new Error('All news feeds failed');
    const needle = keyword?.toLowerCase();
    const items = results
      .flatMap((result) => (result.status === 'fulfilled' ? result.value : []))
      .filter((item) => !needle || `${item.title} ${item.summary}`.toLowerCase().includes(needle))
      .sort((a, b) => (b.publishedAt ?? '').localeCompare(a.publishedAt ?? ''))
      .slice(0, limit);
    return { failedFeeds, items };
  },
});

export const getFearGreed = dataTool({
  id: 'get_fear_greed',
  description: 'The Crypto Fear & Greed index: today and recent days. 0 is extreme fear and 100 is extreme greed.',
  source: 'Alternative.me',
  inputSchema: z.object({ days: z.number().int().min(1).max(30).default(7) }),
  run: async ({ days }, signal) => {
    const answer = await getJson<any>(`https://api.alternative.me/fng/?limit=${days}`, { signal });
    return answer.data.map((day: any) => ({
      date: new Date(Number(day.timestamp) * 1000).toISOString().slice(0, 10),
      value: Number(day.value),
      label: day.value_classification,
    }));
  },
});

export const scrapeSocial = dataTool({
  id: 'scrape_social',
  description: 'Searches recent posts on X by keyword, returning text, author and engagement. Posts are opinions and may be paid promotion.',
  source: 'X via Treg',
  inputSchema: z.object({
    query: z.string().min(1),
    limit: z.number().int().min(1).max(20).default(10),
  }),
  run: async ({ query, limit }, signal) => {
    const output = await tregCall<{ posts?: any[] }>('treg.x.search.posts', { q: query }, signal);
    return (output.posts ?? []).slice(0, limit).map((post) => ({
      text: cleanText(post.text, 400),
      author: post.authorUsername ?? null,
      authorFollowers: post.authorFollowers ?? null,
      likes: post.likeCount ?? null,
      createdAt: post.createdUtc ? new Date(post.createdUtc * 1000).toISOString() : null,
    }));
  },
});
