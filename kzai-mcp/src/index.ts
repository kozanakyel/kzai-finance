/**
 * KZAI's MCP server (mcp.kzai.org/mcp): the public record of KZAI's simulated
 * crowds (Bitcoin, Ethereum, Starknet) as tools any agent can call. Open (no user key), read-only,
 * stateless Streamable HTTP, rate-limited per IP.
 *
 * It reads KZAI's API with the Worker's own key (secret KZAI_API_KEY) and
 * returns only what kzai.org already shows, by temperament: never a persona
 * code, a journal, a belief note, a life story or one person's wallet.
 */
import { McpServer } from '@modelcontextprotocol/server'
import { createMcpHandler } from 'agents/mcp/server'
import { z } from 'zod'
import GUIDE from '../../kzai-site/public/skills/kzai/SKILL.md'   // the guide the site also serves at /skills/kzai/SKILL.md
import { COINS, COIN_IDS, CROWDS, KzaiError, coinOf, getView, paths, possibleDay, type Coin, type Env } from './kzai'
import { guard } from './scrub'
import {
  MODE_MEANING,
  VERDICT_RULE,
  crowdScore,
  dayView,
  latestView,
  newspaperView,
  peopleView,
  recordView,
  scorecardFor,
  scorecardView,
} from './views'

type Ctx = ExecutionContext

const VERSION = '1.1.0'
const LIMIT_PER_MINUTE = 60
const GUIDE_URI = 'kzai://guide/reading-the-record'

const ABOUT =
  "KZAI's crowd is a simulation: simulated people, not real investors, trading a coin (Bitcoin, Ethereum or Starknet, each from a separate simulated wallet) at the real close. " +
  "Each day is marked live (simulated on the day) or replay (written afterwards from the same inputs). Research only: not investment advice and not a trading signal."

const INSTRUCTIONS =
  "KZAI's public record of simulated crowds, by temperament: the same people trade Bitcoin (default), Ethereum and Starknet, " +
  "each from a separate wallet, and each coin is its own record. Pass `coin` to pick one; leave it out for Bitcoin. " +
  `Read the resource ${GUIDE_URI} before writing about it. Start with crowd_coins, crowd_today or crowd_calendar. ` +
  "Every figure is about simulated people and simulated money; never present a verdict as a forecast or as investment advice."

const PAGE = `KZAI MCP server

The public record of KZAI's simulated crowds (kzai.org) as tools any agent can call.
Three arenas: bitcoin (default), ethereum, starknet. Pass coin to pick one.
Open, read-only, no key. Rate-limited to ${LIMIT_PER_MINUTE} requests a minute per IP.

Address (Streamable HTTP):  https://mcp.kzai.org/mcp

Claude Code:
  claude mcp add --transport http kzai https://mcp.kzai.org/mcp

JSON config (Cursor, .mcp.json and others):
  { "mcpServers": { "kzai": { "type": "http", "url": "https://mcp.kzai.org/mcp" } } }

Tools: crowd_coins, crowd_today, crowd_day, crowd_calendar, crowd_record, crowd_newspaper, crowd_population.
crowd_calendar and crowd_record return the last 90 days unless you pass from and to.
How to read the record: https://kzai.org/skills/kzai/SKILL.md (also the MCP resource ${GUIDE_URI}).

The crowd is a simulation: simulated people, not real investors. Research only, not investment advice.
`

const CORS = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Methods': 'GET, POST, DELETE, OPTIONS',
  'Access-Control-Allow-Headers': 'Content-Type, Accept, Authorization, Mcp-Session-Id, Mcp-Protocol-Version, Last-Event-ID',
  'Access-Control-Expose-Headers': 'Mcp-Session-Id, Mcp-Protocol-Version, Retry-After',
  'Access-Control-Max-Age': '86400',
}

// ── tool plumbing ────────────────────────────────────────────────────────────

type ToolResult = { content: { type: 'text'; text: string }[]; isError?: boolean }

/** Every answer: the notice first, then the data as JSON, with a last guard against persona codes. */
function answer(data: Record<string, unknown>): ToolResult {
  return { content: [{ type: 'text', text: guard(JSON.stringify({ about: ABOUT, ...data })) }] }
}

function failure(message: string): ToolResult {
  return { content: [{ type: 'text', text: guard(message) }], isError: true }
}

async function run(fn: () => Promise<ToolResult>): Promise<ToolResult> {
  try {
    return await fn()
  } catch (err) {
    if (err instanceof KzaiError) return failure(err.message)
    console.error('tool failed', err instanceof Error ? err.message : err)
    return failure('The tool failed on the server. Try again in a minute.')
  }
}

const Date_ = z
  .string()
  .regex(/^\d{4}-\d{2}-\d{2}$/)
  .describe('A stored day, YYYY-MM-DD (UTC). crowd_calendar lists every stored day.')
const Crowd_ = z
  .enum(CROWDS)
  .optional()
  .describe('Which crowd version to read: crowd-v1, crowd-v2 or crowd-v3. Leave it out for the live crowd.')

const Coin_ = z
  .enum(COIN_IDS)
  .optional()
  .describe('Which arena: bitcoin, ethereum or starknet. Leave it out for bitcoin. Each coin is a separate record with separate wallets.')
const From_ = z
  .string()
  .regex(/^\d{4}-\d{2}-\d{2}$/)
  .optional()
  .describe('First day of the window, YYYY-MM-DD. Leave from and to out for the last 90 stored days.')
const To_ = z
  .string()
  .regex(/^\d{4}-\d{2}-\d{2}$/)
  .optional()
  .describe('Last day of the window, YYYY-MM-DD. Leave it out for the newest stored day.')

const WINDOW_DAYS = 90

/** The asked window, or the last 90 days up to the newest stored day. */
function windowOf(dates: string[], from?: string, to?: string) {
  const last = to ?? dates[dates.length - 1] ?? new Date().toISOString().slice(0, 10)
  const first = from ?? new Date(Date.parse(`${last}T00:00:00Z`) - (WINDOW_DAYS - 1) * 86_400_000).toISOString().slice(0, 10)
  return { from: first, to: last, has: (d: string) => d >= first && d <= last, defaulted: !from && !to }
}

const READ_ONLY = { readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false } as const

function modeOf(mode: unknown) {
  return mode === 'live' || mode === 'replay' ? { mode, mode_meaning: MODE_MEANING[mode] } : { mode: mode ?? null }
}

/** One stored day and how its call turned out. */
async function fullDay(env: Env, ctx: Ctx, coin: Coin, date: string, crowd?: (typeof CROWDS)[number]) {
  const [day, score] = await Promise.all([
    getView(env, ctx, paths.day(coin, date), { crowd, day: date, viewName: 'day' }, dayView),
    getView(env, ctx, paths.scorecard(coin), { viewName: 'scorecard' }, scorecardView).catch(() => null),
  ])
  const scored = score ? crowdScore(score, crowd ?? day.crowd ?? undefined)?.days.find((d) => d.date === date) : undefined
  const isCall = day.verdict === 'bullish' || day.verdict === 'bearish'
  const outcome = scored
    ? {
        is_call: isCall,
        next_move_pct: scored.next_move_pct,
        result: !isCall
          ? typeof scored.next_move_pct === 'number' && Math.abs(scored.next_move_pct) <= 1
            ? 'neutral, not a call; the next close stayed inside the ±1% band'
            : 'neutral, not a call; the next close moved more than 1%'
          : scored.hit === true
            ? 'right: the next close moved the way the money leaned'
            : scored.hit === false
              ? 'wrong: the next close moved against the way the money leaned'
              : 'not scored',
      }
    : { is_call: isCall, result: 'not scored yet: the next close is not in the record' }
  return {
    coin: coin.name,
    symbol: coin.symbol,
    ...day,
    ...modeOf(day.mode),
    verdict_rule: VERDICT_RULE,
    how_it_turned_out: outcome,
  }
}

function notFoundDay(coin: Coin, date: string, crowd?: string) {
  return failure(
    `No stored ${coin.name} day for ${date}${crowd ? ` in ${crowd}` : ''}. Each coin's record holds one run a day from its own first day to the newest close (Ethereum and Starknet start on 2026-12-19); call crowd_calendar or crowd_coins for the stored dates.`,
  )
}

function noCoinYet(coin: Coin) {
  return failure(`The ${coin.name} crowd has no stored day yet. Call crowd_coins to see which arenas have run.`)
}

// ── the server ───────────────────────────────────────────────────────────────

function createServer(env: Env, ctx: Ctx) {
  const server = new McpServer({ name: 'kzai', title: 'KZAI simulated crowd', version: VERSION }, { instructions: INSTRUCTIONS })

  server.registerTool(
    'crowd_coins',
    {
      title: 'The arenas',
      description:
        "The coins KZAI's simulated crowd trades, one line each: bitcoin (the default), ethereum and starknet. The same people trade each coin from a separate simulated wallet, and each coin has its own record. Gives each arena's newest stored day, its verdict and how many days are stored. Call it first to see which arenas have run.",
      annotations: { ...READ_ONLY, title: 'The arenas' },
    },
    () =>
      run(async () => {
        const rows = await Promise.all(
          COIN_IDS.map(async (id) => {
            const c = COINS[id]
            try {
              const l = await getView(env, ctx, paths.latest(c), { viewName: 'latest' }, latestView)
              return { coin: id, name: c.name, symbol: c.symbol, is_default: id === 'bitcoin', newest_day: l.date, verdict: l.verdict, mode: l.mode, n_days_stored: l.n_days_stored }
            } catch (err) {
              if (err instanceof KzaiError && err.status === 404)
                return { coin: id, name: c.name, symbol: c.symbol, is_default: id === 'bitcoin', newest_day: null, verdict: null, mode: null, n_days_stored: 0 }
              throw err
            }
          }),
        )
        return answer({
          note: 'Pass coin (bitcoin, ethereum or starknet) to any other tool; leave it out for bitcoin. Ethereum and Starknet are altcoin arenas that started on 2026-12-19.',
          arenas: rows,
        })
      }),
  )

  server.registerTool(
    'crowd_today',
    {
      title: 'The newest day',
      description:
        "The newest stored day of one of KZAI's simulated crowds (bitcoin by default; pass coin for ethereum or starknet): the verdict (bullish, bearish or neutral by net flow), what the crowd said (reads of the day) against what it did (buys, sells, holds and simulated dollars), and flows and orders by temperament (own decision or standing order). Marked live or replay. Use it for 'what did the crowd do yesterday'.",
      inputSchema: z.object({ coin: Coin_ }),
      annotations: { ...READ_ONLY, title: 'The newest day' },
    },
    ({ coin: id }) =>
      run(async () => {
        const coin = coinOf(id)
        let latest
        try {
          latest = await getView(env, ctx, paths.latest(coin), { viewName: 'latest' }, latestView)
        } catch (err) {
          if (err instanceof KzaiError && err.status === 404) return noCoinYet(coin)
          throw err
        }
        if (!latest.date) return noCoinYet(coin)
        const day = await fullDay(env, ctx, coin, latest.date)
        return answer({ verdict_line: latest.verdict_line, n_days_stored: latest.n_days_stored, ...day })
      }),
  )

  server.registerTool(
    'crowd_day',
    {
      title: 'One stored day',
      description:
        "One stored day of one of KZAI's simulated crowds (bitcoin by default; pass coin), by date: the same shape as crowd_today (verdict, said against did, flows and orders by temperament), plus how that day's call turned out at the next close. Marked live or replay. Use it to explain a single day, for example a wrong call.",
      inputSchema: z.object({ date: Date_, coin: Coin_, crowd: Crowd_ }),
      annotations: { ...READ_ONLY, title: 'One stored day' },
    },
    ({ date, coin: id, crowd }) =>
      run(async () => {
        const coin = coinOf(id)
        if (!possibleDay(date)) return notFoundDay(coin, date, crowd)
        try {
          return answer(await fullDay(env, ctx, coin, date, crowd))
        } catch (err) {
          if (err instanceof KzaiError && err.status === 404) return notFoundDay(coin, date, crowd)
          throw err
        }
      }),
  )

  server.registerTool(
    'crowd_calendar',
    {
      title: 'Every stored day',
      description:
        "Stored days of one of KZAI's simulated crowds (bitcoin by default; pass coin) in one line each: date, live or replay, the crowd's close, the verdict, the next day's move and whether the call was right (neutral days are not calls). The last 90 days unless you pass from and to. Use it to find dates before calling crowd_day or crowd_newspaper.",
      inputSchema: z.object({ coin: Coin_, crowd: Crowd_, from: From_, to: To_ }),
      annotations: { ...READ_ONLY, title: 'Every stored day' },
    },
    ({ coin: id, crowd, from, to }) =>
      run(async () => {
        const coin = coinOf(id)
        let record, score, latest
        try {
          ;[record, score, latest] = await Promise.all([
            getView(env, ctx, paths.record(coin), { crowd, viewName: 'record' }, recordView),
            getView(env, ctx, paths.scorecard(coin), { viewName: 'scorecard' }, scorecardView),
            crowd ? Promise.resolve(null) : getView(env, ctx, paths.latest(coin), { viewName: 'latest' }, latestView),
          ])
        } catch (err) {
          if (err instanceof KzaiError && err.status === 404) return noCoinYet(coin)
          throw err
        }
        const allDates = record.equity.rows.map((r) => r[0] as string)
        const win = windowOf(allDates, from, to)
        const c = crowdScore(score, crowd ?? (record.record.population_id as string | undefined))
        const byDate = new Map((c?.days ?? []).map((d) => [d.date, d]))
        const fmt = (v: unknown) => (typeof v === 'number' ? v.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : 'n/a')
        const pct = (v: unknown) => (typeof v === 'number' ? `${v > 0 ? '+' : ''}${v.toFixed(2)}%` : 'n/a')
        let live = 0
        let replay = 0
        const lines = record.equity.rows.filter((row) => win.has(row[0] as string)).map((row) => {
          const [date, close] = row as [string, number | null]
          const d = byDate.get(date)
          const mode = d?.mode ?? (latest && latest.date === date ? latest.mode : null) ?? 'unknown'
          if (mode === 'live') live += 1
          if (mode === 'replay') replay += 1
          const verdict = d?.verdict ?? (latest && latest.date === date ? latest.verdict : null) ?? 'n/a'
          const outcome = !d
            ? 'next close: not yet in the record'
            : d.verdict === 'neutral'
              ? `next move ${pct(d.next_move_pct)}, not a call`
              : `next move ${pct(d.next_move_pct)}, ${d.hit === true ? 'right' : d.hit === false ? 'wrong' : 'not scored'}`
          return `${date} · ${mode} · close ${fmt(close)} · verdict ${verdict} · ${outcome}`
        })
        return answer({
          coin: coin.name,
          symbol: coin.symbol,
          crowd: record.record.population_id ?? crowd ?? null,
          window: { from: win.from, to: win.to, n_days_stored_in_all: allDates.length, ...(win.defaulted ? { note: 'Last 90 days by default; pass from and to for other days.' } : {}) },
          n_days: lines.length,
          n_live: live,
          n_replay: replay,
          mode_meaning: MODE_MEANING,
          verdict_rule: VERDICT_RULE,
          close_note:
            "The close is the one stored with KZAI's equity curve. On live days the close the crowd decided at (crowd_day's close_the_crowd_saw) can differ slightly from the market's daily close.",
          days: lines,
        })
      }),
  )

  server.registerTool(
    'crowd_record',
    {
      title: 'Record and scorecard',
      description:
        "The record and scorecard of one of KZAI's simulated crowds (bitcoin by default; pass coin): every call (bullish or bearish day) and how it turned out at the next close, the wrong days, neutral days that moved more than 1%, hit counts by side, the crowd's money against simply holding the coin (an equity curve by day), profit and loss by temperament, the band hit rate with its always-neutral baseline, and the other crowd versions in one line each. Totals cover the whole record; the day-by-day lists cover the last 90 days unless you pass from and to (a longer window gives the equity curve weekly).",
      inputSchema: z.object({ coin: Coin_, crowd: Crowd_, from: From_, to: To_ }),
      annotations: { ...READ_ONLY, title: 'Record and scorecard' },
    },
    ({ coin: cid, crowd, from, to }) =>
      run(async () => {
        const coin = coinOf(cid)
        let record, score
        try {
          ;[record, score] = await Promise.all([
            getView(env, ctx, paths.record(coin), { crowd, viewName: 'record' }, recordView),
            getView(env, ctx, paths.scorecard(coin), { viewName: 'scorecard' }, scorecardView),
          ])
        } catch (err) {
          if (err instanceof KzaiError && err.status === 404) return noCoinYet(coin)
          throw err
        }
        const id = crowd ?? (record.record.population_id as string | undefined)
        const allDates = record.equity.rows.map((r) => r[0] as string)
        const win = windowOf(allDates, from, to)
        const rows = record.equity.rows.filter((r) => win.has(r[0] as string))
        const weekly = rows.length > WINDOW_DAYS
        const curve = weekly ? rows.filter((_, i) => i % 7 === 0 || i === rows.length - 1) : rows
        const sc = scorecardFor(score, id)
        const scorecard = sc && {
          ...sc,
          every_call: sc.every_call.filter((d) => win.has(d.date)),
          wrong_days: sc.wrong_days.filter((d) => win.has(d.slice(0, 10))),
          neutral_days_that_moved_more_than_band: sc.neutral_days_that_moved_more_than_band.filter((d) => win.has(d.date)),
        }
        return answer({
          coin: coin.name,
          symbol: coin.symbol,
          crowd: id ?? null,
          window: {
            from: win.from,
            to: win.to,
            n_days_stored_in_all: allDates.length,
            equity_curve: weekly ? 'weekly (every 7th stored day and the last)' : 'daily',
            note: 'Totals (calls, hits, money, cohorts) cover the whole record; every_call, wrong_days, neutral days and the equity curve cover this window.',
          },
          mode_meaning: MODE_MEANING,
          verdict_rule: VERDICT_RULE,
          scorecard,
          band_hit_rate_note:
            "record.verdict_hit_rate is a different number from the scorecard: it counts every day, and a neutral verdict is right when the next close stays inside ±1%. Print it only by that name, beside record.neutral_baseline (what always saying neutral would have scored).",
          ...record,
          equity: { ...record.equity, rows: curve },
        })
      }),
  )

  server.registerTool(
    'crowd_newspaper',
    {
      title: 'The newspaper of a day',
      description:
        "The newspaper one of KZAI's simulated crowds read before it decided on a given day (bitcoin by default; pass coin), built from real news: headlines and decks by section, the digest text of each section, and how many sources answered. Since 9 November the general sections are one global edition shared by every coin, plus that coin's own desk. A full paper can be long; pass `section` (e.g. front_page, macro, technical_trading) to read one section.",
      inputSchema: z.object({
        date: Date_,
        coin: Coin_,
        section: z.string().max(64).optional().describe('One section id to return; leave it out for the whole paper. The answer lists the sections present.'),
      }),
      annotations: { ...READ_ONLY, title: 'The newspaper of a day' },
    },
    ({ date, coin: id, section }) =>
      run(async () => {
        const coin = coinOf(id)
        if (!possibleDay(date)) return failure(`No newspaper for ${date}. Call crowd_calendar for the stored dates.`)
        let paper: Record<string, any>
        try {
          paper = await getView(env, ctx, paths.newspaper(coin, date), { day: date, viewName: 'newspaper' }, newspaperView)
        } catch (err) {
          if (err instanceof KzaiError && err.status === 404) return failure(`No newspaper for ${date}. Call crowd_calendar for the stored dates.`)
          throw err
        }
        const sections = Object.keys(paper.digest ?? {})
        if (section) {
          if (!sections.includes(section)) return failure(`No section "${section}" on ${date}. Sections present: ${sections.join(', ') || 'none'}.`)
          return answer({
            coin: coin.name,
            date,
            section,
            headline: paper.headlines?.[section] ?? null,
            digest: paper.digest?.[section] ?? null,
            sections_present: sections,
          })
        }
        return answer({ coin: coin.name, note: 'The paper is built from real news; the crowd that read it is simulated.', ...paper, sections_present: sections })
      }),
  )

  server.registerTool(
    'crowd_population',
    {
      title: 'The crowd by temperament',
      description:
        "Who one of KZAI's simulated crowds is now (bitcoin by default; pass coin), by temperament (cautious investors, methodical investors, FOMO traders, panic sellers, speculators, whales): how many people, subtypes, simulated money in that coin's wallets, cash share, coins held, average profit and loss, moods, median loss tolerance and patience. Never one person.",
      inputSchema: z.object({ coin: Coin_, crowd: Crowd_ }),
      annotations: { ...READ_ONLY, title: 'The crowd by temperament' },
    },
    ({ coin: id, crowd }) =>
      run(async () => {
        const coin = coinOf(id)
        try {
          return answer({ coin: coin.name, symbol: coin.symbol, ...(await getView(env, ctx, paths.people(coin), { crowd, viewName: 'people' }, peopleView)) })
        } catch (err) {
          if (err instanceof KzaiError && err.status === 404) return noCoinYet(coin)
          throw err
        }
      }),
  )

  server.registerResource(
    'reading-the-record',
    GUIDE_URI,
    {
      title: "How to read KZAI's record",
      description: 'The language, the verdict and scorecard rules, live against replay, said against did, and what not to do. Read before writing about the crowd.',
      mimeType: 'text/markdown',
    },
    async (uri) => ({ contents: [{ uri: uri.href, mimeType: 'text/markdown', text: GUIDE }] }),
  )

  server.registerPrompt(
    'read_the_crowd',
    {
      title: "Read KZAI's crowd",
      description: "Load the guide to reading KZAI's simulated crowd before answering a question about it.",
    },
    () => ({
      messages: [
        {
          role: 'user' as const,
          content: { type: 'text' as const, text: `Use this guide when you read KZAI's crowd with the crowd_* tools.\n\n${GUIDE}` },
        },
      ],
    }),
  )

  return server
}

// ── the Worker ───────────────────────────────────────────────────────────────

function withCors(res: Response): Response {
  const out = new Response(res.body, res)
  for (const [k, v] of Object.entries(CORS)) if (!out.headers.has(k)) out.headers.set(k, v)
  return out
}

function page(status = 200): Response {
  return new Response(PAGE, {
    status,
    headers: { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'public, max-age=300', 'X-Content-Type-Options': 'nosniff', ...CORS },
  })
}

/** A limiter that fails must never take the server down with it. */
async function withinLimit(req: Request, env: Env): Promise<boolean> {
  if (!env.MCP_LIMITER) return true
  try {
    const key = req.headers.get('cf-connecting-ip') ?? 'unknown'
    return (await env.MCP_LIMITER.limit({ key })).success
  } catch (err) {
    console.error('limiter failed', err instanceof Error ? err.message : err)
    return true
  }
}

function tooMany(): Response {
  return new Response(
    JSON.stringify({
      jsonrpc: '2.0',
      id: null,
      error: { code: -32029, message: `Rate limit: ${LIMIT_PER_MINUTE} requests a minute per IP. Wait a minute and try again; a past day never changes, so read it once.` },
    }),
    { status: 429, headers: { 'Content-Type': 'application/json', 'Retry-After': '60', ...CORS } },
  )
}

export default {
  async fetch(req: Request, env: Env, ctx: Ctx): Promise<Response> {
    const url = new URL(req.url)
    const path = url.pathname.replace(/\/+$/, '') || '/'

    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: CORS })

    const browser = req.method === 'GET' && (req.headers.get('accept') ?? '').includes('text/html')
    if (path === '/' && (req.method === 'GET' || req.method === 'HEAD')) return page()
    if (path === '/mcp' && browser) return page()
    if (path !== '/mcp') return page(404)

    if (!(await withinLimit(req, env))) return tooMany()

    const handler = createMcpHandler(() => createServer(env, ctx), {
      route: '/mcp',
      corsOptions: { origin: '*', methods: CORS['Access-Control-Allow-Methods'], headers: CORS['Access-Control-Allow-Headers'], exposeHeaders: CORS['Access-Control-Expose-Headers'], maxAge: 86400 },
      allowedHostnames: ['mcp.kzai.org', 'localhost', '127.0.0.1'],
      // Open, read-only, no cookies or credentials: any browser origin may call it.
      allowedOriginHostnames: '*',
    })
    const res = await handler(new Request(url.origin + '/mcp' + url.search, req), env, ctx)
    return withCors(res)
  },
}
