import type { FlowPart, FlowSplit } from '../../lib/api'
import { ruleLabel, verdictSource } from '../../lib/flowSplit'
import { ratioPct, ratioPctSigned, usdSigned } from '../../lib/format'

const counted = (p: FlowPart) =>
  [p.n_sells && `${p.n_sells} sold`, p.n_buys && `${p.n_buys} bought`].filter(Boolean).join(' · ') || 'no orders'

/** One signed bar from a shared zero line, with the margin a verdict needs marked on both sides. */
function Bar({ label, part, scale, margin, color }: { label: string; part: FlowPart; scale: number; margin: number; color: string }) {
  const at = (ratio: number) => 50 + (ratio / scale) * 50
  const end = at(part.flow_ratio)
  return (
    <div className="flex flex-col gap-1.5 py-3">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4">
        <span className="text-[15px] font-semibold text-ink">{label}</span>
        <span className="num text-sm font-semibold text-ink">{ratioPctSigned(part.flow_ratio)}</span>
      </div>
      <div className="relative h-6 bg-panel-2" aria-hidden>
        <span className="absolute inset-y-1" style={{ left: `${Math.min(50, end)}%`, width: `${Math.abs(end - 50)}%`, backgroundColor: color }} />
        <span className="absolute inset-y-0 border-l border-ink" style={{ left: '50%' }} />
        {[-margin, margin].map((m) => (
          <span key={m} className="absolute inset-y-0 border-l border-dashed border-ink-faint" style={{ left: `${at(m)}%` }} />
        ))}
      </div>
      <span className="num text-[12px] text-ink-soft">
        {counted(part)} · net {usdSigned(part.net_usd)}
      </span>
    </div>
  )
}

/** Where the day's verdict came from: what people decided and what a rule placed
 *  for them, on one scale. The verdict itself is the stored one. */
export function VerdictSource({ split, margin }: { split: FlowSplit; margin: number }) {
  const scale = Math.max(Math.abs(split.own.flow_ratio), Math.abs(split.automatic.flow_ratio), margin * 1.5) * 1.05
  return (
    <section aria-label="Where the verdict came from" className="border-[1.5px] border-ink p-4 sm:p-6">
      <p className="num text-[11.5px] uppercase tracking-[0.08em] text-sea">Where the verdict came from</p>
      <p className="mt-2 max-w-3xl font-display text-[22px] font-light leading-[1.2] text-ink sm:text-[28px]">{verdictSource(split)}</p>
      <div className="mt-3 divide-y divide-hair">
        <Bar label="Their own decisions" part={split.own} scale={scale} margin={margin} color="var(--color-sea)" />
        <Bar label="Automatic orders" part={split.automatic} scale={scale} margin={margin} color="var(--color-saffron)" />
      </div>
      {split.rules.length > 0 && (
        <ul className="num mt-1 flex flex-wrap gap-2 text-[12px] text-ink">
          {split.rules.map((r) => (
            <li key={r.rule} className="border border-hair px-2.5 py-1">
              {ruleLabel(r.rule)} · {counted(r)} · {usdSigned(r.net_usd)}
            </li>
          ))}
        </ul>
      )}
      <p className="mt-4 max-w-3xl text-[13.5px] leading-relaxed text-ink-soft">
        Net flow as a share of the crowd’s equity; dashed lines mark the ±{ratioPct(margin, 0)} a verdict needs. Automatic orders are
        stops, targets, rebalancing and schedules set beforehand. This only sorts the orders that were filled: it does not say what someone would
        have done without their stop.
      </p>
    </section>
  )
}
