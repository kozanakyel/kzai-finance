import type { CrowdScorecard, CrowdTrackRecord } from '../../lib/api'
import { FEW_CALLS, callCounts, exposureOf, type CallCounts } from '../../lib/baselines'
import { ofN, pctSigned } from '../../lib/format'

/*
 * The crowd beside three rules that need no crowd. Each row is one question with
 * its definition printed under it, the crowd's answer and the rule's answer; under
 * each answer the live and the replayed days are counted apart.
 */

const MODE_LABEL: Record<string, string> = { live: 'live', replay: 'replayed' }
const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

function day(iso: string, year = false): string {
  return new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-GB', { timeZone: 'UTC', day: 'numeric', month: 'short', year: year ? 'numeric' : undefined })
}

/** "Right 14 of 22. Always “down” got 14 too." */
export function rulesTitle(card: CrowdScorecard): string {
  const all = callCounts(card)[0]
  if (all.calls === 0) return 'It has not picked a side yet.'
  return `Right ${all.hits} of ${all.calls}. Always “down” got ${all.alwaysDown}${all.alwaysDown === all.hits ? ' too' : ''}.`
}

type Answer = { value: string; parts: { mode: string; value: string }[] }
type Row = { key: string; title: string; what: string; rule: string; crowd: Answer; other: Answer }

function rowsOf(card: CrowdScorecard, record: CrowdTrackRecord, coinName: string): Row[] {
  const [all, ...modes] = callCounts(card)
  const answer = (pick: (c: CallCounts) => string): Answer => ({ value: pick(all), parts: modes.map((m) => ({ mode: m.scope, value: pick(m) })) })
  const band = card.neutral.band_pct
  const rows: Row[] = []
  if (all.calls > 0) {
    rows.push({
      key: 'down',
      title: `The ${all.calls} ${all.calls === 1 ? 'day' : 'days'} it picked a side`,
      what: 'Right when the next close moved the way it was called, by any amount.',
      rule: 'always “down”',
      crowd: answer((c) => ofN(c.hits, c.calls)),
      other: answer((c) => ofN(c.alwaysDown, c.calls)),
    })
  }
  rows.push({
    key: 'neutral',
    title: `All ${all.days} scored days`,
    what: `A stricter count: up means more than +${band}%, down more than −${band}%, neutral anything between.`,
    rule: 'always “neutral”',
    crowd: answer((c) => ofN(c.bandHits, c.days)),
    other: answer((c) => ofN(c.alwaysNeutral, c.days)),
  })
  const whole = exposureOf(record, 'all')
  if (whole) {
    // Both modes or neither: one alone would read as the whole split.
    const found = modes.map((m) => exposureOf(record, m.scope)).filter((e) => e !== undefined)
    const apart = found.length === modes.length ? found : []
    const share = (e: { avg_asset_share: number }) => `${Math.round(e.avg_asset_share * 100)}%`
    const shares = apart.length > 0 ? ` (${apart.map((e) => `${share(e)} over the ${MODE_LABEL[e.scope]} days`).join(', ')})` : ''
    rows.push({
      key: 'money',
      title: `The money, ${day(whole.first_day)} to ${day(whole.last_day)}`,
      what: `The rule is a wallet with the same start and the same deposits that always kept ${share(whole)} in ${coinName}, the crowd’s own average${shares}. No fees. Hindsight: that average is only known afterwards.`,
      rule: `same ${coinName} share`,
      crowd: { value: pctSigned(whole.crowd_pnl_pct), parts: apart.map((e) => ({ mode: e.scope, value: pctSigned(e.crowd_pnl_pct) })) },
      other: { value: pctSigned(whole.matched_pnl_pct), parts: apart.map((e) => ({ mode: e.scope, value: pctSigned(e.matched_pnl_pct) })) },
    })
  }
  return rows
}

export function SimpleRules({ card, record, coinName, dark = false }: { card: CrowdScorecard; record: CrowdTrackRecord; coinName: string; dark?: boolean }) {
  const [all, ...modes] = callCounts(card)
  if (all.days === 0) return null
  const line = dark ? 'border-paper/15' : 'border-hair'
  const strong = dark ? 'text-paper' : 'text-ink'
  const soft = dark ? 'text-paper-dim' : 'text-ink-soft'
  const label = dark ? 'text-sea-light' : 'text-sea'
  const hold = record.buy_and_hold_pct
  const last = card.days[card.days.length - 1].date
  const only = modes.length === 0 ? (MODE_LABEL[card.days[0].mode] ?? card.days[0].mode) : null
  const notes = [
    all.calls > 0 && all.calls < FEW_CALLS && `${all.calls} ${all.calls === 1 ? 'call is' : 'calls are'} too few to tell skill from luck.`,
    hold !== null && hold !== 0 && `${coinName} ${hold < 0 ? 'fell' : 'rose'} over this window, which ${hold < 0 ? 'flatters' : 'works against'} always “down”.`,
  ].filter(Boolean)

  const cell = (who: string, a: Answer) => (
    <div className="flex min-w-0 flex-col gap-1">
      <span className={`num text-[11px] uppercase leading-snug tracking-[0.06em] ${label}`}>{who}</span>
      <span className={`whitespace-nowrap font-display text-[26px] font-light leading-none sm:text-[32px] ${strong}`}>{a.value}</span>
      {a.parts.map((p) => (
        <span key={p.mode} className={`num text-[12px] leading-snug ${soft}`}>
          {MODE_LABEL[p.mode] ?? p.mode} {p.value}
        </span>
      ))}
    </div>
  )

  return (
    <div className={`flex flex-col border ${line}`}>
      <div className={`flex flex-col gap-2.5 border-b p-4 sm:p-5 ${line}`}>
        <p className={`text-[15px] leading-snug ${strong}`}>
          The crowd picked a side on {all.calls} of {all.days} days.{' '}
          <span className={soft}>
            {modes.length > 0 ? `${cap(modes.map((m) => `${MODE_LABEL[m.scope] ?? m.scope} ${m.calls} of ${m.days}`).join(', '))}. ` : `All ${only}. `}
            On the rest it said “neutral”.
          </span>
        </p>
        <span className={`flex h-2 ${dark ? 'bg-paper/15' : 'bg-ink/10'}`} aria-hidden>
          <span className={dark ? 'bg-sea-light' : 'bg-sea'} style={{ width: `${(all.calls / all.days) * 100}%` }} />
        </span>
      </div>
      {rowsOf(card, record, coinName).map((r) => (
        <div
          key={r.key}
          className={`grid grid-cols-2 gap-x-4 gap-y-3.5 border-b p-4 sm:p-5 ${line} ${dark ? '' : 'md:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)_minmax(0,1fr)] md:gap-x-8'}`}
        >
          <div className={`col-span-2 flex flex-col gap-1 ${dark ? '' : 'md:col-span-1'}`}>
            <p className={`text-[15px] font-semibold leading-snug ${strong}`}>{r.title}</p>
            <p className={`max-w-xl text-[13px] leading-snug ${soft}`}>{r.what}</p>
          </div>
          {cell('the crowd', r.crowd)}
          {cell(r.rule, r.other)}
        </div>
      ))}
      <p className={`p-4 text-[13px] leading-snug sm:px-5 ${soft}`}>
        {notes.join(' ')} Calls scored {day(card.days[0].date)} to {day(last, true)}{record.last_day !== null && last < record.last_day ? '; the newest day waits for its next close' : ''}.
      </p>
    </div>
  )
}
