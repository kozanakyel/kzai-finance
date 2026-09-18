# kzai.org — Watch the crowd

The public site for KZAI Finance: 36 simulated investors with wallets trade one
market on paper every day, and this site shows what they did, how the record
scores so far, and who those people are. Every live number is read from the
record's read-only API (`https://api.kzai.org`, schema at `/docs`); constants
are allowed only for history (the v1 post-mortem numbers) and the 30-day
credibility floor, and both are labelled as such.

React 19 + Vite 6 + Tailwind 4 + react-router 7, deployed by Netlify from
`main`.

## Pages

| Route         | Reads                                   | Shows                                                                                   |
| :------------ | :-------------------------------------- | :-------------------------------------------------------------------------------------- |
| `/`           | `/crowd/latest`, `/crowd/people`, `/crowd/record` | slogan, the live verdict strip, the crowd-flow diagram, how a day works, the people, what we score |
| `/today`      | `/crowd/record` (dates), `/crowd/days/{date}`, `/newspaper/{date}` | one stored day: verdict, flows, herding, the book, the payoff matrix, the analyst note, the paper, 36 rows |
| `/record`     | `/crowd/record`                         | credibility banner, tiles, two SVG line charts with table views, cohort / correlation / verdict / model tables |
| `/people`     | `/crowd/people`                         | archetype filter, roster table, one card per person                                     |
| `/technology` | `/health`                               | the three layers, the crowd-chain and newspaper diagrams, engineering rules, the API panel |
| `/history`    | —                                       | the v1 post-mortem paper and audit, the second window, what the audit pointed to and what shipped |

`/science` → `/history` and `/roadmap` → `/history#next` are 301 redirects in
`netlify.toml`.

## The proxy and the two environment variables

The browser never holds the API key. `netlify/functions/kzai.mts` serves
`/api/*`, allowlists the six endpoints the site reads, adds
`Authorization: Bearer ${KZAI_API_KEY}` server-side, forwards the upstream
status and body verbatim (so a 404's `detail` reaches the page) and sets CDN
cache headers (`s-maxage=300`) so one upstream call per five minutes per path
serves every visitor.

| Variable        | Value                    | Where                                                        |
| :-------------- | :----------------------- | :----------------------------------------------------------- |
| `KZAI_API_KEY`  | the read-only bearer key | Netlify → site `kzaifinance` → Environment variables, all scopes |
| `KZAI_API_BASE` | `https://api.kzai.org`   | same place; lets a preview point at a staging API            |

Neither has a `VITE_` prefix, so Vite never inlines them into the bundle.
`grep -r "kzai_" dist/` must stay empty.

## Local development

```bash
npm install
cp .env.example .env      # then paste the two values from the juve project's .env
npm run dev               # Vite + the Netlify emulator: /api/* runs the proxy locally
```

`.env` is gitignored. `npm run build` and `npm run lint` must be clean before
a commit; Netlify builds every push, and the deploy preview is checked before
merging to `main`.

## Rules the site keeps

- No number about the present is typed by hand.
- Every rate travels with its denominator; null renders as `n/a`, never 0.
- Below 30 scored days the site says so, above the fold.
- Degraded beats fake: an API error prints its reason where the numbers would be.
- The retired six-agent chain is history, not present — it lives only on `/history`.
- The disclaimer stays on every page that shows numbers.

*For informational purposes only. Not financial advice.*
