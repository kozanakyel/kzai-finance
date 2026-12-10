import { useEffect, useId, useMemo, useState } from 'react'
import { motion, useReducedMotion } from 'motion/react'
import type { CrowdDay, CrowdRun, Message, Person, PersonDay } from '../../lib/api'
import { ARCHETYPES, archetypeHex, archetypeLabel } from '../../data/personalities'
import { usd } from '../../lib/format'

/**
 * The site's signature visual, fed live: the crowd as a town square. One
 * dot per person, sized by the money they hold and coloured by archetype.
 * Faded dots slept through the day. A black ring marks who traded (the
 * word, bought or sold, is in the title, never in a colour); a dashed ring
 * means the order was a reflex the person had set for themselves. Lines are today's words — posts to the feed in
 * the middle, DMs between people, evening messages to the groups along the
 * bottom. Round A (the early movers) carries an "A" and draws first.
 *
 * Shapes, not figures: every quantity here is an API value, but the only
 * numbers printed are in the cards beside the square. With no people the
 * square is empty and says so; with no messages there are no lines. It
 * never draws a placeholder that could pass for a real one.
 */

const MONO = 'IBM Plex Mono, monospace'
/** Brand v2 daylight colours (brand/tokens/tokens.json). */
const INK = '#111111'
const DIM = '#3d3933'
const FAINT = '#55504a'
const PLATE = '#faf8f3'
/** The day replays as a loop: a light runs along each line in its round's turn. */
const LOOP = 10
const ROUND_START: Record<string, number> = { A: 0.3, B: 3.2, evening: 6.1 }

/** The square for the Today page; the circle fills the home page's kylix. */
const SHAPES = {
  square: { W: 560, H: 480, HUB: { x: 280, y: 228 }, RX: 172, RY: 142, groupY: 446, groupSpan: 400, labelMargin: 60, dot: 1 },
  circle: { W: 560, H: 560, HUB: { x: 280, y: 262 }, RX: 150, RY: 128, groupY: 448, groupSpan: 300, labelMargin: 100, dot: 1.35 },
} as const
type Geometry = (typeof SHAPES)[keyof typeof SHAPES]
/** Cluster bearings, one per archetype in ARCHETYPES order; spare slots for unknowns. */
const BEARINGS = [-2.45, -1.35, -0.3, 0.78, 1.78, 2.72, -1.9, 0.3]
const GOLDEN = 2.399963

type Dot = {
  code: string
  archetype: string
  x: number
  y: number
  r: number
  asleep: boolean
  action: 'BUY' | 'SELL' | 'HOLD' | null
  reflex: boolean
  roundA: boolean
  tools: number
  equity: number | null
}

type Edge = {
  key: string
  from: Dot
  to: { x: number; y: number }
  kind: Message['kind']
  round: Message['round']
  n: number
  color: string
}

/** Group hubs sit in a row along the bottom edge. */
function groupHubAt(g: Geometry, groups: string[], name: string): { x: number; y: number } {
  const i = groups.indexOf(name)
  const n = groups.length
  const span = Math.min(g.groupSpan, 90 * n)
  const x0 = (g.W - span) / 2
  return { x: n === 1 ? g.W / 2 : x0 + (span / (n - 1)) * i, y: g.groupY }
}

function hash(s: string): number {
  let h = 0
  for (let i = 0; i < s.length; i += 1) h = (h * 31 + s.charCodeAt(i)) | 0
  return Math.abs(h)
}

/** Lay the people out: six clusters on an ellipse, a phyllotaxis inside each. */
function layout(g: Geometry, people: Person[], dayRows: Map<string, PersonDay>, asOf: string | undefined): Dot[] {
  const total = people.reduce((s, p) => s + (p.equity_usd ?? 0), 0)
  const order: string[] = ARCHETYPES.map((a) => a.id)
  for (const p of people) if (!order.includes(p.archetype)) order.push(p.archetype)

  const dots: Dot[] = []
  order.forEach((arch, ai) => {
    const rows = people.filter((p) => p.archetype === arch)
    if (rows.length === 0) return
    const sized = rows
      .map((p) => {
        const share = total > 0 && p.equity_usd !== null ? p.equity_usd / total : null
        const r = g.dot * (share === null ? 5 : Math.min(24, Math.max(3.5, Math.sqrt(share) * 44)))
        return { p, r }
      })
      .sort((a, b) => b.r - a.r)
    const step = sized[0].r * 2 + 3
    const bearing = BEARINGS[ai % BEARINGS.length]
    const cx = g.HUB.x + Math.cos(bearing) * g.RX
    const cy = g.HUB.y + Math.sin(bearing) * g.RY
    sized.forEach(({ p, r }, i) => {
      const rad = step * Math.sqrt(i) * 0.82
      const ang = i * GOLDEN + hash(arch) * 0.001
      const d = dayRows.get(p.code)
      const sameDay = asOf !== undefined && p.as_of === asOf
      const last = p.last_actions[p.last_actions.length - 1]
      const action = d ? d.action : sameDay && last ? last : null
      dots.push({
        code: p.code,
        archetype: arch,
        x: cx + Math.cos(ang) * rad,
        y: cy + Math.sin(ang) * rad * 0.86,
        r,
        asleep: d?.asleep ?? false,
        action: action === 'HOLD' ? null : action,
        reflex: d ? d.order_source === 'reflex' || d.order_source === 'schedule' : false,
        roundA: d?.round === 'A',
        tools: d?.n_tool_calls ?? 0,
        equity: p.equity_usd,
      })
    })
  })
  return dots
}

/** Up to three lines worth quoting: grounded, one per round, posts first. */
export function pickQuotes(messages: Message[]): Message[] {
  const out: Message[] = []
  for (const round of ['A', 'B', 'evening'] as const) {
    const pool = messages.filter((m) => m.round === round && m.grounded && m.text.trim().length > 0)
    const pick = pool.find((m) => m.kind === 'post') ?? pool.find((m) => m.kind === 'group') ?? pool[0]
    if (pick) out.push(pick)
  }
  return out
}

export function CrowdFlow({
  run,
  people,
  day,
  quoted = [],
  shape = 'square',
  focus = null,
  className = '',
}: {
  run?: CrowdRun
  people?: Person[]
  day?: CrowdDay
  /** Codes whose dots get a halo because their words are shown beside the square. */
  quoted?: string[]
  /** 'circle' lays the square out to sit inside the home page's kylix ring. */
  shape?: keyof typeof SHAPES
  /** An archetype id to bring forward; the others fade back. */
  focus?: string | null
  className?: string
}) {
  const reduced = useReducedMotion()
  const uid = useId().replace(/[^a-zA-Z0-9_-]/g, '')
  const g = SHAPES[shape]
  const { W, H, HUB } = g
  const dim = (arch: string) => focus !== null && arch !== focus
  // The staged entrance plays once; after it, focus changes fade at once.
  const [settled, setSettled] = useState(false)
  useEffect(() => {
    const t = window.setTimeout(() => setSettled(true), 3200)
    return () => window.clearTimeout(t)
  }, [])

  const dayRows = useMemo(() => new Map((day?.people ?? []).map((p) => [p.code, p])), [day])
  const dots = useMemo(() => layout(g, people ?? [], dayRows, run?.simulation_date), [g, people, dayRows, run])
  const byCode = useMemo(() => new Map(dots.map((d) => [d.code, d])), [dots])

  const messages = useMemo(() => day?.messages ?? [], [day])
  const groups = useMemo(
    () => Array.from(new Set(messages.filter((m) => m.kind === 'group' && m.to).map((m) => m.to as string))).sort(),
    [messages],
  )
  const edges = useMemo(() => {
    const m = new Map<string, Edge>()
    for (const msg of messages) {
      const from = byCode.get(msg.from)
      if (!from) continue
      let to: { x: number; y: number } | null = null
      if (msg.kind === 'post') to = HUB
      else if (msg.kind === 'dm') to = msg.to ? (byCode.get(msg.to) ?? null) : null
      else if (msg.kind === 'group' && msg.to) to = groupHubAt(g, groups, msg.to)
      if (!to) continue
      const key = `${msg.from}|${msg.kind}|${msg.to ?? ''}|${msg.round}`
      const prev = m.get(key)
      if (prev) prev.n += 1
      else m.set(key, { key, from, to, kind: msg.kind, round: msg.round, n: 1, color: archetypeHex(from.archetype) })
    }
    return Array.from(m.values())
  }, [g, HUB, messages, byCode, groups])

  const spoke = new Set(messages.map((m) => m.from))
  const quotedSet = new Set(quoted)

  const stage = (round: Message['round']) => (round === 'A' ? 0.7 : round === 'B' ? 1.4 : 2.0)
  const anim = !reduced

  const label = run
    ? `The crowd on ${run.simulation_date}: one dot per person sized by the money they hold, faded if asleep, ringed if they traded; lines are the day's posts, messages and group talk.`
    : 'The crowd as a town square: one dot per person sized by the money they hold; lines are a day’s messages. No stored day is available, so nothing is drawn yet.'

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className={`h-auto w-full ${className}`} role="img" aria-label={label}>
      {/* edges first, under the dots */}
      <g>
        {edges.map((e, i) => {
          const mx = (e.from.x + e.to.x) / 2
          const my = (e.from.y + e.to.y) / 2
          const bend = ((hash(e.key) % 41) - 20) * (e.kind === 'dm' ? 1.4 : 1)
          const dx = e.to.x - e.from.x
          const dy = e.to.y - e.from.y
          const len = Math.hypot(dx, dy) || 1
          const cx = mx + (-dy / len) * bend
          const cy = my + (dx / len) * bend
          const d = `M${e.from.x},${e.from.y} Q${cx},${cy} ${e.to.x},${e.to.y}`
          const strong = e.round === 'A'
          const width = Math.min(3, (strong ? 1.5 : 0.9) + (e.n - 1) * 0.5)
          const opacity = dim(e.from.archetype) ? 0.06 : e.kind === 'group' ? 0.45 : strong ? 0.8 : 0.5
          const stroke = e.kind === 'dm' ? INK : e.color
          const dash = e.kind === 'dm' ? '2 3' : e.kind === 'group' ? '1.5 3' : undefined
          const pid = `${uid}-e${i}`
          const t0 = (ROUND_START[e.round] ?? 0) + (i % 9) * 0.22
          const k0 = Math.min(t0 / LOOP, 0.9)
          const k1 = Math.min((t0 + 1.1) / LOOP, 0.97)
          return (
            <g key={e.key}>
            <motion.path
              id={pid}
              d={d}
              fill="none"
              stroke={stroke}
              strokeWidth={width}
              strokeDasharray={dash}
              initial={anim ? { pathLength: 0, opacity: 0 } : false}
              animate={{ pathLength: 1, opacity }}
              transition={anim ? (settled ? { duration: 0.3 } : { duration: 0.7, delay: stage(e.round) + (i % 7) * 0.05, ease: 'easeOut' }) : { duration: 0 }}
            >
              <title>
                {`${e.from.code} → ${e.kind === 'post' ? 'the feed' : e.kind === 'dm' ? 'a person' : 'a group'} · round ${e.round}${e.n > 1 ? ` · ${e.n} messages` : ''}`}
              </title>
            </motion.path>
            {/* after the entrance, a light runs along the line in its round's turn, then the day starts again */}
            {anim && settled && !dim(e.from.archetype) && (
              <circle r={e.kind === 'post' ? 2.6 : 2.2} fill={e.kind === 'dm' ? INK : e.color} opacity={0}>
                <animateMotion dur={`${LOOP}s`} repeatCount="indefinite" calcMode="linear" keyPoints="0;0;1;1" keyTimes={`0;${k0.toFixed(3)};${k1.toFixed(3)};1`}>
                  <mpath href={`#${pid}`} />
                </animateMotion>
                <animate attributeName="opacity" dur={`${LOOP}s`} repeatCount="indefinite" values="0;0;1;0;0" keyTimes={`0;${k0.toFixed(3)};${((k0 + k1) / 2).toFixed(3)};${k1.toFixed(3)};1`} />
              </circle>
            )}
            </g>
          )
        })}
      </g>

      {/* the feed */}
      {anim && settled && (
        <circle cx={HUB.x} cy={HUB.y} r={10} fill="none" stroke="#23465a" strokeWidth={1}>
          <animate attributeName="r" dur={`${LOOP}s`} repeatCount="indefinite" values="10;10;24;10;10" keyTimes="0;0.05;0.2;0.32;1" />
          <animate attributeName="opacity" dur={`${LOOP}s`} repeatCount="indefinite" values="1;1;0.1;1;1" keyTimes="0;0.05;0.2;0.32;1" />
        </circle>
      )}
      <circle cx={HUB.x} cy={HUB.y} r={10} fill={PLATE} stroke={FAINT} />
      <circle cx={HUB.x} cy={HUB.y} r={3} fill={INK} />
      <text x={HUB.x} y={HUB.y + 24} fill={FAINT} fontSize={9.5} textAnchor="middle" fontFamily={MONO}>
        the feed
      </text>

      {/* groups along the bottom */}
      {groups.map((name) => {
        const p = groupHubAt(g, groups, name)
        return (
          <g key={name}>
            <circle cx={p.x} cy={p.y} r={7} fill={PLATE} stroke={FAINT} strokeDasharray="2 2" />
            <text x={p.x} y={p.y + 19} fill={FAINT} fontSize={8.5} textAnchor="middle" fontFamily={MONO} className="max-sm:hidden">
              {name}
            </text>
          </g>
        )
      })}

      {/* cluster labels */}
      {ARCHETYPES.map((a, ai) => {
        if (!dots.some((d) => d.archetype === a.id)) return null
        const b = BEARINGS[ai]
        const cx = HUB.x + Math.cos(b) * g.RX
        const cy = HUB.y + Math.sin(b) * g.RY
        const members = dots.filter((d) => d.archetype === a.id)
        // Label above the upper clusters and below the lower ones, kept inside the square.
        const extent = Math.max(...members.map((d) => Math.abs(d.y - cy) + d.r)) + 14
        const lx = Math.min(W - g.labelMargin, Math.max(g.labelMargin, cx))
        const ly = Math.sin(b) < 0 ? cy - extent : cy + extent + 6
        return (
          <text
            key={a.id}
            x={lx}
            y={ly}
            fill={DIM}
            fontSize={10}
            textAnchor="middle"
            fontFamily={MONO}
            opacity={dim(a.id) ? 0.3 : 1}
            className="max-sm:hidden"
          >
            {a.label.toLowerCase()}
          </text>
        )
      })}

      {/* the people */}
      {dots.map((d, i) => {
        const color = archetypeHex(d.archetype)
        const ring = d.action ? INK : null
        const base = d.asleep ? 0.28 : 1
        const shown = dim(d.archetype) ? 0.12 : base
        const title = [
          d.code,
          archetypeLabel(d.archetype),
          d.equity === null ? 'wallet n/a' : usd(d.equity),
          d.asleep ? 'asleep' : d.action ? (d.reflex ? `${d.action.toLowerCase()} · reflex` : d.action.toLowerCase()) : run ? 'held' : '',
          d.roundA ? 'round A' : '',
          d.tools > 0 ? `${d.tools} tool call${d.tools === 1 ? '' : 's'}` : '',
          spoke.has(d.code) ? 'spoke today' : '',
        ]
          .filter(Boolean)
          .join(' · ')
        return (
          <motion.g
            key={d.code}
            initial={anim ? { opacity: base, scale: 0.55 } : false}
            animate={{ opacity: shown, scale: 1 }}
            transition={anim ? (settled ? { duration: 0.3 } : { duration: 0.45, delay: 0.1 + i * 0.015, ease: 'easeOut' }) : { duration: 0 }}
            style={{ transformOrigin: `${d.x}px ${d.y}px` }}
          >
            <title>{title}</title>
            {quotedSet.has(d.code) && <circle cx={d.x} cy={d.y} r={d.r + 7} fill="none" stroke={INK} strokeOpacity={0.35} />}
            {ring && (
              <circle cx={d.x} cy={d.y} r={d.r + 3.5} fill="none" stroke={ring} strokeWidth={1.7} strokeDasharray={d.reflex ? '3 2.5' : undefined} />
            )}
            <circle cx={d.x} cy={d.y} r={d.r} fill={color} />
            {d.roundA && (
              <>
                <circle cx={d.x + d.r * 0.75} cy={d.y - d.r * 0.75} r={6} fill={PLATE} stroke={INK} strokeWidth={0.8} />
                <text x={d.x + d.r * 0.75} y={d.y - d.r * 0.75 + 2.8} fill={INK} fontSize={7.5} fontWeight={700} textAnchor="middle" fontFamily={MONO}>
                  A
                </text>
              </>
            )}
            {d.tools > 0 && !d.asleep && (
              <circle cx={d.x - d.r * 0.8} cy={d.y + d.r * 0.8} r={3} fill={PLATE} stroke="#23465a" strokeWidth={1} />
            )}
          </motion.g>
        )
      })}

      {/* empty square */}
      {dots.length === 0 && (
        <text x={W / 2} y={H / 2 + 60} fill={FAINT} fontSize={12} textAnchor="middle" fontFamily={MONO}>
          {people ? 'no people in this population' : 'the people load from the record'}
        </text>
      )}
    </svg>
  )
}
