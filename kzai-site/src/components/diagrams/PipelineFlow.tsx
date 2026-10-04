import type { ReactNode } from 'react'
import { archetypeHex } from '../../data/personalities'
import { STAGES } from '../../data/fullPipeline'
import type { PipelineStage } from '../../data/fullPipeline'
import type { Person } from '../../lib/api'

/**
 * The crowd chain for /technology, plan 019: prices, paper and sentiment
 * feed a wake step that marks wallets, fires reflexes and decides who looks
 * (no model); Round A (the early movers) and Round B (everyone else awake)
 * decide with up to four read-only tools and a validator; the ledger fills;
 * aggregation computes flows, the book and the payoff matrix; the verdict
 * is arithmetic with the belief balance beside it; the analyst note
 * explains afterwards. After the close, the evening groups write
 * tomorrow's feed, Sunday writes next week's beliefs, and the checklist
 * audit asks whether the old rule table would have agreed.
 *
 * Every stage is tagged LLM or MATH: the "no model votes" rule, drawn. The
 * dots are the live population — one per person, from the record — so the
 * diagram never carries a head count of its own.
 */

const MONO = 'JetBrains Mono, monospace'
const SANS = 'Helvetica Neue, Helvetica, Arial, sans-serif'

const PILL = {
  llm: { label: 'LLM', color: '#a4462b', w: 34 },
  math: { label: 'MATH', color: '#4a7c47', w: 38 },
  data: { label: 'DATA', color: '#8a887f', w: 38 },
  store: { label: 'STORE', color: '#8a887f', w: 44 },
} as const

function KindPill({ x, y, kind }: { x: number; y: number; kind: keyof typeof PILL }) {
  const { label, color, w } = PILL[kind]
  return (
    <g transform={`translate(${x} ${y})`}>
      <rect width={w} height={16} rx={8} fill="#f2f1ec" stroke={color} strokeOpacity={0.5} />
      <text x={w / 2} y={11.5} fill={color} fontSize={9.5} textAnchor="middle" fontFamily={MONO} fontWeight={700}>
        {label}
      </text>
    </g>
  )
}

function Box({
  x,
  y,
  w,
  h,
  stage,
  children,
}: {
  x: number
  y: number
  w: number
  h: number
  stage: PipelineStage
  children?: ReactNode
}) {
  return (
    <g transform={`translate(${x} ${y})`}>
      <rect width={w} height={h} fill="#faf9f4" stroke="#dcd8cc" />
      <text x={12} y={21} fill="#14140f" fontSize={12} fontFamily={SANS} fontWeight={500}>
        {stage.label}
      </text>
      <text x={12} y={36} fill="#8a887f" fontSize={9} fontFamily={MONO}>
        {stage.sub}
      </text>
      <KindPill x={w - PILL[stage.kind].w - 8} y={-8} kind={stage.kind} />
      {children}
    </g>
  )
}

function Note({ x, y, children, dim = false }: { x: number; y: number; children: string; dim?: boolean }) {
  return (
    <text x={x} y={y} fill={dim ? '#8a887f' : '#6b6a63'} fontSize={9.5} fontFamily={MONO}>
      {children}
    </text>
  )
}

function Arrow({ d, dashed = false }: { d: string; dashed?: boolean }) {
  return (
    <path d={d} fill="none" stroke="#dcd8cc" strokeWidth={1.5} strokeDasharray={dashed ? '4 5' : undefined} />
  )
}

function Head({ x, y, dir = 'right', color = '#a4462b' }: { x: number; y: number; dir?: 'right' | 'down' | 'up'; color?: string }) {
  if (dir === 'right') return <path d={`M${x},${y - 4.5} l6.5,4.5 -6.5,4.5 z`} fill={color} />
  if (dir === 'down') return <path d={`M${x - 4.5},${y} l4.5,6.5 4.5,-6.5 z`} fill={color} />
  return <path d={`M${x - 4.5},${y} l4.5,-6.5 4.5,6.5 z`} fill={color} />
}

function Dots({ people, x, y, perRow, r = 4 }: { people: Person[]; x: number; y: number; perRow: number; r?: number }) {
  const step = r * 2 + 4
  return (
    <>
      {people.map((p, i) => (
        <circle
          key={p.code}
          cx={x + (i % perRow) * step}
          cy={y + Math.floor(i / perRow) * step}
          r={r}
          fill={archetypeHex(p.archetype)}
          opacity={0.85}
        >
          <title>{p.code}</title>
        </circle>
      ))}
    </>
  )
}

// Column x positions
const IN_X = 10
const IN_W = 150
const WAKE_X = 196
const WAKE_W = 140
const A_X = 372
const A_W = 140
const B_X = 548
const B_W = 190
const LED_X = 774
const LED_W = 140
const AGG_X = 950
const AGG_W = 150
const OUT_X = 1136
const OUT_W = 194
const MID = 215

export function PipelineFlow({ people, className = '' }: { people?: Person[]; className?: string }) {
  const rows = people ?? []
  const hasRounds = rows.some((p) => p.round !== null)
  const roundA = hasRounds ? rows.filter((p) => p.round === 'A') : []
  const roundB = hasRounds ? rows.filter((p) => p.round !== 'A') : rows

  return (
    <svg
      viewBox="0 0 1340 580"
      className={`h-auto w-full ${className}`}
      role="img"
      aria-label="The crowd chain: prices, the daily newspaper and sentiment feed a wake step that marks wallets to market, fires reflexes and decides who looks, with no model call; Round A, the early movers, decide and post; Round B, everyone else awake, read them and decide with up to four read-only tools and a validator; the ledger fills under caps and fees; aggregation computes dollar flows, the market-maker book and the payoff matrix; the verdict is net flow against a margin with no model voting and the belief balance beside it; an analyst note explains afterwards; after the close the evening groups write tomorrow's feed, Sunday writes next week's beliefs and a checklist audit compares the day with the old rule table; everything is stored append-only"
    >
      {/* inputs */}
      <Box x={IN_X} y={84} w={IN_W} h={52} stage={STAGES.prices} />
      <Box x={IN_X} y={189} w={IN_W} h={52} stage={STAGES.newspaper} />
      <Box x={IN_X} y={294} w={IN_W} h={52} stage={STAGES.sentiment} />
      <Arrow d={`M${IN_X + IN_W},110 C180,110 180,${MID - 10} ${WAKE_X},${MID - 10}`} />
      <Arrow d={`M${IN_X + IN_W},${MID} L${WAKE_X},${MID}`} />
      <Arrow d={`M${IN_X + IN_W},320 C180,320 180,${MID + 10} ${WAKE_X},${MID + 10}`} />
      <Head x={WAKE_X - 6} y={MID} />

      {/* wake */}
      <Box x={WAKE_X} y={140} w={WAKE_W} h={150} stage={STAGES.wake}>
        <Note x={12} y={58}>yesterday’s wallet</Note>
        <Note x={12} y={72}>at today’s close</Note>
        <Note x={12} y={92}>stops · targets · DCA</Note>
        <Note x={12} y={106}>deposits land</Note>
        <Note x={12} y={126}>who looks today?</Note>
        <Note x={12} y={140} dim>
          0 model calls
        </Note>
      </Box>
      <Arrow d={`M${WAKE_X + WAKE_W},${MID} L${A_X},${MID}`} />
      <Head x={A_X - 6} y={MID} />

      {/* round A */}
      <Box x={A_X} y={140} w={A_W} h={150} stage={STAGES.roundA}>
        {roundA.length > 0 ? (
          <Dots people={roundA} x={20} y={62} perRow={10} r={4.5} />
        ) : (
          <Note x={12} y={64} dim>
            {people ? (hasRounds ? 'no early movers' : 'one round in this population') : 'dots load from the record'}
          </Note>
        )}
        <Note x={12} y={104}>feed leader · news</Note>
        <Note x={12} y={118}>traders · whales</Note>
        <Note x={12} y={138} dim>
          post · DM
        </Note>
      </Box>
      <Arrow d={`M${A_X + A_W},${MID} L${B_X},${MID}`} />
      <Head x={B_X - 6} y={MID} />

      {/* round B */}
      <Box x={B_X} y={140} w={B_W} h={150} stage={STAGES.roundB}>
        {roundB.length > 0 ? (
          <Dots people={roundB} x={18} y={58} perRow={14} r={4} />
        ) : (
          <Note x={12} y={64} dim>
            {people ? 'nobody else awake' : 'dots load from the record'}
          </Note>
        )}
        <Note x={12} y={104}>reads A the same day</Note>
        <Note x={12} y={118}>own voice · ≤ 4 read-only tools</Note>
        <Note x={12} y={138} dim>
          validator: quotes · numbers
        </Note>
      </Box>
      <Arrow d={`M${B_X + B_W},${MID} L${LED_X},${MID}`} />
      <Head x={LED_X - 6} y={MID} />

      {/* ledger */}
      <Box x={LED_X} y={165} w={LED_W} h={100} stage={STAGES.ledger}>
        <Note x={12} y={58}>money conserved</Note>
        <Note x={12} y={72}>deposits ≠ flow</Note>
        <Note x={12} y={90} dim>
          replays at $0
        </Note>
      </Box>
      <Arrow d={`M${LED_X + LED_W},${MID - 10} C930,${MID - 10} 930,110 ${AGG_X},110`} />
      <Arrow d={`M${LED_X + LED_W},${MID} L${AGG_X},${MID}`} />
      <Arrow d={`M${LED_X + LED_W},${MID + 10} C930,${MID + 10} 930,320 ${AGG_X},320`} />
      <Head x={AGG_X - 6} y={110} />
      <Head x={AGG_X - 6} y={MID} />
      <Head x={AGG_X - 6} y={320} />

      {/* aggregate column */}
      <Box x={AGG_X} y={84} w={AGG_W} h={52} stage={STAGES.aggregate} />
      <Box x={AGG_X} y={189} w={AGG_W} h={52} stage={STAGES.marketMaker} />
      <Box x={AGG_X} y={294} w={AGG_W} h={52} stage={STAGES.payoff} />
      <Arrow d={`M${AGG_X + AGG_W},110 C1118,110 1118,150 ${OUT_X},150`} />
      <Arrow d={`M${AGG_X + AGG_W},${MID} C1118,${MID} 1118,165 ${OUT_X},165`} />
      <Arrow d={`M${AGG_X + AGG_W},320 C1118,320 1118,180 ${OUT_X},180`} />
      <Head x={OUT_X - 6} y={165} />

      {/* verdict */}
      <Box x={OUT_X} y={124} w={OUT_W} h={96} stage={STAGES.verdict}>
        <Note x={12} y={56}>neutral unless |flow| clears it</Note>
        <Note x={12} y={70}>belief beside it · not counted</Note>
        <Note x={12} y={86} dim>
          no model votes
        </Note>
      </Box>

      {/* verdict → analyst note (one way) */}
      <Arrow d={`M${OUT_X + OUT_W / 2},220 L${OUT_X + OUT_W / 2},258`} />
      <Head x={OUT_X + OUT_W / 2} y={252} dir="down" />
      <Box x={OUT_X} y={266} w={OUT_W} h={66} stage={STAGES.analyst}>
        <Note x={12} y={56} dim>
          one-way · never feeds back
        </Note>
      </Box>

      {/* after the close */}
      <text x={A_X} y={372} fill="#8a887f" fontSize={9.5} fontFamily={MONO} letterSpacing="1.5">
        AFTER THE CLOSE
      </text>
      <Box x={A_X} y={392} w={190} h={64} stage={STAGES.evening}>
        <Note x={12} y={54} dim>
          words only · no orders
        </Note>
      </Box>
      <Box x={A_X + 226} y={392} w={176} h={64} stage={STAGES.reflect}>
        <Note x={12} y={54} dim>
          enters the prompt from Monday
        </Note>
      </Box>
      <Box x={LED_X + 30} y={392} w={176} h={64} stage={STAGES.audit}>
        <Note x={12} y={54} dim>
          rule_check per day · per person
        </Note>
      </Box>
      {/* ledger → audit */}
      <Arrow d={`M${LED_X + LED_W / 2},265 L${LED_X + LED_W / 2},384`} />
      <Head x={LED_X + LED_W / 2} y={378} dir="down" />
      {/* evening → tomorrow's Round A/B (dashed, up) */}
      <Arrow d={`M${A_X + 60},392 L${A_X + 60},296`} dashed />
      <Head x={A_X + 60} y={302} dir="up" color="#8a887f" />
      <text x={A_X + 66} y={345} fill="#8a887f" fontSize={9} fontFamily={MONO}>
        tomorrow’s feed
      </text>
      {/* reflect → Round B (dashed, up) */}
      <Arrow d={`M${A_X + 226 + 88},392 L${A_X + 226 + 88},296`} dashed />
      <Head x={A_X + 226 + 88} y={302} dir="up" color="#8a887f" />
      <text x={A_X + 226 + 94} y={345} fill="#8a887f" fontSize={9} fontFamily={MONO}>
        next week’s beliefs
      </text>

      {/* → store */}
      <Arrow d={`M${OUT_X + OUT_W / 2},332 L${OUT_X + OUT_W / 2},392`} />
      <Head x={OUT_X + OUT_W / 2} y={386} dir="down" />
      <Arrow d={`M${LED_X + 30 + 176},424 L${OUT_X},424`} dashed />
      <g transform={`translate(${OUT_X} 398)`}>
        <rect width={OUT_W} height={58} fill="#f2f1ec" stroke="#dcd8cc" strokeDasharray="3 6" />
        <text x={12} y={21} fill="#14140f" fontSize={10} fontFamily={MONO}>
          {STAGES.store.label}
        </text>
        <text x={12} y={37} fill="#8a887f" fontSize={9} fontFamily={MONO}>
          {STAGES.store.sub} · beliefs · tool calls
        </text>
        <text x={12} y={50} fill="#8a887f" fontSize={9} fontFamily={MONO}>
          tomorrow’s wallets
        </text>
        <KindPill x={OUT_W - PILL.store.w - 8} y={-8} kind="store" />
      </g>

      {/* store → tomorrow's wake (dashed return path along the bottom) */}
      <path
        d={`M${OUT_X + OUT_W / 2},456 L${OUT_X + OUT_W / 2},484 L${WAKE_X + WAKE_W / 2},484 L${WAKE_X + WAKE_W / 2},296`}
        fill="none"
        stroke="#dcd8cc"
        strokeWidth={1.5}
        strokeDasharray="4 5"
      />
      <path d={`M${WAKE_X + WAKE_W / 2 - 4.5},302 l4.5,-6.5 4.5,6.5 z`} fill="#8a887f" />
      <text x={WAKE_X + WAKE_W / 2 + 8} y={506} fill="#8a887f" fontSize={9.5} fontFamily={MONO}>
        newest row per person = tomorrow’s wallet, memory and standing orders
      </text>
      <text x={670} y={548} fill="#8a887f" fontSize={9.5} textAnchor="middle" fontFamily={MONO}>
        {people
          ? `one dot per person from the record · ${rows.length} people${hasRounds ? ` · ${roundA.length} in Round A` : ''}`
          : 'one dot per person, from the record'}
      </text>
    </svg>
  )
}
