import type { Person } from '../../lib/api'

/**
 * Three pictures of what the simulation is made of: three worlds and the day
 * where they meet, the layers of one person, and how money climbs from a wallet
 * to a verdict. Flat fills on the panel, like the rest of the site's pottery.
 */

const INK = '#17120e'
const INK_DIM = '#4a4038'
const INK_FAINT = '#6b5f53'
const PANEL = '#f7f0e2'
const BONE = '#f2e9d8'
const TERRACOTTA = '#c2552b'
const DEEP = '#a8441f'
const SEA = '#23465a'
const SAFFRON = '#e8a93b'
const OLIVE = '#6e7238'

const DISPLAY = "'Fraunces Variable', Georgia, serif"
const SANS = "'Inter Variable', system-ui, sans-serif"
const MONO = "'IBM Plex Mono', ui-monospace, monospace"

function mix(from: string, to: string, t: number): string {
  const channel = (hex: string, i: number) => parseInt(hex.slice(1 + i * 2, 3 + i * 2), 16)
  const parts = [0, 1, 2].map((i) => Math.round(channel(from, i) * (1 - t) + channel(to, i) * t))
  return `#${parts.map((v) => v.toString(16).padStart(2, '0')).join('')}`
}

function Head({ x, y, s = 1, fill = INK }: { x: number; y: number; s?: number; fill?: string }) {
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`} fill={fill}>
      <circle cx="0" cy="-9" r="7" />
      <path d="M-12 12 a12 12 0 0 1 24 0 z" />
    </g>
  )
}

function Legend({ items }: { items: { color: string; name: string; text: string }[] }) {
  return (
    <ul className="flex flex-col gap-5">
      {items.map((item) => (
        <li key={item.name} className="flex items-start gap-3.5">
          <span aria-hidden className="mt-2 size-3 shrink-0 rounded-full" style={{ background: item.color }} />
          <span>
            <span className="block text-[22px] leading-tight text-ink" style={{ fontFamily: DISPLAY }}>
              {item.name}
            </span>
            <span className="mt-1 block text-[15px] leading-relaxed text-ink-dim">{item.text}</span>
          </span>
        </li>
      ))}
    </ul>
  )
}

/** People, the market and money, and the one day where all three overlap. */
export function ThreeWorlds() {
  const R = 170
  const worlds = [
    { x: 320, y: 190, color: TERRACOTTA, fill: 0.2 },
    { x: 222, y: 355, color: SEA, fill: 0.17 },
    { x: 418, y: 355, color: SAFFRON, fill: 0.34 },
  ]
  const word = (x: number, y: number, s: string) => (
    <text x={x} y={y} textAnchor="middle" fontFamily={SANS} fontSize="20" fontWeight="600" fill={INK}>
      {s}
    </text>
  )
  const name = (x: number, y: number, s: string) => (
    <text x={x} y={y} textAnchor="middle" fontFamily={DISPLAY} fontSize="32" fill={INK}>
      {s}
    </text>
  )

  return (
    <figure className="grid items-center gap-8 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)] lg:gap-14">
      <svg
        viewBox="30 0 580 545"
        role="img"
        aria-label="People, the market and money are three overlapping circles. People and the market overlap in what they read, people and money in the orders they place, the market and money in fills at the close. Where all three overlap is one day."
        className="mx-auto h-auto w-full max-w-[640px]"
      >
        {worlds.map((w) => (
          <g key={w.color}>
            <circle cx={w.x} cy={w.y} r={R + 10} fill="none" stroke={w.color} strokeWidth="3.5" strokeLinecap="round" strokeDasharray="0.1 11" />
            <circle cx={w.x} cy={w.y} r={R} fill={w.color} fillOpacity={w.fill} stroke={w.color} strokeWidth="2.5" />
          </g>
        ))}

        {name(320, 82, 'People')}
        <Head x={268} y={132} s={0.9} fill={DEEP} />
        <Head x={320} y={122} s={1.2} fill={DEEP} />
        <Head x={372} y={132} s={0.9} fill={DEEP} />

        <g transform="translate(142 374)">
          <circle r="19" fill={SEA} />
          <circle r="13" fill="none" stroke={BONE} strokeWidth="1.8" opacity="0.6" />
        </g>
        <g transform="translate(186 374)" fill={SEA}>
          <rect x="-16" y="-18" width="32" height="36" rx="3" />
          <rect x="-11" y="-13" width="22" height="4" rx="1.5" fill={BONE} />
          <rect x="-11" y="-5" width="22" height="2.6" rx="1.3" fill={BONE} opacity="0.75" />
          <rect x="-11" y="1" width="22" height="2.6" rx="1.3" fill={BONE} opacity="0.75" />
          <rect x="-11" y="7" width="14" height="2.6" rx="1.3" fill={BONE} opacity="0.75" />
        </g>
        {name(162, 432, 'Market')}

        <g transform="translate(478 372)" fill={mix(SAFFRON, INK, 0.28)}>
          {[-16, -6, 4, 14].map((y) => (
            <rect key={y} x="-24" y={y} width="48" height="5.5" rx="2.75" />
          ))}
        </g>
        {name(478, 432, 'Money')}

        {word(228, 258, 'reads')}
        {word(412, 258, 'orders')}
        {word(320, 402, 'fills at')}
        {word(320, 426, 'the close')}

        <circle cx="320" cy="302" r="47" fill={INK} />
        <text x="320" y="298" textAnchor="middle" fontFamily={MONO} fontSize="17" fontWeight="600" letterSpacing="2" fill={BONE}>
          ONE
        </text>
        <text x="320" y="320" textAnchor="middle" fontFamily={MONO} fontSize="17" fontWeight="600" letterSpacing="2" fill={BONE}>
          DAY
        </text>
      </svg>
      <figcaption>
        <Legend
          items={[
            { color: TERRACOTTA, name: 'People', text: 'Who they are and what they say.' },
            { color: SEA, name: 'Market', text: 'The coin and the day’s paper.' },
            { color: SAFFRON, name: 'Money', text: 'Wallets, the ledger, the verdict.' },
          ]}
        />
      </figcaption>
    </figure>
  )
}

/** One person: six rings from shared rules to their own voice, and what they hold. */
export function PersonLayers({ people }: { people?: Pick<Person, 'archetype' | 'subtype'>[] }) {
  const kinds = people ? new Set(people.map((p) => p.archetype)).size : 0
  const subKinds = people ? new Set(people.flatMap((p) => (p.subtype ? [p.subtype] : []))).size : 0
  const C = 320
  const rings = [
    { r: 312, t: 0.1, label: 'Shared rules' },
    { r: 268, t: 0.2, label: kinds ? `Temperament · ${kinds} kinds` : 'Temperament' },
    { r: 224, t: 0.33, label: subKinds ? `Sub-type · ${subKinds} kinds` : 'Sub-type' },
    { r: 180, t: 0.5, label: 'My card' },
    { r: 136, t: 0.72, label: 'My beliefs' },
    { r: 92, t: 0.95, label: 'My voice' },
  ]

  return (
    <figure className="grid items-center gap-8 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)] lg:gap-14">
      <svg
        viewBox="0 0 640 640"
        role="img"
        aria-label="A person is six rings: shared rules on the outside, then temperament, sub-type, their own card, their beliefs, and their voice at the center."
        className="mx-auto h-auto w-full max-w-[600px]"
      >
        {rings.map((ring) => (
          <circle key={ring.r} cx={C} cy={C} r={ring.r} fill={mix(PANEL, DEEP, ring.t)} stroke={PANEL} strokeWidth="2.5" />
        ))}
        {rings.map((ring, i) => {
          const r = ring.r - 28
          const span = i === rings.length - 1 ? 82 : 66
          const a = (span * Math.PI) / 180
          const d = `M${C - r * Math.sin(a)} ${C - r * Math.cos(a)} A${r} ${r} 0 0 1 ${C + r * Math.sin(a)} ${C - r * Math.cos(a)}`
          return (
            <g key={ring.r}>
              <path id={`person-ring-${i}`} d={d} fill="none" />
              <text
                fontFamily={MONO}
                fontSize={i === rings.length - 1 ? 17 : 18}
                fontWeight="600"
                letterSpacing="1.4"
                textAnchor="middle"
                fill={ring.t >= 0.6 ? BONE : INK}
              >
                <textPath href={`#person-ring-${i}`} startOffset="50%">
                  {ring.label.toUpperCase()}
                </textPath>
              </text>
            </g>
          )
        })}
        <Head x={C} y={C + 18} s={1.75} fill={BONE} />
      </svg>
      <figcaption>
        <p className="mb-6 text-[15px] leading-relaxed text-ink-dim">Shared on the outside, personal at the center. Each one also holds:</p>
        <Legend
          items={[
            { color: SAFFRON, name: 'A wallet', text: 'Cash, coins and their own P&L.' },
            { color: TERRACOTTA, name: 'Reflexes', text: 'Stops, targets and regular buys they set themselves.' },
            { color: SEA, name: 'Tools', text: 'Read the paper, search the web, check their own history.' },
            { color: OLIVE, name: 'Memory', text: 'Their trades and the beliefs they drew from them.' },
          ]}
        />
      </figcaption>
    </figure>
  )
}

const MONEY_LAYERS = [
  { name: 'Verdict', text: 'neutral unless net flow passes 1%' },
  { name: 'Book and payoff', text: 'the market maker, who is forced at a shock' },
  { name: 'Flows', text: 'net, gross, herding' },
  { name: 'Ledger', text: 'fills at the close, fee, money conserved' },
  { name: 'Limits', text: 'max buy, max sell' },
  { name: 'Reflexes', text: 'stop, target, band, regular buys' },
  { name: 'Wallet', text: 'cash, coins, entry, P&L' },
]

function Plate({ cx, y, hw, depth, top, tone }: { cx: number; y: number; hw: number; depth: number; top: string; tone: number }) {
  const hh = hw * 0.26
  const left = `M${cx - hw} ${y} L${cx} ${y + hh} L${cx} ${y + hh + depth} L${cx - hw} ${y + depth} Z`
  const right = `M${cx + hw} ${y} L${cx} ${y + hh} L${cx} ${y + hh + depth} L${cx + hw} ${y + depth} Z`
  const face = `M${cx} ${y - hh} L${cx + hw} ${y} L${cx} ${y + hh} L${cx - hw} ${y} Z`
  return (
    <g>
      <path d={left} fill={mix(top, INK, 0.42)} />
      <path d={right} fill={mix(top, INK, 0.24)} />
      <path d={face} fill={mix(PANEL, top, tone)} stroke={PANEL} strokeWidth="1.5" />
    </g>
  )
}

function Stack({ compact }: { compact: boolean }) {
  const g = compact
    ? { w: 460, h: 490, cx: 128, top: 36, step: 66, depth: 11, base: 34, grow: 13.5, labelX: 278 }
    : { w: 860, h: 610, cx: 276, top: 66, step: 76, depth: 14, base: 58, grow: 28, labelX: 556 }
  const plates = MONEY_LAYERS.map((layer, i) => ({
    ...layer,
    y: g.top + i * g.step,
    hw: g.base + i * g.grow,
    top: i === 0 ? DEEP : SAFFRON,
    tone: i === 0 ? 1 : 1 - (i - 1) * 0.08,
  }))
  return (
    <svg
      viewBox={`0 0 ${g.w} ${g.h}`}
      role="img"
      aria-label="Money stacks from each person's wallet, reflexes, limits and ledger, up to the crowd's flows, the market maker's book and payoff, and one verdict."
      className={compact ? 'mx-auto h-auto w-full sm:hidden' : 'mx-auto hidden h-auto w-full max-w-[900px] sm:block'}
    >
      {[...plates].reverse().map((p) => (
        <Plate key={p.name} cx={g.cx} y={p.y} hw={p.hw} depth={g.depth} top={p.top} tone={p.tone} />
      ))}
      {plates.map((p) => (
        <g key={p.name}>
          <path d={`M${g.cx + p.hw + 9} ${p.y} H${g.labelX - 12}`} stroke={INK_FAINT} strokeWidth="1" strokeDasharray="2 5" />
          {compact ? (
            <text x={g.labelX} y={p.y + 7} fontFamily={DISPLAY} fontSize="21" fill={INK}>
              {p.name === 'Book and payoff' ? 'Book, payoff' : p.name}
            </text>
          ) : (
            <>
              <text x={g.labelX} y={p.y - 2} fontFamily={DISPLAY} fontSize="24" fill={INK}>
                {p.name}
              </text>
              <text x={g.labelX} y={p.y + 21} fontFamily={SANS} fontSize="15" fill={INK_DIM}>
                {p.text}
              </text>
            </>
          )}
        </g>
      ))}
      {!compact && (
        <>
          {[
            { from: plates[0].y - 26, to: plates[2].y + 34, label: 'THE CROWD' },
            { from: plates[3].y - 30, to: plates[6].y + 72, label: 'EACH PERSON' },
          ].map((b) => (
            <g key={b.label}>
              <path d={`M42 ${b.from} H30 V${b.to} H42`} fill="none" stroke={INK_FAINT} strokeWidth="1.5" />
              <text
                transform={`translate(18 ${(b.from + b.to) / 2}) rotate(-90)`}
                textAnchor="middle"
                fontFamily={MONO}
                fontSize="13"
                letterSpacing="1.6"
                fill={INK_DIM}
              >
                {b.label}
              </text>
            </g>
          ))}
        </>
      )}
    </svg>
  )
}

/** Money climbing from one wallet to the crowd's one verdict. */
export function MoneyStack() {
  return (
    <figure>
      <Stack compact={false} />
      <Stack compact />
      <ul className="mt-6 flex flex-col gap-2.5 border-t border-line/60 pt-5 sm:hidden">
        {MONEY_LAYERS.map((layer) => (
          <li key={layer.name} className="text-[14px] leading-snug text-ink-dim">
            <span className="font-semibold text-ink">{layer.name}:</span> {layer.text}
          </li>
        ))}
      </ul>
      <figcaption className="num mt-5 text-center text-xs text-ink-faint">Read it from the bottom. The ledger does the sums; no model votes.</figcaption>
    </figure>
  )
}
