import { useEffect } from 'react'
import { Link } from 'react-router-dom'
import { Container } from '../layout/Container'
import { SITE } from '../../data/site'
import type { ApiState } from '../../hooks/useApi'
import type { CrowdLatest, CrowdRecord, Scorecard } from '../../lib/api'
import { callCounts } from '../../lib/baselines'
import { DEFAULT_COIN, type Coin } from '../../lib/coins'
import { empty, problem } from '../../lib/homeRead'
import { checked, partialText, stripText, summarize, type Snapshots } from '../../lib/homeStats'

/* The last part of the home page: the method in a few lines, the record so far, and where
   each subject is told in full. */

const PAGES = [
  ['/how-it-works', 'How it works', 'The method, and its limits'],
  ['/today', 'Today', 'Every person, every order'],
  ['/newspaper', 'The Morning Paper', 'What they read and quoted'],
  ['/record', 'Record', 'Every day scored, misses kept'],
  ['/population', 'Population', 'Who is in the crowd'],
  ['/research', 'Research', 'Studies and failed versions'],
  ['/kirke', 'Kirke & MCP', 'Read the record with an agent'],
] as const

// Home is keyed by symbol. Keep a dated copy across route changes and failed refreshes.
const saved: Snapshots = {}
function seed(symbol: string) {
  if (typeof document === 'undefined') return
  const raw = document.getElementById('root')?.dataset.stats
  return raw ? checked(JSON.parse(decodeURIComponent(raw))[symbol]) : undefined
}

/** The Worker fills the data-stat slots in the first HTML; the same snapshot seeds React. */
function RecordLine({ coin, latest, record }: { coin: Coin; latest: ApiState<CrowdLatest>; record: ApiState<CrowdRecord> }) {
  const { symbol, name } = coin
  const run = latest.status === 'ok' ? latest.data : undefined
  const history = record.status === 'ok' ? record.data : undefined
  const fresh = summarize(symbol, run, history)
  const previous = saved[symbol] ?? seed(symbol)
  const current = fresh && (!previous || fresh.date >= previous.date) ? fresh : previous
  useEffect(() => {
    if (current) saved[symbol] = current
  }, [symbol, current])
  const issue = [problem(latest), problem(record)].find((v) => v && v !== 'Loading…')
  const mismatch = run && history && !fresh
  const text = current ? stripText(current) : partialText(symbol, run, history)
  if (!current) {
    if (text.date === 'Close pending' && (issue || mismatch)) text.date = issue === 'No records yet' ? 'No close yet' : 'Close unavailable'
    if (text.days === 'Loading…') text.days = text.returns = problem(record) ?? (mismatch ? 'Unavailable' : 'Loading…')
  }
  const cells = [
    ['date', 'Latest close, UTC', text.date],
    ['days', 'On the record', text.days],
    ['returns', `Crowd · holding ${name}`, text.returns],
  ]
  return (
    <>
      <dl className="grid gap-x-8 gap-y-3 sm:grid-cols-3">
        {cells.map(([slot, label, value]) => (
          <div key={slot} className="flex items-baseline justify-between gap-3 border-t border-hair pt-3 sm:block">
            <dt className="text-sm text-ink-soft">{label}</dt>
            <dd className="m-0"><span data-stat={slot} className="whitespace-nowrap font-[Georgia,serif] text-[22px] leading-8">{value}</span></dd>
          </div>
        ))}
      </dl>
      {(issue || mismatch) && (
        <p role="status" className="text-sm">
          {issue ?? 'Close and record could not be verified.'}
          {current && ` · Last successful close: ${current.date}`}
          {issue === 'Refresh failed' && ' · Please try again later.'}
        </p>
      )}
    </>
  )
}

/** The crowd's count never stands alone: always “down” on the same call days is beside it. */
function Calls({ record, score, query }: { record: ApiState<CrowdRecord>; score: ApiState<Scorecard>; query: string }) {
  const last = score.status === 'ok' ? score.data.crowds.find((c) => c.population_id === score.data.live_population)?.last_day : null
  if (score.status !== 'ok' || score.refreshFailed || !score.data.crowds.length) {
    return (
      <p role="status" className="text-sm text-ink-soft">
        {score.status === 'loading' ? 'Loading scorecard…'
          : empty(score) || (score.status === 'ok' && !score.data.crowds.length) ? 'No scored days yet.'
          : last ? `Refresh failed · Last scorecard: ${last}`
          : 'Scorecard refresh failed. Try again later.'}
      </p>
    )
  }
  if (record.status !== 'ok') return null
  const card = score.data.crowds.find((c) => c.population_id === record.data.record.population_id)
  const all = card && callCounts(card)[0]
  if (!all) return null
  return (
    <p className="max-w-3xl leading-relaxed text-ink-dim">
      {all.calls === 0 ? 'The crowd has not picked a side yet. '
        : `The crowd picked a side on ${all.calls} of ${all.days} scored days and was right on ${all.hits}. Always saying “down” on those days was right on ${all.alwaysDown}. `}
      <Link to={`/record${query}#simple-rules`} className="whitespace-nowrap underline underline-offset-4">Compare with simple rules</Link>
    </p>
  )
}

export function Method({ coin, latest, record, score }: {
  coin: Coin; latest: ApiState<CrowdLatest>; record: ApiState<CrowdRecord>; score: ApiState<Scorecard>
}) {
  const query = coin.id === DEFAULT_COIN.id ? '' : `?coin=${coin.id}`
  return (
    <section aria-labelledby="method-h" className="border-t border-hair">
      <Container className="flex flex-col gap-6 py-9 sm:py-12">
        <h2 id="method-h" className="pub-heading text-[28px] md:text-[36px]">The method in short</h2>
        <p className="max-w-3xl font-[Georgia,serif] text-[22px] leading-snug">{SITE.question}</p>
        <p className="max-w-3xl text-lg leading-relaxed">
          KZAI is a simulation lab built to study that question. Simulated investors, each with a wallet and a memory, read the day’s real news, message each other and decide once a day.
          Code fills their orders at the real close. Every day is then scored against the next close, and the misses stay.
        </p>
        <RecordLine coin={coin} latest={latest} record={record} />
        <Calls record={record} score={score} query={query} />
        <nav aria-label="Explore KZAI" className="grid gap-x-8 sm:grid-cols-2 lg:grid-cols-3">
          {PAGES.map(([to, label, what]) => (
            <Link key={to} to={to + query} className="group flex min-h-12 items-center justify-between gap-3 border-t border-hair py-2.5">
              <span><span className="font-semibold group-hover:underline">{label}</span> <span className="block text-sm text-ink-soft">{what}</span></span>
              <span aria-hidden>→</span>
            </Link>
          ))}
        </nav>
      </Container>
    </section>
  )
}
