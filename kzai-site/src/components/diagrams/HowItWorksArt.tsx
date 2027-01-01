/**
 * The two figures of /how-it-works, in hairlines and plain text: the procedure
 * of one day, and one stored day from single decisions to the crowd's verdict.
 */
import { DAY_STEPS, DESIGN, ONE_DAY, type Who } from '../../data/howItWorks'

/** Validated as a pair on the daylight ground; every mark also has its label beside it. */
const HUE = { decision: '#1f6f9c', order: '#b8471f' } as const

const caption = 'mt-7 max-w-2xl text-sm leading-relaxed text-ink-soft'

function Mark({ who }: { who: Who }) {
  return <i aria-hidden className={`inline-block size-2.5 shrink-0 border border-ink ${who === 'agent' ? 'rounded-full' : ''}`} />
}

/** Figure 1: what is set, then the day in order. */
export function Procedure() {
  return (
    <figure className="m-0 max-w-3xl" id="figure-1">
      <div className="grid border border-ink/50 sm:grid-cols-3">
        {DESIGN.map((d, i) => (
          <div key={d.kind} className={`px-5 py-4 ${i ? 'border-t border-ink/50 sm:border-l sm:border-t-0' : ''}`}>
            <h3 className="text-[21px] leading-tight text-ink">{d.kind}</h3>
            <ul className="mt-2 space-y-1 text-[15px] leading-snug text-ink-soft">
              {d.items.map((item) => <li key={item}>{item}</li>)}
            </ul>
          </div>
        ))}
      </div>
      <div aria-hidden className="ml-5 h-8 w-px bg-ink/50" />
      <ol className="m-0 list-none p-0">
        {DAY_STEPS.map((s, i) => (
          <li key={s.title} className="relative grid grid-cols-[41px_minmax(0,1fr)] gap-[18px] pb-8 last:pb-0">
            {i < DAY_STEPS.length - 1 && <span aria-hidden className="absolute bottom-0 left-5 top-0 w-px bg-ink/50" />}
            <span className="relative flex size-[41px] items-center justify-center rounded-full border border-ink bg-bg font-[Georgia,serif] text-lg text-ink">{i + 1}</span>
            <div>
              <p className="num flex flex-wrap items-center gap-x-2 text-[12.5px] leading-5 text-ink-soft">
                <Mark who={s.who} />
                {s.by}
                {s.when && <span>· {s.when} UTC</span>}
              </p>
              <h3 className="mb-1 mt-0.5 text-[23px] leading-tight text-ink">{s.title}</h3>
              <p className="max-w-xl text-[15.5px] leading-relaxed text-ink-soft">{s.text}</p>
            </div>
          </li>
        ))}
      </ol>
      <figcaption className={caption}>
        <b className="text-ink">Figure 1.</b> What is set, and one day in order. Square: code. Circle: a model. Every coin runs the same day on its own.
      </figcaption>
    </figure>
  )
}

const usd = (n: number) => `$${n.toLocaleString('en-US')}`
const signed = (n: number) => `${n > 0 ? '+' : '−'}${Math.abs(n).toFixed(2)}%`
/** The flow axis runs from −2% to +2% of equity. */
const at = (pct: number) => `${((pct + 2) / 4) * 100}%`

function Dots({ n, color }: { n: number; color?: string }) {
  return (
    <span aria-hidden className="flex max-w-[330px] flex-wrap gap-[5px]">
      {Array.from({ length: n }, (_, i) => (
        <i key={i} className="size-3 rounded-full border" style={{ borderColor: color ?? '#5c564e', background: color ?? 'transparent' }} />
      ))}
    </span>
  )
}

function Row({ label, n, color, note }: { label: string; n: number; color?: string; note?: string }) {
  return (
    <div className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-1.5 border-t border-hair py-2.5 sm:grid-cols-[230px_minmax(0,1fr)_auto]">
      <dt className="text-[15px] leading-snug text-ink">{label}</dt>
      <dd className="num order-2 m-0 text-right text-[13px] text-ink sm:order-3">{n}{note ? ` · ${note}` : ''}</dd>
      <dd className="order-3 col-span-2 m-0 sm:order-2 sm:col-span-1"><Dots n={n} color={color} /></dd>
    </div>
  )
}

/** Figure 2: one day, from 38 expectations to one verdict. */
export function OneDay() {
  const head = 'mb-2 text-[21px] leading-tight text-ink'
  return (
    <figure className="m-0 max-w-3xl" id="figure-2">
      <h3 className={head}>What 38 people expected for tomorrow</h3>
      <dl className="m-0">{ONE_DAY.expected.map(([label, n]) => <Row key={label} label={label} n={n} />)}</dl>
      <h3 className={`${head} mt-9`}>What they did</h3>
      <dl className="m-0">
        {ONE_DAY.did.map((d) => (
          <Row key={d.label} label={d.label} n={d.n} color={d.by === 'none' ? undefined : HUE[d.by]} note={d.usd === null ? undefined : usd(d.usd)} />
        ))}
      </dl>
      <h3 className={`${head} mt-9`}>What the crowd became</h3>
      <p className="mb-5 text-[15px] text-ink-soft">Net flow as a share of the crowd’s money. Inside the shaded band the verdict is neutral.</p>
      <div role="img" aria-label={ONE_DAY.flow.map((f) => `${f.label}: net flow ${signed(f.pct)}, ${f.verdict}`).join('. ')}>
        {ONE_DAY.flow.map((f) => (
          <div key={f.label} className="mb-4">
            <p className="mb-1.5 flex justify-between gap-4 text-[15px] text-ink">
              <span>{f.label}</span>
              <span className="num text-[13px]">{signed(f.pct)} · {f.verdict}</span>
            </p>
            <div className="relative h-6">
              <span className="absolute inset-y-0 bg-ink/10" style={{ left: at(-1), width: '50%' }} />
              <span className="absolute inset-y-0 w-px bg-ink" style={{ left: '50%' }} />
              <span
                className="absolute inset-y-1.5"
                style={{ left: at(Math.min(f.pct, 0)), width: `max(3px, ${(Math.abs(f.pct) / 4) * 100}%)`, background: HUE[f.by] }}
              />
            </div>
          </div>
        ))}
        <div className="num relative h-5 text-[12px] text-ink-soft">
          {[-1, 0, 1].map((v) => (
            <span key={v} className="absolute -translate-x-1/2" style={{ left: at(v) }}>{v === 0 ? '0' : `${v > 0 ? '+' : '−'}1%`}</span>
          ))}
        </div>
      </div>
      <figcaption className={caption}>
        <b className="text-ink">Figure 2.</b> The Bitcoin crowd on {ONE_DAY.date}, a live day, from KZAI’s public record. Most expected a fall and almost nobody acted on it. Three stop-loss orders made the day bearish.
      </figcaption>
    </figure>
  )
}
