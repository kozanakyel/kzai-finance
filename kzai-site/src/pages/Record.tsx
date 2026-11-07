import { Link } from 'react-router-dom'
import { SYMBOL } from '../lib/api'
import { LineChart } from '../components/diagrams/LineChart'
import { MoneyStack } from '../components/diagrams/SystemFigures'
import { PageHeader } from '../components/layout/PageHeader'
import { Section } from '../components/layout/Section'
import { CredibilityBanner } from '../components/ui/CredibilityBanner'
import { ApiBoundary, Caption } from '../components/ui/DataState'
import { PopulationBadge } from '../components/ui/PopulationBadge'
import { Reveal } from '../components/ui/Reveal'
import { Row, Stat } from '../components/ui/Stat'
import { archetypeLabel } from '../data/personalities'
import { POPULATIONS, SCORING_RULES } from '../data/trackRecord'
import { useApi } from '../hooks/useApi'
import { usePageMeta } from '../hooks/usePageMeta'
import { usePopulation } from '../hooks/usePopulation'
import type { CohortPnL, CrowdRecord } from '../lib/api'
import { num, ofN, pctSigned, rate, ratioPct, titleCase, usd, usdSigned } from '../lib/format'

function Th({ children, right = false }: { children: string; right?: boolean }) {
  return (
    <th className={`num px-4 py-3 text-[10px] font-medium uppercase tracking-wider ${right ? 'text-right' : ''}`}>
      {children}
    </th>
  )
}

function CohortTable({ rows, subtype = false }: { rows: CohortPnL[]; subtype?: boolean }) {
  const anyDeposits = rows.some((c) => c.deposits_usd > 0)
  const anyPersona = rows.some((c) => c.n_asleep > 0 || c.n_reflex_orders > 0)
  return (
    <div className="panel overflow-x-auto">
      <table className="w-full min-w-[820px] text-left text-sm">
        <thead>
          <tr className="border-b border-line text-ink-faint">
            <Th>cohort</Th>
            {subtype && <Th>sub-type</Th>}
            <Th right>people</Th>
            <Th right>start</Th>
            <Th right>end</Th>
            {anyDeposits && <Th right>deposits</Th>}
            <Th right>P&L</Th>
            <Th right>buys</Th>
            <Th right>sells</Th>
            <Th right>holds</Th>
            {anyPersona && <Th right>asleep</Th>}
            {anyPersona && <Th right>reflexes</Th>}
            <Th right>fallbacks</Th>
          </tr>
        </thead>
        <tbody>
          {rows.map((c) => (
            <tr key={`${c.archetype}-${c.subtype ?? ''}`} className="border-b border-line/50 last:border-0">
              <td className="px-4 py-3 font-medium text-ink">{archetypeLabel(c.archetype)}</td>
              {subtype && <td className="num px-4 py-3 text-xs text-ink-dim">{c.subtype ? titleCase(c.subtype) : 'n/a'}</td>}
              <td className="num px-4 py-3 text-right text-ink-dim">{c.n_personas}</td>
              <td className="num px-4 py-3 text-right text-ink-dim">{usd(c.start_equity_usd)}</td>
              <td className="num px-4 py-3 text-right text-ink">{usd(c.end_equity_usd)}</td>
              {anyDeposits && <td className="num px-4 py-3 text-right text-ink-dim">{usd(c.deposits_usd)}</td>}
              <td className={`num px-4 py-3 text-right font-bold ${c.pnl_pct === null ? 'text-ink-dim' : c.pnl_pct >= 0 ? 'text-bullish' : 'text-bearish'}`}>
                {pctSigned(c.pnl_pct)}
              </td>
              <td className="num px-4 py-3 text-right text-ink-dim">{c.n_buys}</td>
              <td className="num px-4 py-3 text-right text-ink-dim">{c.n_sells}</td>
              <td className="num px-4 py-3 text-right text-ink-dim">{c.n_holds}</td>
              {anyPersona && <td className="num px-4 py-3 text-right text-ink-dim">{c.n_asleep}</td>}
              {anyPersona && <td className="num px-4 py-3 text-right text-ink-dim">{c.n_reflex_orders}</td>}
              <td className="num px-4 py-3 text-right text-ink-dim">{c.n_fallback}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function ArchiveLine({ shown }: { shown: string }) {
  const others = POPULATIONS.filter((p) => p.id !== shown)
  const here = POPULATIONS.find((p) => p.id === shown)
  if (others.length === 0) return null
  return (
    <p className="num text-xs leading-relaxed text-ink-dim">
      Showing <strong className="text-ink">{here?.label ?? 'this crowd'}</strong>. Also on record:{' '}
      {others.map((p, i) => (
        <span key={p.id}>
          {i > 0 ? ' · ' : ''}
          <Link to={`/record?population=${p.id}`} className="text-signature underline decoration-line underline-offset-4 hover:decoration-signature">
            {p.label}
          </Link>
        </span>
      ))}
      . Each crowd starts from fresh wallets and is scored on its own days; nothing is pooled.
    </p>
  )
}

function RecordView({ data }: { data: CrowdRecord }) {
  const { requested } = usePopulation()
  const { record: r, is_credible, min_credible_sample, equity } = data
  const window = `${r.first_day ?? 'n/a'} → ${r.last_day ?? 'n/a'}`
  const spread = Object.entries(r.verdict_spread)
    .map(([k, v]) => `${k} ${v}`)
    .join(' · ')
  const nPeople = r.cohorts.reduce((s, c) => s + c.n_personas, 0)
  const personDays = r.n_runs * nPeople

  return (
    <div className="space-y-16">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <PopulationBadge nPeople={nPeople || undefined} requested={requested} resetTo="/record" />
        <div className="max-w-2xl">
          <ArchiveLine shown={r.population_id} />
        </div>
      </div>

      {!is_credible && <CredibilityBanner nScored={r.n_days_scored} floor={min_credible_sample} />}

      <Reveal>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Stat label="days scored" value={r.n_days_scored} sub={`${r.n_runs} runs stored · ${Object.entries(r.mode_counts).map(([k, v]) => `${v} ${k}`).join(', ')}`} />
          <Stat label="window" value={<span className="text-xl">{window}</span>} sub={r.symbol} />
          <Stat
            label="crowd P&L · net of deposits"
            value={pctSigned(r.crowd_pnl_pct)}
            sub={`buy-and-hold ${pctSigned(r.buy_and_hold_pct)} · ${usd(r.crowd_start_equity_usd)} → ${usd(r.crowd_end_equity_usd)}${r.crowd_deposits_usd > 0 ? ` · ${usd(r.crowd_deposits_usd)} deposited, not counted as gain` : ''}`}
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
              { id: 'crowd', label: 'crowd equity', color: '#c2552b', values: equity.crowd_equity },
              { id: 'bh', label: 'holding', color: '#17120e', values: equity.buy_and_hold_equity },
            ]}
            format={(v) => usd(v)}
            ariaLabel="Line chart of the crowd's total equity against a buy-and-hold portfolio of the same starting value, one point per stored day"
          />
          <LineChart
            title="market-maker book equity"
            dates={equity.dates}
            series={[
              { id: 'mm', label: 'book equity', color: '#23465a', values: equity.mm_equity },
              { id: 'fees', label: 'fee income', color: '#6b5f53', values: equity.mm_fee_income },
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
        <div className="mt-5">
          <CohortTable rows={r.cohorts} />
        </div>
        <Caption>
          Decisions are person-days over the window: {r.n_runs} runs × the cohort’s head count ({personDays} in all
          {r.n_asleep > 0 ? `, ${r.n_asleep} of them asleep` : ''}). P&L is marked to real closes and net of deposits; a
          reflex order is one the person’s own stop, target or schedule placed in code.
        </Caption>
        {r.subtype_cohorts.length > 0 && (
          <details className="mt-6">
            <summary className="num cursor-pointer text-xs uppercase tracking-[0.16em] text-signature">
              by sub-type · {r.subtype_cohorts.length} rows
            </summary>
            <div className="mt-4">
              <CohortTable rows={r.subtype_cohorts} subtype />
            </div>
            <Caption>Same scoring, one row per sub-type. Small cohorts carry their head count so a single wallet never reads as a trend.</Caption>
          </details>
        )}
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
        </div>
      </Reveal>
    </div>
  )
}

export function Record() {
  usePageMeta('Record', 'Every KZAI run scored against the real closes that followed, with every rate shown as x of n and the misses kept.')
  const { requested, withPop } = usePopulation()
  const rec = useApi<CrowdRecord>(withPop(`/crowd/record/${SYMBOL}`))
  return (
    <>
      <PageHeader
        eyebrow="Record · BTC arena · every voyage"
        title="Scores with their denominators."
        lede="Every run is appended, misses included, and every rate shows how many days it comes from. Each stored day is joined against the real closes that followed: simulated cohort P&L against holding, the market-maker book, activity against the realized move and, last, direction. One population at a time, each from fresh wallets."
      />
      <Section>
        {rec.status === 'error' && requested && (
          <div className="mb-6">
            <ArchiveLine shown={requested} />
          </div>
        )}
        <ApiBoundary state={rec} what={requested ? 'the archived record' : 'the scored record'} lines={8}>
          {(data) => <RecordView data={data} />}
        </ApiBoundary>
      </Section>
      {!requested && (
        <Section eyebrow="How the money moves" title="From one wallet to one verdict.">
          <Reveal>
            <div className="panel p-5 sm:p-9">
              <MoneyStack />
            </div>
          </Reveal>
        </Section>
      )}
    </>
  )
}
