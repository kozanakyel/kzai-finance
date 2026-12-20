# kzai-mcp

**mcp.kzai.org**: an open, read-only MCP server over KZAI's public record. Any agent can ask what
KZAI's simulated crowd did on Bitcoin, Ethereum or Starknet, how its calls turned out, and what
newspaper it read. No key, no sign-up.

It returns only what kzai.org already shows, by temperament (cautious investors, methodical
investors, FOMO traders, panic sellers, speculators, whales): never a persona code, a journal, a
belief note, a life story or one person's wallet (`src/scrub.ts` keeps them out of every answer).

## Connect

Streamable HTTP, stateless: `https://mcp.kzai.org/mcp`

```bash
claude mcp add --transport http kzai https://mcp.kzai.org/mcp
```

```json
{ "mcpServers": { "kzai": { "type": "http", "url": "https://mcp.kzai.org/mcp" } } }
```

Opening the address in a browser shows a plain page with the same instructions.

## Tools

Every tool takes `coin` (`bitcoin` by default, `ethereum`, `starknet`).

| Tool | Returns |
|---|---|
| `crowd_coins` | the three arenas, each with its newest stored day, verdict and day count |
| `crowd_today` | the newest day: the verdict, what the crowd said against what it did, flows and orders by temperament |
| `crowd_day` | one day by date, the same shape, plus how its call turned out at the next close |
| `crowd_calendar` | stored days, one line each: live or replay, close, verdict, next move, right or wrong (last 90 days unless `from`/`to`) |
| `crowd_record` | the scorecard: every call and its outcome, wrong days, money against holding the coin |
| `crowd_newspaper` | the paper the crowd read that day, by section, with how many sources answered |
| `crowd_population` | who the crowd is now, by temperament: head counts, subtypes, simulated money, cash share |

One resource, `kzai://guide/reading-the-record` (the same text as
`kzai-site/public/skills/kzai/SKILL.md`): the verdict and scorecard rules, live against replay,
and what not to claim. Agents are told to read it before writing about the crowd.

Every answer carries the same note: the people and the money are simulated, and nothing here is
investment advice or a trading signal.

## Limits

60 requests a minute per IP (Cloudflare rate limit `MCP_LIMITER`). The Worker reads KZAI's API
with its own key (`KZAI_API_KEY`); callers never see it.

## Layout

- `src/index.ts`: the server, its tools, the resource and the browser page
- `src/kzai.ts`: the coins, the API client and its errors
- `src/views.ts`: turns API answers into the shapes the tools return
- `src/scrub.ts`: the six temperaments, and the scrubber that keeps any one person out of a text
- `wrangler.jsonc`: the Worker `kzai-mcp`, its custom domain and the rate limit

## Run and deploy

Node 22, on Linux, macOS or Windows:

```bash
npm ci
npm run dev        # wrangler dev on http://localhost:8787/mcp, reads KZAI_API_KEY from the repo's root .env
npm run check      # type-check
```

A push to `main` that changes `kzai-mcp/` (or the guide it embeds) deploys the Worker through
`.github/workflows/deploy-kzai-mcp.yml`.

<sub>For informational purposes only. Not financial advice.</sub>
