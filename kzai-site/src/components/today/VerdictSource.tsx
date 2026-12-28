import type { FlowSplit } from '../../lib/api'
import { ruleCount, verdictSource } from '../../lib/flowSplit'
import { usdSigned } from '../../lib/format'

/** Where the day's verdict came from, in one sentence, with the automatic orders
 *  that filled under it. The verdict itself is the stored one. */
export function VerdictSource({ split }: { split: FlowSplit }) {
  return (
    <section aria-label="Where the verdict came from" className="border-t-[3px] border-ink pt-4">
      <p className="num text-[11.5px] uppercase tracking-[0.08em] text-sea">Where the verdict came from</p>
      <p className="mt-3 max-w-3xl font-display text-[26px] font-light leading-[1.15] text-ink sm:text-[32px]">{verdictSource(split)}</p>
      {split.rules.length > 0 && (
        <p className="mt-3 text-[14.5px] leading-relaxed text-ink-soft">
          Automatic orders: {split.rules.map((r) => `${ruleCount(r.rule, r.n_buys + r.n_sells)} (${usdSigned(r.net_usd)})`).join(' · ')}
        </p>
      )}
    </section>
  )
}
