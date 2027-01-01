import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useReducedMotion } from 'motion/react'

/**
 * The drawings of /how-it-works, one sign in all of them: a red head holds the
 * belief, a red body acted on it. They are illustrations of the method, never
 * data, so nothing here comes from the record. Each is complete in a still
 * frame and is drawn at the size it is shown, so its words keep their size.
 */

const INK = '#123434'
const SOFT = '#5c564e'
const PAPER = '#fff6ea'
const SAND = '#ead9bd'
const MUTE = '#b3a893'
const RED = '#b8471f'
const NIGHT = '#0d2424'
const NIGHT_MUTE = '#8fa3a0'
const NIGHT_RED = '#ef8a62'

/** 0 does not share the belief, 1 holds it, 2 acted on it. */
type State = 0 | 1 | 2
type Point = readonly [number, number]
type Size = { w: number; h: number; moving: boolean }

const r1 = (v: number) => Math.round(v * 10) / 10

/** A repeatable draw, so every visit shows the same picture. */
function dice(seed: number) {
  let s = seed
  return () => {
    s = (Math.imul(s ^ (s >>> 15), 2246822519) + 0x9e3779b9) | 0
    return ((s ^ (s >>> 13)) >>> 0) / 4294967296
  }
}

/* ---------- signs ---------- */

const bodyPath = (x: number, y: number, s: number) =>
  `M${r1(x - s * 0.3)} ${r1(y)}L${r1(x - s * 0.54)} ${r1(y - s * 1.22)}Q${r1(x - s * 0.56)} ${r1(y - s * 1.66)} ${r1(x - s * 0.16)} ${r1(y - s * 1.66)}H${r1(x + s * 0.16)}Q${r1(x + s * 0.56)} ${r1(y - s * 1.66)} ${r1(x + s * 0.54)} ${r1(y - s * 1.22)}L${r1(x + s * 0.3)} ${r1(y)}Z`

const headPath = (x: number, y: number, s: number) => {
  const r = r1(s * 0.37)
  return `M${r1(x - s * 0.37)} ${r1(y - s * 2.13)}a${r} ${r} 0 1 0 ${r * 2} 0a${r} ${r} 0 1 0 ${-r * 2} 0Z`
}

function Person({ x, y, s, state, night = false }: { x: number; y: number; s: number; state: State; night?: boolean }) {
  const mute = night ? NIGHT_MUTE : MUTE
  const red = night ? NIGHT_RED : RED
  return (
    <>
      <path d={bodyPath(x, y, s)} fill={state > 1 ? red : mute} />
      <path d={headPath(x, y, s)} fill={state ? red : mute} />
    </>
  )
}

function Words({ x, y, children, as = 'note', end = false, middle = false, color, halo = false }: { x: number; y: number; children: ReactNode; as?: 'name' | 'note' | 'said'; end?: boolean; middle?: boolean; color?: string; halo?: boolean }) {
  const look = {
    name: 'font-[Georgia,serif] text-[17px] sm:text-[20px]',
    note: 'text-[13.5px] sm:text-[14.5px]',
    said: 'font-[Georgia,serif] text-[16px] italic sm:text-[17px]',
  }[as]
  return (
    <text x={r1(x)} y={r1(y)} className={look} fill={color ?? (as === 'note' ? SOFT : INK)} textAnchor={end ? 'end' : middle ? 'middle' : 'start'} {...(halo && { stroke: PAPER, strokeWidth: 5, paintOrder: 'stroke' })}>
      {children}
    </text>
  )
}

const Line = ({ points, color = INK, width = 1.5, dash }: { points: readonly Point[]; color?: string; width?: number; dash?: string }) => (
  <path d={'M' + points.map(([x, y]) => `${r1(x)} ${r1(y)}`).join('L')} fill="none" stroke={color} strokeWidth={width} strokeDasharray={dash} />
)

/** From a writer to a reader, with the post on its way. */
function Thread({ from: [x, y], to: [u, v], lift, turn, moving, color = RED }: { from: Point; to: Point; lift: number; turn: number; moving: boolean; color?: string }) {
  const d = `M${r1(x)} ${r1(y)}Q${r1((x + u) / 2)} ${r1(Math.min(y, v) - lift)} ${r1(u)} ${r1(v)}`
  return (
    <>
      <path d={d} fill="none" stroke={color} strokeWidth="1.2" opacity=".55" />
      {moving && (
        <circle r="2.8" fill={color}>
          <animateMotion dur="5s" begin={`${-turn * 0.83}s`} repeatCount="indefinite" path={d} />
        </circle>
      )}
    </>
  )
}

/** An invented price: steps of chance with a drift. */
function walk(steps: number, seed: number, drift: number, from = 0) {
  const roll = dice(seed)
  let v = from
  return Array.from({ length: steps }, () => (v += roll() - 0.5 + drift))
}
function plot(values: number[], top: number, width: number, height: number): Point[] {
  const low = Math.min(...values)
  const high = Math.max(...values)
  return values.map((v, i) => [(width * i) / (values.length - 1), top + height - ((v - low) / (high - low)) * height])
}

/* ---------- the opening: from one person to a crowd ---------- */

const WORLD = walk(170, 41, -0.02)

/** Everyone in the crowd; one current of belief enters on the left, bends and widens. */
function Crowd({ left, right, middle, first, last, near, far, moving }: { left: number; right: number; middle: number; first: number; last: number; near: number; far: number; moving: boolean }) {
  const roll = dice(7)
  const shapes = { [MUTE]: '', [RED]: '' }
  const turning: { d: string; at: number }[] = []
  for (let x = left, column = 0; x < right; column++) {
    const t = (x - left) / (right - left)
    const s = near * (far / near) ** t
    const half = first + (last - first) * Math.sin((Math.min(1, t * 1.2) * Math.PI) / 2)
    const current = middle + half * 0.55 * Math.sin(t * 5.2 + 0.2) * Math.min(1, t * 2)
    for (let y = middle - half + (column % 2) * s * 1.35; y <= middle + half; y += s * 2.7) {
      const px = x + (roll() - 0.5) * s * 0.5
      const py = y + (roll() - 0.5) * s * 0.5
      const away = Math.abs(py - current) / (half * (0.3 + 0.34 * t)) + (roll() - 0.5) * 0.5
      shapes[away < 0.62 ? RED : MUTE] += bodyPath(px, py, s)
      if (moving && away >= 1 && away < 1.3) turning.push({ d: headPath(px, py, s), at: r1(t * 7) })
      else shapes[away < 1 ? RED : MUTE] += headPath(px, py, s)
    }
    x += s * 1.5
  }
  return (
    <>
      <path d={shapes[MUTE]} fill={MUTE} />
      <path d={shapes[RED]} fill={RED} />
      {turning.map(({ d, at }) => (
        <path key={d} d={d} fill={MUTE}>
          <animate attributeName="fill" dur="14s" begin={`${at}s`} repeatCount="indefinite" values={`${MUTE};${MUTE};${RED};${RED};${MUTE}`} keyTimes="0;0.3;0.45;0.85;1" />
        </path>
      ))}
    </>
  )
}

const READERS: [number, number, State][] = [[-1, -0.42, 1], [-0.62, 0.5, 0], [-0.3, -0.95, 2], [0.3, -0.9, 0], [0.66, -0.34, 1], [0.95, 0.3, 2], [0.42, 0.72, 1], [-0.16, 1, 0], [-1.05, 0.28, 0]]

function Circle({ x, y, rx, ry, s, writer, moving }: { x: number; y: number; rx: number; ry: number; s: number; writer: number; moving: boolean }) {
  return (
    <>
      {READERS.map(([a, b], i) => <Thread key={i} from={[x, y - writer * 1.5]} to={[x + a * rx, y + b * ry - s * 2.6]} lift={14} turn={i} moving={moving} />)}
      {READERS.map(([a, b, state], i) => <Person key={i} x={x + a * rx} y={y + b * ry} s={s} state={state} />)}
      <Person x={x} y={y} s={writer} state={2} />
    </>
  )
}

function Opening({ w, h, moving }: Size) {
  const phone = w < 640
  const scale = (x: number, y: number, name: string, note: string) => (
    <>
      <Words as="name" x={x} y={y}>{name}</Words>
      <Words x={x} y={y + (phone ? 18 : 21)}>{note}</Words>
    </>
  )
  const arrow = (a: number, b: number, y: number) => (
    <>
      <Line points={[[a, y], [b, y]]} />
      <Line points={[[b - 6, y - 6], [b, y], [b - 6, y + 6]]} />
    </>
  )
  const depth = phone ? 60 : 70
  const world = plot(WORLD, h - depth + 6, w, depth / 2)
  const ground = (
    <>
      <path d={`M0 ${h}L${world.map(([x, y]) => `${r1(x)} ${r1(y)}`).join('L')}L${w} ${h}Z`} fill={SAND} />
      <Line points={world} width={1.6} />
      <Words x={12} y={h - 10} color={INK}>one real world, the same for everyone</Words>
    </>
  )
  if (phone)
    return (
      <>
        <Person x={w * 0.1} y={74} s={30} state={1} />
        {arrow(w * 0.24, w * 0.44, 40)}
        <Person x={w * 0.62} y={74} s={30} state={2} />
        {scale(0, 98, 'A belief', 'forms in one person')}
        {scale(w * 0.52, 98, 'A decision', 'made, or not made')}
        <Circle x={w / 2} y={212} rx={w * 0.4} ry={44} s={12} writer={20} moving={moving} />
        {scale(0, 280, 'Influence', 'others read it, and some take it on')}
        <Crowd left={5} right={w - 4} middle={366} first={42} last={46} near={6.6} far={5.4} moving={moving} />
        {scale(0, 434, 'A crowd', 'a pattern that nobody decided')}
        {ground}
      </>
    )
  const names = h - 98
  const half = (h - 142) / 2 - 8
  const middle = (h - 132) / 2 + 9
  const grow = Math.min(1, w / 1100)
  return (
    <>
      <Person x={w * 0.03 + 6} y={middle + 52} s={38 * grow} state={1} />
      {arrow(w * 0.03 + 46 * grow, w * 0.155 - 34 * grow, middle + 12)}
      <Person x={w * 0.155 + 6} y={middle + 52} s={38 * grow} state={2} />
      <Circle x={w * 0.365} y={middle + 44} rx={w * 0.112} ry={half * 0.62} s={16 * grow} writer={30 * grow} moving={moving} />
      <Crowd left={w * 0.53} right={w - 4} middle={middle + 10} first={half * 0.55} last={half} near={11 * grow} far={5.6} moving={moving} />
      {scale(0, names, 'A belief', w < 1100 ? 'forms' : 'forms in one person')}
      {scale(w * 0.13, names, 'A decision', w < 1100 ? 'made, or not' : 'made, or not made')}
      {scale(w * 0.275, names, 'Influence', w < 1100 ? 'others take it on' : 'others read it, and some take it on')}
      {scale(w * 0.53, names, 'A crowd', 'a pattern that nobody decided')}
      {ground}
    </>
  )
}

/* ---------- 1. lives, side by side like cores drilled from the ground ---------- */

const LAYERS = [['a past', '#23465a'], ['memories', '#6f9196'], ['money', '#d9b978'], ['a circle', '#a9b48f']] as const
const CORES = [[0.34, 0.16, 0.3, 0.2], [0.18, 0.36, 0.12, 0.34], [0.42, 0.1, 0.14, 0.34], [0.2, 0.3, 0.38, 0.12], [0.3, 0.22, 0.2, 0.28]]

function Lives({ w, h }: Size) {
  const phone = w < 460
  const left = phone ? 72 : 104
  const width = phone ? 30 : 44
  const top = phone ? 82 : 92
  const gap = (w - left - width) / (CORES.length - 1)
  const edges = CORES.map((core) => [0, 1, 2, 3, 4].map((k) => top + core.slice(0, k).reduce((a, b) => a + b, 0) * (h - top)))
  return (
    <>
      {LAYERS.map(([name, color], k) => (
        <g key={name}>
          {edges.slice(1).map((next, i) => (
            <path key={i} d={`M${left + i * gap + width} ${edges[i][k]}L${left + (i + 1) * gap} ${next[k]}V${next[k + 1]}L${left + i * gap + width} ${edges[i][k + 1]}Z`} fill={color} opacity=".2" />
          ))}
          {edges.map((e, i) => <rect key={i} x={left + i * gap} y={e[k] + 1} width={width} height={e[k + 1] - e[k] - 2} fill={color} />)}
          <Words as="name" x={0} y={(edges[0][k] + edges[0][k + 1]) / 2 + 6}>{name}</Words>
        </g>
      ))}
      {CORES.map((_, i) => <Person key={i} x={left + i * gap + width / 2} y={top - 10} s={phone ? 25 : 31} state={0} />)}
    </>
  )
}

/* ---------- 2. one event, five readings ---------- */

const EVENT = [...walk(40, 9, 0.05), ...walk(7, 5, -1.6, 1), ...walk(34, 12, -0.03, -10)]
const READINGS: [State, string, string][] = [[1, 'It gets', 'worse.'], [0, 'It will', 'pass.'], [2, 'Sell', 'now.'], [0, 'I can’t', 'tell.'], [1, 'It falls,', 'I hold.']]

function SameWorld({ w, h }: Size) {
  const phone = w < 460
  const s = phone ? 27 : 34
  const said = h - 4 - s * 2.6 - (phone ? 30 : 34)
  const line = phone ? 19 : 22
  return (
    <>
      <Words x={0} y={14}>the same price, the same news, the same hour</Words>
      <Line points={plot(EVENT, 26, w, phone ? 74 : 88)} width={2} />
      {READINGS.map(([state, first, second], i) => {
        const x = (w * (i + 0.5)) / READINGS.length
        return (
          <g key={i}>
            <Line points={[[x, phone ? 128 : 144], [x, said - line]]} width={1} dash="2 4" />
            <Words as="said" x={x} y={said} middle>{first}</Words>
            <Words as="said" x={x} y={said + line} middle>{second}</Words>
            <Person x={x} y={h - 4} s={s} state={state} />
          </g>
        )
      })}
    </>
  )
}

/* ---------- 3. each person a line through time ---------- */

/** Times run from 0 to 1. `from` is the row that was read, `at` the moment of reading. */
const LINES: { believes?: number; acts?: number; from?: number; at?: number; note?: string; noteAt?: number }[] = [
  { believes: 0.1, acts: 0.25, note: 'a belief forms', noteAt: 0.1 },
  { believes: 0.3, from: 0, at: 0.25, note: 'reads it, believes it, does nothing', noteAt: 0.3 },
  { from: 0, at: 0.25, note: 'reads it, stays unconvinced', noteAt: 0.27 },
  { believes: 0.5, acts: 0.66, from: 1, at: 0.46, note: 'hears it second hand, then acts', noteAt: 0.5 },
  { note: 'never hears of it', noteAt: 0.04 },
  { believes: 0.7, acts: 0.8, from: 3, at: 0.66, note: 'follows at once', noteAt: 0.7 },
  { believes: 0.76, from: 3, at: 0.66 },
]

function Trace({ w, h }: Size) {
  const phone = w < 560
  const row = (h - 34) / LINES.length
  const left = phone ? 34 : 54
  const x = (t: number) => left + t * (w - left)
  const y = (i: number) => (i + 0.72) * row
  return (
    <>
      {LINES.map(({ believes, acts }, i) => (
        <g key={i}>
          <Line points={[[left, y(i)], [x(believes ?? 1), y(i)]]} color={MUTE} width={2} />
          {believes && <Line points={[[x(believes), y(i)], [x(acts ?? 1), y(i)]]} color={RED} width={2} />}
          {believes && <circle cx={x(believes)} cy={y(i)} r="5" fill={RED} />}
          {acts && <Line points={[[x(acts), y(i)], [w, y(i)]]} color={RED} width={9} />}
          <Person x={phone ? 12 : 18} y={y(i) + 17} s={phone ? 15 : 17} state={acts ? 2 : believes ? 1 : 0} />
        </g>
      ))}
      {LINES.map(({ from, at }, i) => from !== undefined && at && (
        <g key={i}>
          <Line points={[[x(at), y(from)], [x(at), y(i)]]} width={1.1} dash="2 3" />
          <circle cx={x(at)} cy={y(i)} r="4" fill={PAPER} stroke={INK} strokeWidth="1.5" />
        </g>
      ))}
      {LINES.map(({ note, noteAt = 0 }, i) => {
        const end = phone && noteAt > 0.4
        return note && <Words key={i} x={end ? w : x(noteAt)} y={y(i) - 12} end={end} halo>{note}</Words>
      })}
      <Words x={left} y={h - 6}>time</Words>
      <Words x={w} y={h - 6} end>thick line: acted</Words>
    </>
  )
}

/* ---------- 4. the same moment, twice ---------- */

/** Place, then the state with the writer and without. */
const GROUP: [number, number, State, State][] = [[-0.78, -0.5, 1, 0], [-0.5, 0.62, 2, 0], [-0.2, -0.78, 0, 0], [0.34, -0.7, 2, 0], [0.76, -0.28, 1, 1], [0.7, 0.5, 2, 0], [0.16, 0.84, 0, 0], [-0.86, 0.16, 0, 0]]

function Twice({ w, h, moving }: Size) {
  const phone = w < 460
  const gap = phone ? 10 : 16
  const width = (w - gap) / 2
  const height = h - (phone ? 46 : 54)
  const s = phone ? 12 : 18
  const y = height / 2 + 14
  const plate = (again: boolean) => {
    const left = again ? width + gap : 0
    const x = left + width / 2
    const places = GROUP.map(([a, b, before, after]) => ({ u: x + a * width * 0.41, v: y + b * height * 0.38, state: again ? after : before, changed: before !== after }))
    return (
      <>
        <rect x={left} width={width} height={height} fill={NIGHT} />
        {!again && places.map(({ u, v }, i) => <Thread key={i} from={[x, y - s * 1.3]} to={[u, v - s * 1.7]} lift={8} turn={i} moving={moving} color={NIGHT_RED} />)}
        {places.map(({ u, v, state, changed }, i) => (
          <g key={i}>
            <Person x={u} y={v + s * 0.8} s={s} state={state} night />
            {again && changed && <circle cx={u} cy={v - s * 0.45} r={s * 1.65} fill="none" stroke={PAPER} strokeWidth="1.5" />}
          </g>
        ))}
        {again ? <path d={bodyPath(x, y + s * 0.8, s * 1.3) + headPath(x, y + s * 0.8, s * 1.3)} fill="none" stroke={NIGHT_MUTE} strokeWidth="1.3" strokeDasharray="3 3" /> : <Person x={x} y={y + s * 0.8} s={s * 1.3} state={2} night />}
        <Words as="name" x={left} y={height + (phone ? 20 : 24)}>{again ? 'One voice removed' : 'As it happened'}</Words>
        <Words x={left} y={height + (phone ? 39 : 47)}>{again ? 'circled: a different choice' : 'one writes, eight read'}</Words>
      </>
    )
  }
  return <>{plate(false)}{plate(true)}</>
}

/* ---------- 5. three honest answers ---------- */

const ANSWERS = [
  { name: 'It mattered', middle: 0.66, reach: 0.17, color: RED, open: false },
  { name: 'It did not', middle: 0.13, reach: 0.1, color: INK, open: false },
  { name: 'Too early to say', middle: 0.36, reach: 0.27, color: INK, open: true },
]
const CHANCE = 0.3

function Answers({ w, h }: Size) {
  const phone = w < 460
  const left = phone ? 0 : 150
  const x = (t: number) => left + t * (w - left)
  const foot = h - (phone ? 34 : 40)
  return (
    <>
      <rect x={left} width={x(CHANCE) - left} height={foot} fill={SAND} />
      <Line points={[[left, foot], [w, foot]]} />
      {ANSWERS.map(({ name, middle, reach, color, open }, i) => {
        const y = (foot / ANSWERS.length) * (i + 0.5) + (phone ? 14 : 4)
        const ends = [x(middle - reach), x(middle + reach)]
        return (
          <g key={name}>
            <Words as="name" x={phone ? 8 : 0} y={phone ? y - 20 : y + 6}>{name}</Words>
            <Line points={[[ends[0], y], [ends[1], y]]} color={color} width={2.4} />
            {ends.map((end) => <Line key={end} points={[[end, y - 7], [end, y + 7]]} color={color} width={2.4} />)}
            <circle cx={x(middle)} cy={y} r="7.5" fill={open ? PAPER : color} stroke={color} strokeWidth="2.4" />
          </g>
        )
      })}
      <Words x={left} y={foot + 20}>changes by itself</Words>
      <Words x={w} y={foot + 20} end>more choices changed →</Words>
    </>
  )
}

const FIGURES = { opening: Opening, lives: Lives, world: SameWorld, trace: Trace, twice: Twice, answers: Answers }

/** One drawing in a box whose height comes from `className`; `label` says what it shows. */
export function BeliefFigure({ name, label, className }: { name: keyof typeof FIGURES; label: string; className: string }) {
  const box = useRef<HTMLDivElement>(null)
  const [size, setSize] = useState<[number, number]>()
  const moving = !useReducedMotion()
  useEffect(() => {
    const watch = new ResizeObserver(([entry]) => setSize([Math.round(entry.contentRect.width), Math.round(entry.contentRect.height)]))
    watch.observe(box.current!)
    return () => watch.disconnect()
  }, [])
  const Figure = FIGURES[name]
  return (
    <div ref={box} role="img" aria-label={label} className={className}>
      {size && (
        <svg width={size[0]} height={size[1]} aria-hidden className="block overflow-visible">
          <Figure w={size[0]} h={size[1]} moving={moving} />
        </svg>
      )}
    </div>
  )
}

/** The three signs and what they mean. */
export function BeliefKey() {
  return (
    <ul className="m-0 flex list-none flex-wrap gap-x-7 gap-y-1 p-0">
      {(['does not share the belief', 'holds the belief', 'acted on it'] as const).map((meaning, state) => (
        <li key={meaning} className="inline-flex items-center gap-1.5">
          <svg width="20" height="24" aria-hidden><Person x={9} y={23} s={9} state={state as State} /></svg>
          {meaning}
        </li>
      ))}
    </ul>
  )
}
