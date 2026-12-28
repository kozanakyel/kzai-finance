import type { CrowdDay } from '../../lib/api'
import { ratioPct, ratioPctSigned, usd } from '../../lib/format'
import { readersSummary } from '../../lib/newspaper'

const WORDS = [
  'zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten',
  'eleven', 'twelve', 'thirteen', 'fourteen', 'fifteen', 'sixteen', 'seventeen', 'eighteen', 'nineteen',
]
const TENS = ['', '', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty', 'ninety']

/** A count in words, the way a sentence starts with it; digits past 99. */
function word(n: number): string {
  if (n < 20) return WORDS[n]
  if (n < 100) return TENS[Math.floor(n / 10)] + (n % 10 ? `-${WORDS[n % 10]}` : '')
  return String(n)
}
const cap = (s: string) => s[0].toUpperCase() + s.slice(1)

/**
 * The day in one line, counted from the stored rows: what the people read,
 * then what they did with their money. Never written by a model.
 */
export function dayLine(day: CrowdDay): string {
  const r = readersSummary(day)
  const said =
    r.bearish + r.bullish + r.unclear === 0
      ? 'Nobody wrote a read of the day.'
      : r.bearish >= r.bullish
        ? `${cap(word(r.bearish))} read the day bearish${r.bullish ? `, ${word(r.bullish)} bullish` : ''}.`
        : `${cap(word(r.bullish))} read the day bullish${r.bearish ? `, ${word(r.bearish)} bearish` : ''}.`
  if (r.sold + r.bought === 0) return `${said} Nobody traded.`
  // The sells carry the line; the buys are in the bars beside it.
  const did = r.sold
    ? `${cap(word(r.sold))} sold${r.soldByRule ? (r.soldByRule === r.sold ? ', all by a rule set beforehand' : `, ${word(r.soldByRule)} of them by a rule set beforehand`) : ''}.`
    : `${cap(word(r.bought))} bought${r.boughtByRule ? (r.boughtByRule === r.bought ? ', all on a rule or schedule' : `, ${word(r.boughtByRule)} of them on a rule or schedule`) : ''}.`
  return `${said} ${did}`
}

export function DayLine({ day }: { day: CrowdDay }) {
  const run = day.run
  const r = readersSummary(day)
  const share = (k: number) => `${r.n ? (k / r.n) * 100 : 0}%`
  const pill = 'num rounded-full border border-[#5d7a8b] px-3 py-1.5 text-xs text-paper'
  const hasReads = r.bearish + r.bullish + r.unclear > 0
  return (
    <section aria-label="The day in one line" className="flex flex-wrap items-center gap-7 bg-black p-6 text-paper sm:p-8">
      <div className="flex flex-[1_1_420px] flex-col gap-2.5">
        <p className="num text-[11.5px] uppercase tracking-[0.08em] text-sea-light">
          {run.simulation_date} · {r.n} people · close {usd(run.close)}
        </p>
        <p className="font-display text-[26px] font-light leading-[1.15] sm:text-[34px]">{dayLine(day)}</p>
      </div>
      <div className="flex flex-[1_1_360px] flex-col gap-3.5">
        <div>
          <p className="text-[13px] text-paper-dim">
            {hasReads
              ? `What they said · bearish ${r.bearish} · bullish ${r.bullish} · unclear ${r.unclear} · no read ${r.noRead}`
              : 'What they said · no read stored: this population answered a checklist'}
          </p>
          <span className="mt-1.5 flex h-3 overflow-hidden rounded-full bg-paper/15">
            <span className="bg-terracotta" style={{ width: share(r.bearish) }} />
            <span className="bg-paper" style={{ width: share(r.bullish) }} />
            <span className="bg-saffron" style={{ width: share(r.unclear) }} />
          </span>
        </div>
        <div>
          <p className="text-[13px] text-paper-dim">
            What they did · sold {r.sold} · bought {r.bought} · held {r.held} · asleep {r.asleep}
          </p>
          <span className="mt-1.5 flex h-3 overflow-hidden rounded-full bg-paper/15">
            <span className="bg-terracotta" style={{ width: share(r.sold) }} />
            <span className="bg-paper" style={{ width: share(r.bought) }} />
          </span>
        </div>
        <div className="flex flex-wrap gap-2 pt-1">
          <span className={pill}>verdict · {run.verdict}</span>
          <span className={pill}>
            net flow {ratioPctSigned(run.flow_ratio)} of equity · margin ±{ratioPct(run.verdict_margin, 0)}
          </span>
          {day.flow_split?.automatic_changed_verdict && (
            <span className={pill}>own decisions alone · {day.flow_split.own_verdict}</span>
          )}
          <span className={pill}>{run.mode}</span>
        </div>
      </div>
    </section>
  )
}
