import { PERSONALITIES, TONE_HEX } from '../../data/personalities'
import { STAGES, VOTE_WEIGHTS } from '../../data/fullPipeline'

/**
 * The complete daily chain for /technology: newspaper + snapshot feed a
 * scenario oracle, six personality agents react, a pure-math population
 * step aggregates them, market-maker and game-theory layers interrogate
 * the result, and a weighted vote produces the verdict.
 *
 * Every stage is tagged LLM or NO LLM — the "math layers never call an
 * LLM" rule, drawn instead of claimed. The six agent chips and the
 * pressure hub deliberately echo the hero diagram.
 */

const AGENT_X = 455
const AGENT_W = 165
const AGENT_YS = [130, 164, 198, 232, 266, 300]
const HUB_X = 730
const HUB_Y = 215
const HUB_R = 44

const MONO = 'JetBrains Mono, monospace'
const SANS = 'Helvetica Neue, Helvetica, Arial, sans-serif'

/**
 * Marks what a stage IS, not what technology sits inside it: AGENT for the
 * reasoning agents (one LLM call each), MATH for the deterministic ones.
 * The math stages are agents too — they just never call a language model,
 * which the section caption spells out.
 */
const PILL = {
  agent: { label: 'AGENT', color: '#a4462b', w: 42 },
  math: { label: 'MATH', color: '#4a7c47', w: 38 },
} as const

function KindPill({ x, y, kind }: { x: number; y: number; kind: keyof typeof PILL }) {
  const { label, color, w } = PILL[kind]
  return (
    <g transform={`translate(${x} ${y})`}>
      <rect width={w} height={16} rx={8} fill="#f2f1ec" stroke={color} strokeOpacity={0.5} />
      <text
        x={w / 2}
        y={11.5}
        fill={color}
        fontSize={9.5}
        textAnchor="middle"
        fontFamily={MONO}
        fontWeight={700}
      >
        {label}
      </text>
    </g>
  )
}

function Arrow({ d, color = '#dcd8cc' }: { d: string; color?: string }) {
  return <path d={d} fill="none" stroke={color} strokeWidth={1.5} />
}

function Head({ x, y, color = '#a4462b' }: { x: number; y: number; color?: string }) {
  return <path d={`M${x},${y - 4.5} l6.5,4.5 -6.5,4.5 z`} fill={color} />
}

export function PipelineFlow({ className = '' }: { className?: string }) {
  const oracleBars = [
    { label: 'bull', p: 0.45 },
    { label: 'base', p: 0.3 },
    { label: 'bear', p: 0.25 },
  ]
  return (
    <svg
      viewBox="0 0 1240 430"
      className={`h-auto w-full ${className}`}
      role="img"
      aria-label="Full daily pipeline: a six-source newspaper and a market snapshot feed a scenario oracle, six personality agents, a capital-weighted population aggregation, then market-maker and game-theory analysis, combined by weighted vote into one simulation result"
    >
      <defs>
        <linearGradient id="pf-arc" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#a4462b" />
          <stop offset="100%" stopColor="#4a7c47" />
        </linearGradient>
      </defs>

      {/* ── inputs ── */}
      {[
        { stage: STAGES.newspaper, cy: 150 },
        { stage: STAGES.snapshot, cy: 280 },
      ].map(({ stage, cy }) => (
        <g key={stage.id} transform={`translate(10 ${cy - 26})`}>
          <rect width={180} height={52} rx={7} fill="#faf9f4" stroke="#dcd8cc" />
          <text x={14} y={22} fill="#14140f" fontSize={12} fontFamily={SANS} fontWeight={500}>
            {stage.label}
          </text>
          <text x={14} y={39} fill="#8a887f" fontSize={9.5} fontFamily={MONO}>
            {stage.sub}
          </text>
        </g>
      ))}
      <Arrow d="M190,150 C215,150 220,190 240,196" />
      <Arrow d="M190,280 C215,280 220,240 240,234" />
      <Head x={234} y={196} />
      <Head x={234} y={234} />

      {/* ── scenario oracle ── */}
      <g transform="translate(240 155)">
        <rect width={165} height={120} rx={7} fill="#faf9f4" stroke="#dcd8cc" />
        <text x={14} y={24} fill="#14140f" fontSize={12} fontFamily={SANS} fontWeight={500}>
          {STAGES.oracle.label}
        </text>
        <text x={14} y={40} fill="#8a887f" fontSize={9.5} fontFamily={MONO}>
          {STAGES.oracle.sub}
        </text>
        {oracleBars.map((b, i) => (
          <g key={b.label} transform={`translate(14 ${56 + i * 19})`}>
            <text x={0} y={9} fill="#6b6a63" fontSize={9.5} fontFamily={MONO}>
              {b.label}
            </text>
            <rect x={36} y={2} width={100} height={7} rx={3.5} fill="#eceae1" />
            <rect x={36} y={2} width={100 * b.p} height={7} rx={3.5} fill="#a4462b" opacity={0.8} />
            <text x={142} y={9} fill="#8a887f" fontSize={9.5} fontFamily={MONO}>
              {b.p.toFixed(2)}
            </text>
          </g>
        ))}
        <KindPill x={109} y={-8} kind="agent" />
      </g>

      {/* oracle → agents fan */}
      {AGENT_YS.map((y) => (
        <Arrow key={`fan-${y}`} d={`M405,215 C428,215 432,${y} ${AGENT_X},${y}`} />
      ))}

      {/* oracle bypass arcs — scenarios also reach MM and GT */}
      <path
        d="M322,155 C450,55 700,55 855,118"
        fill="none"
        stroke="#dcd8cc"
        strokeWidth={1.5}
        strokeDasharray="4 5"
      />
      <path
        d="M322,275 C450,378 700,378 855,312"
        fill="none"
        stroke="#dcd8cc"
        strokeWidth={1.5}
        strokeDasharray="4 5"
      />
      <Head x={849} y={120} color="#8a887f" />
      <Head x={849} y={310} color="#8a887f" />

      {/* ── six agents ── */}
      <KindPill x={AGENT_X + AGENT_W - 42} y={84} kind="agent" />
      <text
        x={AGENT_X}
        y={116}
        fill="#8a887f"
        fontSize={9.5}
        fontFamily={MONO}
        letterSpacing="1"
      >
        6 PERSONALITIES · PARALLEL
      </text>
      {PERSONALITIES.map((p, i) => {
        const y = AGENT_YS[i]
        const color = TONE_HEX[p.tone]
        return (
          <g key={p.id}>
            {/* agent → hub, width ∝ capital share (hero rhyme) */}
            <path
              d={`M${AGENT_X + AGENT_W},${y} C${AGENT_X + AGENT_W + 40},${y} ${HUB_X - 90},${HUB_Y} ${HUB_X - HUB_R - 12},${HUB_Y}`}
              fill="none"
              stroke={color}
              strokeWidth={1 + p.capital * 10}
              strokeOpacity={0.5}
            />
            <g transform={`translate(${AGENT_X} ${y - 13})`}>
              <rect width={AGENT_W} height={26} rx={5} fill="#faf9f4" stroke="#dcd8cc" />
              <rect width={3} height={26} rx={1.5} fill={color} />
              <text x={11} y={17} fill="#14140f" fontSize={10.5} fontFamily={SANS}>
                {p.label}
              </text>
              <text
                x={AGENT_W - 8}
                y={17}
                fill={color}
                fontSize={10}
                textAnchor="end"
                fontFamily={MONO}
                fontWeight={700}
              >
                {(p.capital * 100).toFixed(0)}%
              </text>
            </g>
          </g>
        )
      })}

      {/* ── population pressure hub ── */}
      <circle cx={HUB_X} cy={HUB_Y} r={HUB_R + 10} fill="#f2f1ec" stroke="#dcd8cc" strokeDasharray="3 6" />
      <circle cx={HUB_X} cy={HUB_Y} r={HUB_R} fill="#faf9f4" stroke="#dcd8cc" />
      <circle
        cx={HUB_X}
        cy={HUB_Y}
        r={HUB_R}
        fill="none"
        stroke="url(#pf-arc)"
        strokeWidth={3.5}
        strokeLinecap="round"
        strokeDasharray={`${2 * Math.PI * HUB_R * 0.62} ${2 * Math.PI * HUB_R}`}
        transform={`rotate(-90 ${HUB_X} ${HUB_Y})`}
      />
      <text x={HUB_X} y={HUB_Y - 14} fill="#8a887f" fontSize={9.5} textAnchor="middle" fontFamily={MONO} letterSpacing="1">
        PRESSURE
      </text>
      <text x={HUB_X} y={HUB_Y + 8} fill="#14140f" fontSize={19} textAnchor="middle" fontFamily={MONO} fontWeight={700}>
        0.62
      </text>
      <text x={HUB_X} y={HUB_Y + 24} fill="#8a887f" fontSize={9.5} textAnchor="middle" fontFamily={MONO}>
        buy
      </text>
      <KindPill x={HUB_X - 19} y={HUB_Y + HUB_R + 16} kind="math" />
      <text
        x={HUB_X}
        y={HUB_Y + HUB_R + 48}
        fill="#8a887f"
        fontSize={9.5}
        textAnchor="middle"
        fontFamily={MONO}
      >
        {STAGES.population.sub}
      </text>

      {/* hub → MM / GT */}
      <Arrow d={`M${HUB_X + 28},${HUB_Y - 34} C${HUB_X + 60},${HUB_Y - 55} 800,150 830,150`} />
      <Arrow d={`M${HUB_X + 28},${HUB_Y + 34} C${HUB_X + 60},${HUB_Y + 55} 800,280 830,280`} />
      <Head x={824} y={150} />
      <Head x={824} y={280} />

      {/* ── market maker / game theorist ── */}
      {[
        { stage: STAGES.marketMaker, cy: 150 },
        { stage: STAGES.gameTheorist, cy: 280 },
      ].map(({ stage, cy }) => (
        <g key={stage.id} transform={`translate(830 ${cy - 32})`}>
          <rect width={185} height={64} rx={7} fill="#faf9f4" stroke="#dcd8cc" />
          <text x={14} y={26} fill="#14140f" fontSize={12.5} fontFamily={SANS} fontWeight={500}>
            {stage.label}
          </text>
          <text x={14} y={45} fill="#8a887f" fontSize={9.5} fontFamily={MONO}>
            {stage.sub}
          </text>
          <KindPill x={129} y={-8} kind="agent" />
        </g>
      ))}

      {/* three weighted edges → verdict */}
      <Arrow d="M1015,150 C1040,150 1050,175 1075,185" />
      <Arrow d={`M${HUB_X + HUB_R + 10},215 L1075,215`} />
      <Arrow d="M1015,280 C1040,280 1050,255 1075,245" />
      <Head x={1069} y={185} />
      <Head x={1069} y={215} />
      <Head x={1069} y={245} />
      <text x={1042} y={158} fill="#6b6a63" fontSize={10} fontFamily={MONO} fontWeight={700} textAnchor="middle">
        {(VOTE_WEIGHTS.marketMaker * 100).toFixed(0)}%
      </text>
      <text x={935} y={207} fill="#6b6a63" fontSize={10} fontFamily={MONO} fontWeight={700} textAnchor="middle">
        {(VOTE_WEIGHTS.population * 100).toFixed(0)}%
      </text>
      <text x={1042} y={276} fill="#6b6a63" fontSize={10} fontFamily={MONO} fontWeight={700} textAnchor="middle">
        {(VOTE_WEIGHTS.gameTheory * 100).toFixed(0)}%
      </text>

      {/* ── verdict card ── */}
      <g transform="translate(1075 130)">
        <rect width={155} height={170} rx={9} fill="#faf9f4" stroke="#dcd8cc" />
        <text x={14} y={24} fill="#8a887f" fontSize={9.5} fontFamily={MONO} letterSpacing="1">
          SIMULATION RESULT
        </text>
        <text x={14} y={54} fill="#4a7c47" fontSize={19} fontFamily="Instrument Serif, Georgia, serif" fontWeight={400}>
          bullish
        </text>
        <text x={14} y={72} fill="#8a887f" fontSize={9.5} fontFamily={MONO}>
          confidence 0.71
        </text>
        <line x1={14} y1={86} x2={141} y2={86} stroke="#dcd8cc" />
        <text x={14} y={106} fill="#6b6a63" fontSize={9.5} fontFamily={MONO}>
          invalidation
        </text>
        <text x={14} y={121} fill="#a4462b" fontSize={10.5} fontFamily={MONO}>
          close &lt; $58.2k
        </text>
        <KindPill x={14} y={138} kind="math" />
      </g>
    </svg>
  )
}
