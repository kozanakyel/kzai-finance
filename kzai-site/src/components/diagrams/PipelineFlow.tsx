import type { ReactNode } from 'react'
import { ARCHETYPES, archetypeHex } from '../../data/personalities'
import { STAGES } from '../../data/fullPipeline'
import type { PipelineStage } from '../../data/fullPipeline'

/**
 * The crowd chain for /technology: prices, paper and sentiment feed a
 * mark-to-market step, 36 persona calls return orders, the ledger fills
 * them, aggregation computes flows, the market-maker book and the payoff
 * matrix, the verdict is arithmetic, and one analyst call explains it
 * afterwards — drawn with a one-way arrow, because it never feeds back.
 *
 * Every stage is tagged LLM or MATH: the "no model votes" rule, drawn.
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
      <text x={14} y={22} fill="#14140f" fontSize={12} fontFamily={SANS} fontWeight={500}>
        {stage.label}
      </text>
      <text x={14} y={38} fill="#8a887f" fontSize={9.5} fontFamily={MONO}>
        {stage.sub}
      </text>
      <KindPill x={w - PILL[stage.kind].w - 8} y={-8} kind={stage.kind} />
      {children}
    </g>
  )
}

function Arrow({ d, dashed = false }: { d: string; dashed?: boolean }) {
  return (
    <path d={d} fill="none" stroke="#dcd8cc" strokeWidth={1.5} strokeDasharray={dashed ? '4 5' : undefined} />
  )
}

function Head({ x, y, dir = 'right', color = '#a4462b' }: { x: number; y: number; dir?: 'right' | 'down'; color?: string }) {
  return dir === 'right' ? (
    <path d={`M${x},${y - 4.5} l6.5,4.5 -6.5,4.5 z`} fill={color} />
  ) : (
    <path d={`M${x - 4.5},${y} l4.5,6.5 4.5,-6.5 z`} fill={color} />
  )
}

// Column x positions
const IN_X = 10
const IN_W = 170
const MTM_X = 222
const MTM_W = 140
const P_X = 404
const P_W = 190
const LED_X = 636
const LED_W = 150
const AGG_X = 828
const AGG_W = 170
const OUT_X = 1040
const OUT_W = 190

export function PipelineFlow({ className = '' }: { className?: string }) {
  // 36 dots: head counts follow the live population's shares (11/9/7/5/3/1).
  const COUNTS = [11, 9, 7, 5, 3, 1]
  const dots: { color: string }[] = []
  ARCHETYPES.forEach((a, i) => {
    for (let k = 0; k < COUNTS[i]; k += 1) dots.push({ color: archetypeHex(a.id) })
  })

  return (
    <svg
      viewBox="0 0 1240 440"
      className={`h-auto w-full ${className}`}
      role="img"
      aria-label="The crowd chain: prices, the daily newspaper and sentiment feed a mark-to-market step; 36 persona calls each return one order; the ledger fills them under caps and fees; aggregation computes dollar flows, the market-maker book and the payoff matrix; the verdict is net flow against a margin with no model voting; an analyst note explains the numbers afterwards and never feeds back; everything is stored append-only"
    >
      {/* inputs */}
      <Box x={IN_X} y={84} w={IN_W} h={52} stage={STAGES.prices} />
      <Box x={IN_X} y={189} w={IN_W} h={52} stage={STAGES.newspaper} />
      <Box x={IN_X} y={294} w={IN_W} h={52} stage={STAGES.sentiment} />
      <Arrow d={`M${IN_X + IN_W},110 C205,110 205,205 ${MTM_X},205`} />
      <Arrow d={`M${IN_X + IN_W},215 L${MTM_X},215`} />
      <Arrow d={`M${IN_X + IN_W},320 C205,320 205,225 ${MTM_X},225`} />
      <Head x={MTM_X - 6} y={215} />

      {/* mark to market */}
      <Box x={MTM_X} y={165} w={MTM_W} h={100} stage={STAGES.mtm}>
        <text x={14} y={60} fill="#6b6a63" fontSize={9.5} fontFamily={MONO}>
          yesterday's wallet
        </text>
        <text x={14} y={74} fill="#6b6a63" fontSize={9.5} fontFamily={MONO}>
          at today's close
        </text>
        <text x={14} y={90} fill="#8a887f" fontSize={9.5} fontFamily={MONO}>
          0 model calls
        </text>
      </Box>
      <Arrow d={`M${MTM_X + MTM_W},215 L${P_X},215`} />
      <Head x={P_X - 6} y={215} />

      {/* 36 persona calls */}
      <Box x={P_X} y={140} w={P_W} h={150} stage={STAGES.personas}>
        {dots.map((d, i) => (
          <circle
            key={i}
            cx={20 + (i % 12) * 14}
            cy={62 + Math.floor(i / 12) * 14}
            r={4.5}
            fill={d.color}
            opacity={0.85}
          />
        ))}
        <text x={14} y={122} fill="#6b6a63" fontSize={9.5} fontFamily={MONO}>
          one question each, in character
        </text>
        <text x={14} y={136} fill="#8a887f" fontSize={9.5} fontFamily={MONO}>
          four models · stratified per cohort
        </text>
      </Box>
      <Arrow d={`M${P_X + P_W},215 L${LED_X},215`} />
      <Head x={LED_X - 6} y={215} />
      <text x={(P_X + P_W + LED_X) / 2} y={207} fill="#8a887f" fontSize={9.5} textAnchor="middle" fontFamily={MONO}>
        36 orders
      </text>

      {/* ledger */}
      <Box x={LED_X} y={165} w={LED_W} h={100} stage={STAGES.ledger}>
        <text x={14} y={60} fill="#6b6a63" fontSize={9.5} fontFamily={MONO}>
          money conserved
        </text>
        <text x={14} y={74} fill="#6b6a63" fontSize={9.5} fontFamily={MONO}>
          wallet after → stored
        </text>
        <text x={14} y={90} fill="#8a887f" fontSize={9.5} fontFamily={MONO}>
          replays at $0
        </text>
      </Box>
      <Arrow d={`M${LED_X + LED_W},205 C805,205 805,110 ${AGG_X},110`} />
      <Arrow d={`M${LED_X + LED_W},215 L${AGG_X},215`} />
      <Arrow d={`M${LED_X + LED_W},225 C805,225 805,320 ${AGG_X},320`} />
      <Head x={AGG_X - 6} y={110} />
      <Head x={AGG_X - 6} y={215} />
      <Head x={AGG_X - 6} y={320} />

      {/* aggregate column */}
      <Box x={AGG_X} y={84} w={AGG_W} h={52} stage={STAGES.aggregate} />
      <Box x={AGG_X} y={189} w={AGG_W} h={52} stage={STAGES.marketMaker} />
      <Box x={AGG_X} y={294} w={AGG_W} h={52} stage={STAGES.payoff} />
      <Arrow d={`M${AGG_X + AGG_W},110 C1020,110 1020,150 ${OUT_X},150`} />
      <Arrow d={`M${AGG_X + AGG_W},215 C1020,215 1020,165 ${OUT_X},165`} />
      <Arrow d={`M${AGG_X + AGG_W},320 C1020,320 1020,180 ${OUT_X},180`} />
      <Head x={OUT_X - 6} y={165} />

      {/* verdict */}
      <Box x={OUT_X} y={124} w={OUT_W} h={84} stage={STAGES.verdict}>
        <text x={14} y={58} fill="#6b6a63" fontSize={9.5} fontFamily={MONO}>
          neutral unless |flow| clears it
        </text>
        <text x={14} y={72} fill="#8a887f" fontSize={9.5} fontFamily={MONO}>
          no model votes
        </text>
      </Box>

      {/* verdict → analyst note (one way) */}
      <Arrow d={`M${OUT_X + OUT_W / 2},208 L${OUT_X + OUT_W / 2},246`} />
      <Head x={OUT_X + OUT_W / 2} y={240} dir="down" />
      <Box x={OUT_X} y={254} w={OUT_W} h={66} stage={STAGES.analyst}>
        <text x={14} y={56} fill="#8a887f" fontSize={9.5} fontFamily={MONO}>
          one-way · never feeds back
        </text>
      </Box>

      {/* → store */}
      <Arrow d={`M${OUT_X + OUT_W / 2},320 L${OUT_X + OUT_W / 2},362`} />
      <Head x={OUT_X + OUT_W / 2} y={356} dir="down" />
      <g transform={`translate(${OUT_X} 370)`}>
        <rect width={OUT_W} height={52} fill="#f2f1ec" stroke="#dcd8cc" strokeDasharray="3 6" />
        <text x={14} y={22} fill="#14140f" fontSize={11} fontFamily={MONO}>
          {STAGES.store.label}
        </text>
        <text x={14} y={38} fill="#8a887f" fontSize={9.5} fontFamily={MONO}>
          {STAGES.store.sub} · tomorrow's wallets
        </text>
        <KindPill x={OUT_W - PILL.store.w - 8} y={-8} kind="store" />
      </g>

      {/* store → tomorrow's mark to market (dashed return path along the bottom) */}
      <path
        d={`M${OUT_X},396 L${MTM_X + MTM_W / 2},396 L${MTM_X + MTM_W / 2},272`}
        fill="none"
        stroke="#dcd8cc"
        strokeWidth={1.5}
        strokeDasharray="4 5"
      />
      <path d={`M${MTM_X + MTM_W / 2 - 4.5},278 l4.5,-6.5 4.5,6.5 z`} fill="#8a887f" />
      <text x={(OUT_X + MTM_X) / 2} y={412} fill="#8a887f" fontSize={9.5} textAnchor="middle" fontFamily={MONO}>
        newest row per person = tomorrow's wallet and journal
      </text>
    </svg>
  )
}
