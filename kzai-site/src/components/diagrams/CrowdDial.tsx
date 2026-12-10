import { useId, useMemo } from 'react'
import { useReducedMotion } from 'motion/react'
import type { CrowdDay, Message, Person, PersonDay } from '../../lib/api'
import { ARCHETYPES, archetypeHex, archetypeLabel } from '../../data/personalities'
import { usd } from '../../lib/format'

/**
 * The home page's crowd dial (brand v2, the motion study on the design canvas,
 * fed by the stored day). Six clusters, one glyph per temperament, sized by the
 * money each person holds. The day replays as a 10 s loop: round A posts run to
 * the feed, round B messages run between people, evening talk runs to the
 * groups, then the people who traded get a ring and the word.
 *
 * Every shape is an API value. With no people the dial is empty and says so;
 * with no messages there are no lines. Reduced motion shows the whole day still.
 */

const W = 560
const H = 560
const CX = 280
const CY = 262
const LOOP = 10
const MONO = 'IBM Plex Mono, monospace'
const INK = '#111111'
const HAIR = 'rgba(17,17,17,0.16)'
const DIM = 'rgba(17,17,17,0.55)'
const BG = '#F4F1EA'
const SEA = '#23465A'
/** One cluster bearing per temperament, in ARCHETYPES order. */
const BEARINGS = [-2.45, -1.35, -0.3, 0.78, 1.78, 2.72, -1.9, 0.3]
const GOLDEN = 2.399963

export type Glyph = 'dot' | 'square' | 'tri' | 'diamond' | 'ring'
/** One glyph per temperament, so the dial still reads in one ink. */
export const GLYPH: Record<string, Glyph> = {
  cautious_investor: 'dot',
  fomo_trader: 'dot',
  methodical_investor: 'square',
  speculator: 'tri',
  panic_seller: 'diamond',
  whale_accumulator: 'ring',
}

/** The day's clock, as the canvas showed it: four phases of one loop. */
const PHASES = [
  { at: 0, until: 0.3, label: '08:00 · ROUND A · posts' },
  { at: 0.3, until: 0.58, label: '13:00 · ROUND B · messages' },
  { at: 0.58, until: 0.8, label: '19:00 · EVENING · groups' },
  { at: 0.8, until: 1, label: '' },
]
const ROUND_START: Record<Message['round'], number> = { A: 0.4, B: 3.2, evening: 6.0 }
const ROUND_SPAN: Record<Message['round'], number> = { A: 2.2, B: 2.4, evening: 1.7 }
const CLOSE_AT = 0.8

const f = (v: number) => v.toFixed(1)

export function GlyphMark({ shape, x, y, r, color, bg = BG }: { shape: Glyph; x: number; y: number; r: number; color: string; bg?: string }) {
  if (shape === 'ring') return <circle cx={f(x)} cy={f(y)} r={f(r * 0.85)} fill={bg} stroke={color} strokeWidth={1.4} />
  if (shape === 'square') {
    const s = r * 1.6
    return <rect x={f(x - s / 2)} y={f(y - s / 2)} width={f(s)} height={f(s)} fill={color} />
  }
  if (shape === 'tri') {
    const s = r * 1.25
    return <path d={`M${f(x)},${f(y - s)} L${f(x + s * 0.95)},${f(y + s * 0.7)} L${f(x - s * 0.95)},${f(y + s * 0.7)}Z`} fill={color} />
  }
  if (shape === 'diamond') {
    const s = r * 1.25
    return <path d={`M${f(x)},${f(y - s)} L${f(x + s)},${f(y)} L${f(x)},${f(y + s)} L${f(x - s)},${f(y)}Z`} fill={color} />
  }
  return <circle cx={f(x)} cy={f(y)} r={f(r)} fill={color} />
}

/** A small glyph for lists and legends. */
export function GlyphIcon({ archetype, size = 14 }: { archetype: string; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="-8 -8 16 16" aria-hidden className="shrink-0">
      <GlyphMark shape={GLYPH[archetype] ?? 'dot'} x={0} y={0} r={5} color={archetypeHex(archetype)} />
    </svg>
  )
}

type Dot = {
  code: string
  archetype: string
  x: number
  y: number
  r: number
  asleep: boolean
  action: 'BUY' | 'SELL' | null
  equity: number | null
}

function hash(s: string): number {
  let h = 0
  for (let i = 0; i < s.length; i += 1) h = (h * 31 + s.charCodeAt(i)) | 0
  return Math.abs(h)
}

function layout(people: Person[], rows: Map<string, PersonDay>): Dot[] {
  const total = people.reduce((s, p) => s + (p.equity_usd ?? 0), 0)
  const order: string[] = ARCHETYPES.map((a) => a.id)
  for (const p of people) if (!order.includes(p.archetype)) order.push(p.archetype)
  const dots: Dot[] = []
  order.forEach((arch, ai) => {
    const sized = people
      .filter((p) => p.archetype === arch)
      .map((p) => {
        const share = total > 0 && p.equity_usd !== null ? p.equity_usd / total : null
        return { p, r: share === null ? 5 : Math.min(13, Math.max(3.2, Math.sqrt(share) * 30)) }
      })
      .sort((a, b) => b.r - a.r)
    if (sized.length === 0) return
    const step = sized[0].r * 2 + 4
    const b = BEARINGS[ai % BEARINGS.length]
    const cx = CX + Math.cos(b) * 158
    const cy = CY + Math.sin(b) * 132
    sized.forEach(({ p, r }, i) => {
      const rad = step * Math.sqrt(i) * 0.8
      const a = i * GOLDEN + ai + hash(arch) * 0.0001
      const d = rows.get(p.code)
      const act = d?.action === 'BUY' || d?.action === 'SELL' ? d.action : null
      dots.push({ code: p.code, archetype: arch, x: cx + Math.cos(a) * rad, y: cy + Math.sin(a) * rad * 0.86, r, asleep: d?.asleep ?? false, action: act, equity: p.equity_usd })
    })
  })
  return dots
}

type Edge = { key: string; from: Dot; to: { x: number; y: number }; kind: Message['kind']; round: Message['round']; n: number }

export function CrowdDial({ people, day, focus = null }: { people?: Person[]; day?: CrowdDay; focus?: string | null }) {
  const reduced = useReducedMotion()
  const uid = useId().replace(/[^a-zA-Z0-9_-]/g, '')
  const anim = !reduced
  const rows = useMemo(() => new Map((day?.people ?? []).map((p) => [p.code, p])), [day])
  const dots = useMemo(() => layout(people ?? [], rows), [people, rows])
  const byCode = useMemo(() => new Map(dots.map((d) => [d.code, d])), [dots])
  const messages = useMemo(() => day?.messages ?? [], [day])
  const groups = useMemo(
    () => Array.from(new Set(messages.filter((m) => m.kind === 'group' && m.to).map((m) => m.to as string))).sort(),
    [messages],
  )
  const groupAt = (name: string) => {
    const i = groups.indexOf(name)
    const n = groups.length
    const span = Math.min(330, 110 * (n - 1))
    const x = n === 1 ? CX : CX - span / 2 + (span / (n - 1)) * i
    // a shallow arc along the bottom of the dial
    const y = 482 - Math.abs(x - CX) * 0.11
    return { x, y }
  }
  const edges = useMemo(() => {
    const m = new Map<string, Edge>()
    for (const msg of messages) {
      const from = byCode.get(msg.from)
      if (!from) continue
      let to: { x: number; y: number } | null = null
      if (msg.kind === 'post') to = { x: CX, y: CY }
      else if (msg.kind === 'dm') to = msg.to ? (byCode.get(msg.to) ?? null) : null
      else if (msg.kind === 'group' && msg.to) to = groupAt(msg.to)
      if (!to) continue
      const key = `${msg.from}|${msg.kind}|${msg.to ?? ''}|${msg.round}`
      const prev = m.get(key)
      if (prev) prev.n += 1
      else m.set(key, { key, from, to, kind: msg.kind, round: msg.round, n: 1 })
    }
    return Array.from(m.values())
    // groupAt depends only on groups
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [messages, byCode, groups])

  const dim = (arch: string) => focus !== null && arch !== focus
  const traders = dots.filter((d) => d.action !== null)
  const perRound: Record<string, number> = {}
  const startOf = (e: Edge) => {
    const k = perRound[e.round] ?? 0
    perRound[e.round] = k + 1
    const count = edges.filter((x) => x.round === e.round).length || 1
    return ROUND_START[e.round] + (k / count) * ROUND_SPAN[e.round]
  }
  const closeLabel = `21:00 · CLOSE · ${traders.length} traded`
  const kt = (v: number) => Math.min(Math.max(v, 0.001), 0.999).toFixed(3)

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="block h-auto w-full" role="img" aria-label={dots.length ? `The ${dots.length} people of the stored day: posts to the feed, messages between people, group talk in the evening, then ${traders.length} trades.` : 'No people stored yet.'}>
      {/* outer ring: 48 dots, slowly turning */}
      <g>
        {anim && <animateTransform attributeName="transform" type="rotate" from={`0 ${CX} ${CY}`} to={`360 ${CX} ${CY}`} dur="160s" repeatCount="indefinite" />}
        <circle cx={CX} cy={CY} r={252} fill="none" stroke={HAIR} />
        {Array.from({ length: 48 }, (_, i) => {
          const a = (i / 48) * Math.PI * 2
          return <circle key={i} cx={f(CX + 252 * Math.cos(a))} cy={f(CY + 252 * Math.sin(a))} r={i % 4 === 0 ? 1.6 : 0.9} fill={DIM} />
        })}
      </g>
      <circle cx={CX} cy={CY} r={214} fill="none" stroke={HAIR} strokeDasharray="1 5" />

      {/* lines, each lit in its round's turn, with a light running along it */}
      {edges.map((e, j) => {
        const p = e.from
        const mx = (p.x + e.to.x) / 2
        const my = (p.y + e.to.y) / 2
        const dx = e.to.x - p.x
        const dy = e.to.y - p.y
        const ln = Math.hypot(dx, dy) || 1
        const bend = (((j * 37) % 41) - 20) * (e.kind === 'dm' ? 1.6 : 1)
        const d = `M${f(p.x)},${f(p.y)} Q${f(mx - (dy / ln) * bend)},${f(my + (dx / ln) * bend)} ${f(e.to.x)},${f(e.to.y)}`
        const pid = `${uid}-e${j}`
        const col = e.kind === 'post' ? archetypeHex(p.archetype) : INK
        const dash = e.kind === 'dm' ? '3 3' : e.kind === 'group' ? '1 3' : undefined
        const st = startOf(e)
        const k0 = st / LOOP
        const k1 = (st + 0.9) / LOOP
        const k2 = (st + 2.6) / LOOP
        const faded = dim(p.archetype)
        return (
          <g key={e.key} opacity={faded ? 0.25 : 1}>
            <path id={pid} d={d} fill="none" stroke={col} strokeWidth={Math.min(2, 1 + (e.n - 1) * 0.3)} strokeDasharray={dash} opacity={anim ? 0.12 : 0.4}>
              {anim && <animate attributeName="opacity" dur={`${LOOP}s`} repeatCount="indefinite" values="0.12;0.12;0.7;0.22;0.12" keyTimes={`0;${kt(k0)};${kt(k1)};${kt(Math.max(k2, k1 + 0.01))};1`} />}
              <title>{`${p.code} → ${e.kind === 'post' ? 'the feed' : e.kind === 'dm' ? 'a person' : 'a group'} · round ${e.round}${e.n > 1 ? ` · ${e.n} messages` : ''}`}</title>
            </path>
            {anim && !faded && (
              <circle r={2.4} fill={INK} opacity={0}>
                <animateMotion dur={`${LOOP}s`} repeatCount="indefinite" calcMode="linear" keyPoints="0;0;1;1" keyTimes={`0;${kt(k0)};${kt(k1)};1`}>
                  <mpath href={`#${pid}`} />
                </animateMotion>
                <animate attributeName="opacity" dur={`${LOOP}s`} repeatCount="indefinite" values="0;0;1;0;0" keyTimes={`0;${kt(k0)};${kt((k0 + k1) / 2)};${kt(k1)};1`} />
              </circle>
            )}
          </g>
        )
      })}

      {/* the feed, breathing as round A arrives */}
      {anim && (
        <circle cx={CX} cy={CY} r={9} fill="none" stroke={SEA} strokeWidth={1}>
          <animate attributeName="r" dur={`${LOOP}s`} repeatCount="indefinite" values="9;9;22;9;9" keyTimes="0;0.06;0.2;0.32;1" />
          <animate attributeName="opacity" dur={`${LOOP}s`} repeatCount="indefinite" values="1;1;0.15;1;1" keyTimes="0;0.06;0.2;0.32;1" />
        </circle>
      )}
      <circle cx={CX} cy={CY} r={3.5} fill={INK} />
      <text x={CX} y={CY + 34} textAnchor="middle" fontFamily={MONO} fontSize={10} fill={DIM}>
        the feed
      </text>
      {groups.map((name) => {
        const p = groupAt(name)
        return (
          <g key={name}>
            <circle cx={f(p.x)} cy={f(p.y)} r={6} fill={BG} stroke={DIM} strokeDasharray="2 2" />
            <text x={f(p.x)} y={f(p.y + 19)} textAnchor="middle" fontFamily={MONO} fontSize={9} fill={DIM}>
              {name}
            </text>
          </g>
        )
      })}

      {/* people */}
      {dots.map((d) => (
        <g key={d.code} opacity={dim(d.archetype) ? 0.15 : d.asleep ? 0.28 : 1}>
          <GlyphMark shape={GLYPH[d.archetype] ?? 'dot'} x={d.x} y={d.y} r={d.r} color={archetypeHex(d.archetype)} />
          <title>{`${d.code} · ${archetypeLabel(d.archetype)}${d.equity !== null ? ` · ${usd(d.equity)}` : ''}${d.asleep ? ' · asleep' : ''}${d.action ? ` · ${d.action === 'BUY' ? 'bought' : 'sold'}` : ''}`}</title>
        </g>
      ))}

      {/* at the close, the people who traded get a ring and the word */}
      {traders.map((d) => {
        const word = d.action === 'BUY' ? 'bought' : 'sold'
        const ring = (
          <>
            <circle cx={f(d.x)} cy={f(d.y)} r={f(d.r + 5)} fill="none" stroke={INK} strokeWidth={1.2} />
            <text x={f(d.x + d.r + 8)} y={f(d.y + 3)} fontFamily={MONO} fontSize={9} fill={INK}>
              {word}
            </text>
          </>
        )
        if (!anim) return <g key={`t-${d.code}`} opacity={dim(d.archetype) ? 0.2 : 1}>{ring}</g>
        return (
          <g key={`t-${d.code}`} opacity={0}>
            <animate attributeName="opacity" dur={`${LOOP}s`} repeatCount="indefinite" values={`0;0;${dim(d.archetype) ? 0.2 : 1};${dim(d.archetype) ? 0.2 : 1};0`} keyTimes={`0;${CLOSE_AT};0.84;0.97;1`} />
            {ring}
          </g>
        )
      })}

      {/* the clock */}
      {dots.length > 0 && anim && (
        <g>
          {PHASES.map((ph, i) => (
            <text key={i} x={14} y={22} fontFamily={MONO} fontSize={11} letterSpacing={1} fill={INK} opacity={0}>
              <animate
                attributeName="opacity"
                dur={`${LOOP}s`}
                repeatCount="indefinite"
                calcMode="discrete"
                values={i === 0 ? '1;0' : i === 3 ? '0;1' : '0;1;0'}
                keyTimes={i === 0 ? `0;${ph.until}` : i === 3 ? `0;${ph.at}` : `0;${ph.at};${ph.until}`}
              />
              {ph.label || closeLabel}
            </text>
          ))}
          <line x1={14} y1={32} x2={214} y2={32} stroke={HAIR} />
          <line x1={14} y1={32} x2={14} y2={32} stroke={SEA} strokeWidth={1.5}>
            <animate attributeName="x2" dur={`${LOOP}s`} repeatCount="indefinite" values="14;214" />
          </line>
        </g>
      )}
      {dots.length > 0 && !anim && (
        <text x={14} y={22} fontFamily={MONO} fontSize={11} letterSpacing={1} fill={INK}>
          {`THE WHOLE DAY · ${traders.length} traded`}
        </text>
      )}

      {dots.length === 0 && (
        <text x={W / 2} y={CY + 60} textAnchor="middle" fontFamily={MONO} fontSize={12} fill={DIM}>
          No people stored yet.
        </text>
      )}
    </svg>
  )
}
