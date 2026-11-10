import { Reveal } from '../ui/Reveal'
import { useApi } from '../../hooks/useApi'
import { usePopulation } from '../../hooks/usePopulation'
import type { DayStoryOut, PatternTag } from '../../lib/api'
import { SYMBOL } from '../../lib/api'
import { pctSigned, usd } from '../../lib/format'

/**
 * The day's story, told from the ledger with no model: who bought yesterday and sold lower
 * today, who chased the candle, who copied someone they follow. A day the API has no story
 * for shows nothing at all, so older days and older servers stay quiet.
 */

function people(n: number): string {
  return n === 1 ? '1 person' : `${n} people`
}

function Codes({ tags, note }: { tags: PatternTag[]; note?: (t: PatternTag) => string | null }) {
  return (
    <div className="mt-2.5 flex flex-wrap gap-1.5">
      {tags.map((t) => (
        <span key={`${t.code}-${t.pattern}`} className="num rounded-full border border-line px-2.5 py-0.5 text-[11.5px] text-ink">
          {t.code}
          {note?.(t) ? <span className="text-ink-faint"> · {note(t)}</span> : null}
        </span>
      ))}
    </div>
  )
}

export function DayStory({ date, changed, memory }: { date: string; changed?: string | null; memory?: string[] }) {
  const { withPop } = usePopulation()
  const res = useApi<DayStoryOut>(withPop(`/crowd/story/${SYMBOL}/${date}`))
  const remembered = memory ?? []
  if (res.status !== 'ok') {
    if (!changed && remembered.length === 0) return null
    return (
      <Reveal>
        <article className="panel border-l-4 border-l-signature p-6 sm:p-8">
          <h2 className="text-2xl text-ink sm:text-3xl">The day's story</h2>
          {changed && <p className="mt-3 max-w-3xl text-[15px] leading-relaxed text-ink-dim">{changed}</p>}
          <Remembered texts={remembered} />
        </article>
      </Reveal>
    )
  }
  const s = res.data.story
  const of = (p: PatternTag['pattern']) => s.tags.filter((t) => t.pattern === p)
  const trips = of('round_trip')
  const green = of('chased_green')
  const red = of('dumped_red')
  const tripCodes = new Set(trips.map((t) => t.code))
  const stops = of('stopped_out').filter((t) => !tripCodes.has(t.code))
  const copied = Object.entries(s.copied).filter(([, who]) => who.length > 0)
  const byStop = trips.filter((t) => t.by === 'stop_loss').length
  const first = trips[0]
  const samePrices = trips.every((t) => t.bought_price === first?.bought_price && t.price === first?.price)
  const quiet = trips.length + green.length + red.length + stops.length + copied.length === 0

  const lines: { key: string; text: string; tags?: PatternTag[]; note?: (t: PatternTag) => string | null }[] = []
  if (trips.length > 0) {
    lines.push({
      key: 'trips',
      text:
        `${people(trips.length)} who bought yesterday sold lower today` +
        (samePrices && first ? `: in at ${usd(first.bought_price)}, out at ${usd(first.price)} (${pctSigned(first.loss_pct)})` : '') +
        `. ${trips.length - byStop} by their own call, ${byStop} by a stop.`,
      tags: trips,
      note: (t) => (t.by === 'stop_loss' ? 'stop' : 'own call'),
    })
  }
  if (green.length > 0) {
    lines.push({ key: 'green', text: `${people(green.length)} bought by their own call on a ${pctSigned(s.move_pct)} close.`, tags: green })
  }
  if (red.length > 0) {
    lines.push({ key: 'red', text: `${people(red.length)} sold by their own call on a ${pctSigned(s.move_pct)} close.`, tags: red })
  }
  for (const [leader, who] of copied) {
    lines.push({
      key: `copied-${leader}`,
      text: `${leader} moved first, and ${people(who.length)} who follow them did the same.`,
      tags: of('followed_leader').filter((t) => t.leader === leader),
    })
  }
  if (stops.length > 0) {
    lines.push({ key: 'stops', text: `${stops.length === 1 ? 'A stop' : `${stops.length} stops`} sold with no model call.`, tags: stops })
  }

  return (
    <Reveal>
      <article className="panel border-l-4 border-l-signature p-6 sm:p-8">
        <div className="flex flex-wrap items-baseline justify-between gap-3">
          <h2 className="text-2xl text-ink sm:text-3xl">The day's story</h2>
          <span className="num text-[11px] uppercase tracking-wider text-ink-faint">from the ledger · no model</span>
        </div>
        {changed && <p className="mt-3 max-w-3xl text-[15px] leading-relaxed text-ink-dim">{changed}</p>}
        {quiet ? (
          <p className="mt-3 text-sm leading-relaxed text-ink-dim">
            A quiet day. Nobody chased a candle, sold yesterday's buy lower or copied someone they follow.
          </p>
        ) : (
          <ul className="mt-4 space-y-5">
            {lines.map((l) => (
              <li key={l.key}>
                <p className="text-[15px] leading-relaxed text-ink">{l.text}</p>
                {l.tags && l.tags.length > 0 ? <Codes tags={l.tags} note={l.note} /> : null}
              </li>
            ))}
          </ul>
        )}
        <Remembered texts={remembered} />
      </article>
    </Reveal>
  )
}

/** What the society keeps from this day: its event, if several people shared one. */
function Remembered({ texts }: { texts: string[] }) {
  if (texts.length === 0) return null
  return (
    <div className="mt-6 flex flex-wrap items-center gap-3.5 rounded-[14px] border-[1.5px] border-dashed border-terracotta-deep bg-bg px-4 py-3.5">
      <span className="num text-[11.5px] font-semibold uppercase tracking-[0.06em] text-signature">What the crowd will remember</span>
      <div className="flex flex-[1_1_480px] flex-col gap-2">
        {texts.map((t) => (
          <p key={t} className="font-display text-[17px] leading-snug text-ink">
            {t}
          </p>
        ))}
      </div>
    </div>
  )
}
