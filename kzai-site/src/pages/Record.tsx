import { LineChart } from '../components/diagrams/LineChart'
import { PageHeader } from '../components/layout/PageHeader'
import { Section } from '../components/layout/Section'
import { CredibilityBanner } from '../components/ui/CredibilityBanner'
import { ApiBoundary, Caption } from '../components/ui/DataState'
import { Reveal } from '../components/ui/Reveal'
import { Row, Stat } from '../components/ui/Stat'
import { archetypeLabel } from '../data/personalities'
import { SITE } from '../data/site'
import { SCORING_RULES } from '../data/trackRecord'
import { useApi } from '../hooks/useApi'
import type { CrowdRecord } from '../lib/api'
import { num, ofN, pctSigned, rate, ratioPct, usd, usdSigned } from '../lib/format'

function Th({ children, right = false }: { children: string; right?: boolean }) {
  return (
    <th className={`num px-4 py-3 text-[10px] font-medium uppercase tracking-wider ${right ? 'text-right' : ''}`}>
      {children}
    </th>
  )
}

function RecordView({ data }: { data: CrowdRecord }) {
  const { record: r, is_credible, min_credible_sample, equity } = data
  const window = `${r.first_day ?? 'n/a'} → ${r.last_day ?? 'n/a'}`
  const spread = Object.entries(r.verdict_spread)
    .map(([k, v]) => `${k} ${v}`)
    .join(' · ')

  return (
    <div className="space-y-16">
      {!is_credible && <CredibilityBanner nScored={r.n_days_scored} floor={min_credible_sample} />}

      <Reveal>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Stat label="days scored" value={r.n_days_scored} sub={`${r.n_runs} runs stored · ${Object.entries(r.mode_counts).map(([k, v]) => `${v} ${k}`).join(', ')}`} />
          <Stat label="window" value={<span className="text-xl">{window}</span>} sub={`${r.symbol} · population ${r.population_id}`} />
          <Stat
            label="crowd P&L"
            value={pctSigned(r.crowd_pnl_pct)}
            sub={`buy-and-hold ${pctSigned(r.buy_and_hold_pct)} · ${usd(r.crowd_start_equity_usd)} → ${usd(r.crowd_end_equity_usd)}`}
            tone={r.crowd_pnl_pct === null ? 'dim' : r.crowd_pnl_pct >= 0 ? 'bullish' : 'bearish'}
          />
          <Stat
            label="market-maker P&L"
            value={usdSigned(r.mm_pnl_usd)}
            sub={`of which fees ${usdSigned(r.mm_fee_income_usd)} · book started at ${usd(r.mm_start_equity_usd)}`}
            tone={r.mm_pnl_usd >= 0 ? 'bullish' : 'bearish'}
          />
        </div>
      </Reveal>

      <Reveal>
        <div className="grid gap-5 lg:grid-cols-2">
          <LineChart
            title="crowd equity vs buy-and-hold"
            dates={equity.dates}
            series={[
              { id: 'crowd', label: 'crowd equity', color: '#a4462b', values: equity.crowd_equity },
              { id: 'bh', label: 'buy-and-hold', color: '#4b4a44', values: equity.buy_and_hold_equity },
            ]}
            format={(v) => usd(v)}
            ariaLabel="Line chart of the crowd's total equity against a buy-and-hold portfolio of the same starting value, one point per stored day"
          />
          <LineChart
            title="market-maker book equity"
            dates={equity.dates}
            series={[
              { id: 'mm', label: 'book equity', color: '#4a7c47', values: equity.mm_equity },
              { id: 'fees', label: 'fee income', color: '#8a887f', values: equity.mm_fee_income },
            ]}
            format={(v) => usd(v)}
            ariaLabel="Line chart of the market-maker book's equity and its cumulative fee income, one point per stored day"
          />
        </div>
        <Caption>
          Both portfolios start at the crowd’s initial equity by construction; the book starts at zero and is marked to
          each close. Closes: {equity.closes.map((c) => usd(c)).join(' · ')}.
        </Caption>
      </Reveal>

      <Reveal>
        <h2 className="text-2xl text-ink sm:text-3xl">Cohort P&L vs buy-and-hold {pctSigned(r.buy_and_hold_pct)}</h2>
        <div className="panel mt-5 overflow-x-auto">
          <table className="w-full min-w-[760px] text-left text-sm">
            <thead>
              <tr className="border-b border-line text-ink-faint">
                <Th>cohort</Th>
                <Th right>people</Th>
                <Th right>start</Th>
                <Th right>end</Th>
                <Th right>P&L</Th>
                <Th right>buys</Th>
                <Th right>sells</Th>
                <Th right>holds</Th>
                <Th right>fallbacks</Th>
              </tr>
            </thead>
            <tbody>
              {r.cohorts.map((c) => (
                <tr key={c.archetype} className="border-b border-line/50 last:border-0">
                  <td className="px-4 py-3 font-medium text-ink">{archetypeLabel(c.archetype)}</td>
                  <td className="num px-4 py-3 text-right text-ink-dim">{c.n_personas}</td>
                  <td className="num px-4 py-3 text-right text-ink-dim">{usd(c.start_equity_usd)}</td>
                  <td className="num px-4 py-3 text-right text-ink">{usd(c.end_equity_usd)}</td>
                  <td className={`num px-4 py-3 text-right font-bold ${c.pnl_pct === null ? 'text-ink-dim' : c.pnl_pct >= 0 ? 'text-bullish' : 'text-bearish'}`}>
                    {pctSigned(c.pnl_pct)}
                  </td>
                  <td className="num px-4 py-3 text-right text-ink-dim">{c.n_buys}</td>
                  <td className="num px-4 py-3 text-right text-ink-dim">{c.n_sells}</td>
                  <td className="num px-4 py-3 text-right text-ink-dim">{c.n_holds}</td>
                  <td className="num px-4 py-3 text-right text-ink-dim">{c.n_fallback}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <Caption>Decisions are person-days over the window: {r.n_runs} runs × the cohort’s head count. P&L is marked to real closes.</Caption>
      </Reveal>

      <Reveal>
        <div className="grid gap-5 lg:grid-cols-2">
          <div className="panel p-6">
            <h2 className="text-xl text-ink">Correlations · n={r.n_corr}</h2>
            <div className="mt-3">
              <Row label="activity vs |next-day return|">{num(r.corr_activity_absret, 3)}</Row>
              <Row label="net flow vs next-day return">{num(r.corr_flow_nextret, 3)}</Row>
              <Row label="implied move vs real move">{num(r.corr_implied_real, 3)}</Row>
            </div>
            <p className="mt-4 text-xs leading-relaxed text-ink-faint">
              n/a until enough day pairs exist to compute one. A correlation is never invented from fewer points than it needs.
            </p>
          </div>
          <div className="panel p-6">
            <h2 className="text-xl text-ink">Verdict direction · secondary</h2>
            <div className="mt-3">
              <Row label="hit rate at ±1%">{rate(r.verdict_hit_rate, r.verdict_n)}</Row>
              <Row label="always-neutral baseline">{rate(r.neutral_baseline, r.verdict_n)}</Row>
              <Row label="spread">{spread || 'n/a'}</Row>
            </div>
            <p className="mt-4 text-xs leading-relaxed text-ink-faint">
              A verdict is scored only once its next real close exists, so n lags the days stored by one.
            </p>
          </div>
        </div>
      </Reveal>

      <Reveal>
        <h2 className="text-2xl text-ink sm:text-3xl">Per model</h2>
        <div className="panel mt-5 overflow-x-auto">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead>
              <tr className="border-b border-line text-ink-faint">
                <Th>model</Th>
                <Th right>decisions</Th>
                <Th right>fallbacks</Th>
                <Th right>buy</Th>
                <Th right>sell</Th>
                <Th right>hold</Th>
                <Th right>latency</Th>
                <Th right>cost</Th>
              </tr>
            </thead>
            <tbody>
              {r.models.map((m) => (
                <tr key={m.model} className="border-b border-line/50 last:border-0">
                  <td className="num px-4 py-3 text-ink">{m.model}</td>
                  <td className="num px-4 py-3 text-right text-ink-dim">{m.n_decisions}</td>
                  <td className="num px-4 py-3 text-right text-ink-dim">{ofN(m.n_fallback, m.n_decisions)}</td>
                  <td className="num px-4 py-3 text-right text-ink-dim">{ratioPct(m.action_shares.BUY ?? null, 1)}</td>
                  <td className="num px-4 py-3 text-right text-ink-dim">{ratioPct(m.action_shares.SELL ?? null, 1)}</td>
                  <td className="num px-4 py-3 text-right text-ink-dim">{ratioPct(m.action_shares.HOLD ?? null, 1)}</td>
                  <td className="num px-4 py-3 text-right text-ink-dim">{num(m.mean_latency_s, 2)}s</td>
                  <td className="num px-4 py-3 text-right text-ink-dim">${num(m.cost_usd, 4)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <Caption>
          Action shares are of that model’s decisions over the window. Total model cost over the record: ${num(r.total_cost_usd, 4)}.
        </Caption>
      </Reveal>

      <Reveal>
        <div className="panel p-6 sm:p-8">
          <h2 className="text-xl text-ink">How this page is scored</h2>
          <ul className="mt-4 space-y-3">
            {SCORING_RULES.map((rule) => (
              <li key={rule} className="flex items-start gap-2.5 text-sm leading-relaxed text-ink-dim">
                <span className="mt-1.5 inline-block size-1.5 shrink-0 rounded-full bg-accent" />
                {rule}
              </li>
            ))}
          </ul>
          <p className="num mt-6 text-xs uppercase tracking-wider text-warn/80">{SITE.disclaimer}</p>
        </div>
      </Reveal>
    </div>
  )
}

export function Record() {
  const rec = useApi<CrowdRecord>('/crowd/record')
  return (
    <>
      <PageHeader
        eyebrow="Record"
        title="How the crowd scores so far"
        lede="Every stored day joined against the real closes that followed: cohort P&L against buy-and-hold, the market-maker book, activity against the realized move, and — last — verdict direction with its denominator. Nothing on this page is typed by hand."
      />
      <Section>
        <ApiBoundary state={rec} what="the scored record" lines={8}>
          {(data) => <RecordView data={data} />}
        </ApiBoundary>
      </Section>
    </>
  )
}
