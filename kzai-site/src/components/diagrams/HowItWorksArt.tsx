/**
 * The illustrations of /how-it-works, drawn after the kzai-finance README's
 * diagrams in the site's own palette: the three worlds, one day as a ring,
 * a person's prompt layers and the feed. Each is one SVG with an aria-label
 * that says what it shows; the words a reader needs are also in the text
 * beside it.
 */
import { DAY_STEPS, DOMAIN_HEX, PERSON_LAYERS } from '../../data/howItWorks'

const MONO = 'IBM Plex Mono, ui-monospace, monospace'
const SANS = "'Mona Sans Variable', 'Mona Sans', system-ui, sans-serif"
const SERIF = "'Oswald Variable', Oswald, sans-serif"
const INK = '#111111'
const DIM = '#3d3933'
const BONE = '#f2e9d8'
const PANEL = '#faf8f3'

const r1 = (n: number) => Math.round(n * 10) / 10
const polar = (cx: number, cy: number, r: number, deg: number) => {
  const a = (deg * Math.PI) / 180
  return [r1(cx + r * Math.cos(a)), r1(cy + r * Math.sin(a))] as const
}
const anchorFor = (deg: number) => {
  const c = Math.cos((deg * Math.PI) / 180)
  return Math.abs(c) < 0.3 ? 'middle' : c > 0 ? 'start' : 'end'
}

/* ---------- three worlds ---------- */

export function WorldsVenn() {
  const t = (x: number, y: number, text: string, size: number, opts: { weight?: number; fill?: string; family?: string; spacing?: string } = {}) => (
    <text x={x} y={y} textAnchor="middle" fontFamily={opts.family ?? MONO} fontSize={size} fontWeight={opts.weight ?? 500} letterSpacing={opts.spacing ?? '0.08em'} fill={opts.fill ?? INK}>
      {text}
    </text>
  )
  return (
    <svg viewBox="0 0 560 470" className="mx-auto block w-full max-w-[560px]" role="img" aria-label="People, the market and money overlap. People read the market, people place orders with money, and orders fill at the close. Where all three meet is one day.">
      <circle cx={280} cy={160} r={140} fill={DOMAIN_HEX.people} fillOpacity={0.13} stroke={DOMAIN_HEX.people} strokeWidth={2} />
      <circle cx={205} cy={295} r={140} fill={DOMAIN_HEX.market} fillOpacity={0.12} stroke={DOMAIN_HEX.market} strokeWidth={2} />
      <circle cx={355} cy={295} r={140} fill={DOMAIN_HEX.money} fillOpacity={0.14} stroke={DOMAIN_HEX.money} strokeWidth={2} />
      <circle cx={280} cy={252} r={40} fill={DOMAIN_HEX.day} />
      {t(280, 247, 'ONE', 13, { weight: 600 })}
      {t(280, 264, 'DAY', 13, { weight: 600 })}
      {t(280, 62, 'PEOPLE', 18, { weight: 600, fill: '#a8441f' })}
      {t(280, 82, 'who they are · what they say', 12, { weight: 400, fill: DIM, spacing: '0' })}
      {t(140, 318, 'MARKET', 18, { weight: 600, fill: DOMAIN_HEX.market })}
      {t(140, 338, 'any coin', 12, { weight: 400, fill: DIM, spacing: '0' })}
      {t(140, 354, 'the day’s paper', 12, { weight: 400, fill: DIM, spacing: '0' })}
      {t(420, 318, 'MONEY', 18, { weight: 600, fill: DOMAIN_HEX.money })}
      {t(420, 338, 'wallets · ledger', 12, { weight: 400, fill: DIM, spacing: '0' })}
      {t(420, 354, 'verdict', 12, { weight: 400, fill: DIM, spacing: '0' })}
      {t(207, 212, 'reads', 15, { weight: 600, family: SANS, spacing: '0' })}
      {t(353, 212, 'orders', 15, { weight: 600, family: SANS, spacing: '0' })}
      {t(280, 402, 'fills at the close', 15, { weight: 600, family: SANS, spacing: '0' })}
    </svg>
  )
}

/* ---------- one day as a ring ---------- */

export function DayRing({ coin = 'BTC' }: { coin?: string }) {
  const cx = 290
  const cy = 250
  const ro = 178
  const ri = 138
  const step = 360 / DAY_STEPS.length
  return (
    <svg viewBox="0 0 580 500" className="mx-auto block w-full max-w-[580px]" role="img" aria-label={`One day as a ring: ${DAY_STEPS.map((s, i) => `${i + 1} ${s.label}`).join(', ')}. Tomorrow starts from what was stored.`}>
      {DAY_STEPS.map((s, i) => {
        const a0 = -90 + i * step + 1.6
        const a1 = -90 + (i + 1) * step - 1.6
        const [x0, y0] = polar(cx, cy, ro, a0)
        const [x1, y1] = polar(cx, cy, ro, a1)
        const [x2, y2] = polar(cx, cy, ri, a1)
        const [x3, y3] = polar(cx, cy, ri, a0)
        const mid = -90 + i * step + step / 2
        const [nx, ny] = polar(cx, cy, 158, mid)
        const [lx, ly] = polar(cx, cy, 204, mid)
        const light = s.domain === 'society' || s.domain === 'day'
        return (
          <g key={s.label}>
            <path d={`M ${x0} ${y0} A ${ro} ${ro} 0 0 1 ${x1} ${y1} L ${x2} ${y2} A ${ri} ${ri} 0 0 0 ${x3} ${y3} Z`} fill={DOMAIN_HEX[s.domain]} />
            <text x={nx} y={ny + 4} textAnchor="middle" fontFamily={MONO} fontSize={12} fontWeight={600} fill={light ? INK : BONE}>
              {i + 1}
            </text>
            <text x={lx} y={ly + 5} textAnchor={anchorFor(mid)} fontFamily={SANS} fontSize={14} fontWeight={600} fill={INK}>
              {s.label}
            </text>
          </g>
        )
      })}
      <circle cx={cx} cy={cy} r={34} fill="none" stroke={DOMAIN_HEX.day} strokeWidth={3} />
      <text x={cx} y={cy + 5} textAnchor="middle" fontFamily={SERIF} fontSize={15} fontWeight={600} fill={INK}>
        {coin}
      </text>
      <text x={cx} y={cy + 62} textAnchor="middle" fontFamily={MONO} fontSize={11.5} fill={DIM}>
        after the 00:00 UTC close
      </text>
      <text x={cx} y={cy + 80} textAnchor="middle" fontFamily={MONO} fontSize={11.5} fill={DIM}>
        tomorrow reads today
      </text>
    </svg>
  )
}

/* ---------- a person's prompt layers ---------- */

const LAYER_FILL = ['#ede2cd', '#e5d2b4', '#dcbd97', '#d39a72', '#c97a52', '#c2552b']

export function PersonLayers() {
  const cx = 220
  const cy = 220
  const radii = [205, 172, 139, 106, 73]
  return (
    <svg viewBox="0 0 440 440" className="mx-auto block w-full max-w-[440px]" role="img" aria-label={`A person is six prompt layers, from the outside in: ${PERSON_LAYERS.join(', ')}. Shared on the outside, personal at the centre.`}>
      {radii.map((r, i) => (
        <g key={r}>
          <circle cx={cx} cy={cy} r={r} fill={LAYER_FILL[i]} stroke={BONE} strokeWidth={2} />
          <text x={cx} y={cy - r + 21} textAnchor="middle" fontFamily={MONO} fontSize={11.5} fontWeight={600} letterSpacing={1} fill={i < 4 ? INK : BONE}>
            {PERSON_LAYERS[i].toUpperCase()}
          </text>
        </g>
      ))}
      <circle cx={cx} cy={cy} r={44} fill={LAYER_FILL[5]} stroke={BONE} strokeWidth={2} />
      <text x={cx} y={cy - 8} textAnchor="middle" fontFamily={MONO} fontSize={11.5} fontWeight={600} letterSpacing={1} fill={BONE}>
        {PERSON_LAYERS[5].toUpperCase()}
      </text>
      <circle cx={cx} cy={cy + 9} r={6} fill={BONE} />
      <path d={`M ${cx - 11} ${cy + 28} Q ${cx} ${cy + 13} ${cx + 11} ${cy + 28} Z`} fill={BONE} />
    </svg>
  )
}

/* ---------- the feed ---------- */

const GROUPS: { name: string; hex: string; from: number; to: number }[] = [
  { name: 'cautious-circle', hex: DOMAIN_HEX.market, from: 200, to: 268 },
  { name: 'fomo-chat', hex: DOMAIN_HEX.day, from: 290, to: 358 },
  { name: 'chart-room', hex: DOMAIN_HEX.people, from: 20, to: 88 },
  { name: 'macro-desk', hex: DOMAIN_HEX.money, from: 110, to: 178 },
]
// Which friends DM each other (seat indices on the outer ring).
const DMS: [number, number][] = [
  [1, 2],
  [5, 6],
  [9, 10],
  [13, 14],
]

export function FeedNetwork() {
  const cx = 280
  const cy = 232
  const R = 190
  const seatAngles = GROUPS.flatMap((g) => [0, 1, 2, 3].map((k) => g.from + ((g.to - g.from) * (k + 0.5)) / 4))
  const outer = seatAngles.map((a) => polar(cx, cy, R, a))
  const moverAngles = [0, 1, 2, 3, 4, 5].map((k) => -45 + k * 60)
  const inner = moverAngles.map((a) => polar(cx, cy, 96, a))
  // Each early mover posts to the three followers nearest them on the ring.
  const gap = (a: number, b: number) => Math.abs(((((a - b) % 360) + 540) % 360) - 180)
  const posts = moverAngles.map((m, i) => [i, seatAngles.map((a, j) => [gap(a, m), j] as const).sort((x, y) => x[0] - y[0]).slice(0, 3).map(([, j]) => j)] as const)
  return (
    <svg viewBox="0 0 560 470" className="mx-auto block w-full max-w-[560px]" role="img" aria-label="The feed: the early movers in the middle post to the people who follow them, friends send each other direct messages, and four groups talk in the evening. Words change no wallet.">
      {GROUPS.map((g) => {
        const [x0, y0] = polar(cx, cy, R, g.from)
        const [x1, y1] = polar(cx, cy, R, g.to)
        const mid = (g.from + g.to) / 2
        const [lx, ly] = polar(cx, cy, R + 36, mid)
        return (
          <g key={g.name}>
            <path d={`M ${x0} ${y0} A ${R} ${R} 0 0 1 ${x1} ${y1}`} fill="none" stroke={g.hex} strokeOpacity={0.22} strokeWidth={34} strokeLinecap="round" />
            <text x={lx} y={ly + 4} textAnchor={anchorFor(mid)} fontFamily={MONO} fontSize={12} fill={DIM}>
              {g.name}
            </text>
          </g>
        )
      })}
      {posts.flatMap(([i, targets]) =>
        targets.map((t) => (
          <line key={`${i}-${t}`} x1={inner[i][0]} y1={inner[i][1]} x2={outer[t][0]} y2={outer[t][1]} stroke={INK} strokeOpacity={0.45} strokeWidth={1.2} />
        )),
      )}
      {DMS.map(([a, b]) => {
        const [x0, y0] = outer[a]
        const [x1, y1] = outer[b]
        const qx = r1(cx + (x0 + x1 - 2 * cx) * 0.42)
        const qy = r1(cy + (y0 + y1 - 2 * cy) * 0.42)
        return <path key={`${a}-${b}`} d={`M ${x0} ${y0} Q ${qx} ${qy} ${x1} ${y1}`} fill="none" stroke="#a8441f" strokeWidth={2} strokeDasharray="5 4" />
      })}
      {outer.map(([x, y], i) => (
        <circle key={i} cx={x} cy={y} r={8} fill={PANEL} stroke={INK} strokeWidth={1.6} />
      ))}
      {inner.map(([x, y], i) => (
        <circle key={i} cx={x} cy={y} r={12} fill={DOMAIN_HEX.people} />
      ))}
      <text x={cx} y={cy - 2} textAnchor="middle" fontFamily={MONO} fontSize={12.5} fontWeight={600} letterSpacing={1} fill={INK}>
        ROUND A
      </text>
      <text x={cx} y={cy + 15} textAnchor="middle" fontFamily={MONO} fontSize={11} fill={DIM}>
        moves first
      </text>
    </svg>
  )
}
