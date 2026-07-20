import { PERSONALITIES, TONE_HEX } from '../../data/personalities'
import { ENGINE } from '../../data/science'

/**
 * M2 in one picture: the six hand-built archetypes seed a generated
 * numeric population. Each participant walks a per-personality Markov
 * state machine, capital follows a power law (a few huge dots dominate),
 * and excess demand updates the simulated price. Zero LLM calls per step.
 */

const MONO = 'JetBrains Mono, monospace'
const SANS = 'Inter, sans-serif'

const CHIP_YS = [80, 130, 180, 230, 280, 330]

// Deterministic dot field — a seeded LCG, so the "population" renders
// identically on every load. Radii follow a Pareto-style inverse CDF
// (α ≈ 1.5): most dots are small, a handful are whales.
function makeDots() {
  let seed = 20260720
  const rand = () => {
    seed = (seed * 1664525 + 1013904223) % 4294967296
    return seed / 4294967296
  }
  const cumulative: { hex: string; upTo: number }[] = []
  let acc = 0
  for (const p of PERSONALITIES) {
    acc += p.population
    cumulative.push({ hex: TONE_HEX[p.tone], upTo: acc })
  }
  const dots: { x: number; y: number; r: number; hex: string }[] = []
  for (let row = 0; row < 9; row++) {
    for (let col = 0; col < 10; col++) {
      const x = 645 + col * 44 + (rand() - 0.5) * 22
      const y = 62 + row * 34 + (rand() - 0.5) * 18
      const r = Math.min(15, 1.8 * Math.pow(1 - rand() * 0.985, -1 / 1.5))
      const u = rand()
      const hex = (cumulative.find((c) => u <= c.upTo) ?? cumulative[cumulative.length - 1]).hex
      dots.push({ x, y, r, hex })
    }
  }
  // Draw whales last so small dots never sit on top of them.
  return dots.sort((a, b) => a.r - b.r)
}

const DOTS = makeDots()

const MARKOV_ROW_1 = ENGINE.markovStates.slice(0, 3)
const MARKOV_ROW_2 = ENGINE.markovStates.slice(3)

export function PopulationScale({ className = '' }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 1080 470"
      className={`h-auto w-full ${className}`}
      role="img"
      aria-label="Six behavioral archetypes seed a generated numeric population: each participant follows a per-personality Markov state machine, capital follows a Pareto power law so a few whales dominate, and excess demand updates the simulated price with no LLM calls"
    >
      {/* status pill */}
      <g transform="translate(10 12)">
        <rect width={132} height={20} rx={10} fill="#0b1220" stroke="#3b82f6" strokeOpacity={0.6} />
        <text x={66} y={14} fill="#60a5fa" fontSize={9.5} textAnchor="middle" fontFamily={MONO} fontWeight={700} letterSpacing="1">
          M2 · IN PROGRESS
        </text>
      </g>

      {/* ── the six seeds ── */}
      {PERSONALITIES.map((p, i) => {
        const y = CHIP_YS[i]
        const color = TONE_HEX[p.tone]
        return (
          <g key={p.id}>
            <path
              d={`M205,${y} C250,${y} 260,${170} 296,${158 + (i % 2) * 12}`}
              fill="none"
              stroke="#1f3355"
              strokeWidth={1.3}
            />
            <g transform={`translate(10 ${y - 16})`}>
              <rect width={195} height={32} rx={6} fill="#0f1a2e" stroke="#1f3355" />
              <rect width={3} height={32} rx={1.5} fill={color} />
              <text x={12} y={20} fill="#e8eefc" fontSize={11} fontFamily={SANS}>
                {p.label}
              </text>
              <text x={187} y={20} fill="#6b7f9e" fontSize={9.5} textAnchor="end" fontFamily={MONO}>
                {(p.population * 100).toFixed(0)}%
              </text>
            </g>
          </g>
        )
      })}
      <text x={10} y={378} fill="#6b7f9e" fontSize={9.5} fontFamily={MONO} letterSpacing="1">
        6 HAND-BUILT ARCHETYPES — SHIPPED
      </text>

      {/* ── population generator ── */}
      <g transform="translate(300 120)">
        <rect width={220} height={76} rx={7} fill="#0f1a2e" stroke="#1f3355" />
        <text x={16} y={28} fill="#6b7f9e" fontSize={9.5} fontFamily={MONO} letterSpacing="1">
          POPULATION GENERATOR
        </text>
        <text x={16} y={48} fill="#e8eefc" fontSize={11.5} fontFamily={SANS} fontWeight={500}>
          6 seeds → thousands of
        </text>
        <text x={16} y={64} fill="#e8eefc" fontSize={11.5} fontFamily={SANS} fontWeight={500}>
          simulated participants
        </text>
      </g>

      {/* markov ribbon: one loop per personality */}
      <text x={300} y={248} fill="#6b7f9e" fontSize={9.5} fontFamily={MONO}>
        one Markov transition matrix per personality:
      </text>
      {MARKOV_ROW_1.map((state, i) => (
        <g key={state} transform={`translate(${300 + i * 118} 262)`}>
          <rect width={106} height={24} rx={12} fill="#142238" stroke="#1f3355" />
          <text x={53} y={16} fill="#9fb0cc" fontSize={9.5} textAnchor="middle" fontFamily={MONO}>
            {state}
          </text>
          {i < 2 && <path d="M108,7.5 l7,4.5 -7,4.5 z" fill="#6b7f9e" />}
        </g>
      ))}
      {MARKOV_ROW_2.map((state, i) => (
        // Second row runs right-to-left so the cycle reads clockwise.
        <g key={state} transform={`translate(${300 + (2 - i) * 118} 308)`}>
          <rect width={106} height={24} rx={12} fill="#142238" stroke="#1f3355" />
          <text x={53} y={16} fill="#9fb0cc" fontSize={9.5} textAnchor="middle" fontFamily={MONO}>
            {state}
          </text>
          {i < 2 && <path d="M-9,16.5 l7,-4.5 v9 z" fill="#6b7f9e" transform="translate(7 -4.5)" />}
        </g>
      ))}
      {/* fomo → holding (down, right edge) and panic_sell → watching (up, left edge) */}
      <path d="M589,286 L589,304" stroke="#6b7f9e" strokeWidth={1.3} />
      <path d="M584.5,300 l4.5,6.5 4.5,-6.5 z" fill="#6b7f9e" />
      <path d="M317,308 L317,290" stroke="#6b7f9e" strokeWidth={1.3} />
      <path d="M312.5,294 l4.5,-6.5 4.5,6.5 z" fill="#6b7f9e" />

      {/* generator → population */}
      <path d="M520,158 L614,158" stroke="#1f3355" strokeWidth={2} />
      <path d="M608,152.5 l8,5.5 -8,5.5 z" fill="#3b82f6" />

      {/* ── the generated population ── */}
      {DOTS.map((d, i) => (
        <circle key={i} cx={d.x} cy={d.y} r={d.r} fill={d.hex} opacity={0.75} />
      ))}
      <text x={850} y={368} fill="#6b7f9e" fontSize={9.5} textAnchor="middle" fontFamily={MONO}>
        capital ~ Pareto α ≈ 1.5 — a few whales own most of the money
      </text>

      {/* ── bottom strip: price update + no LLM ── */}
      <line x1={10} y1={400} x2={1070} y2={400} stroke="#1f3355" strokeOpacity={0.6} />
      <text x={10} y={430} fill="#e8eefc" fontSize={14} fontFamily={MONO}>
        p(t+1) = p(t) · (1 + a(D − S)) + δ
      </text>
      <text x={10} y={450} fill="#6b7f9e" fontSize={9.5} fontFamily={MONO}>
        excess demand moves price · asymmetric up/down impact · noise keeps it honest
      </text>
      <g transform="translate(940 416)">
        <rect width={130} height={22} rx={11} fill="#0b1220" stroke="#22c55e" strokeOpacity={0.5} />
        <text x={65} y={15} fill="#22c55e" fontSize={9.5} textAnchor="middle" fontFamily={MONO} fontWeight={700}>
          0 LLM CALLS / STEP
        </text>
      </g>
    </svg>
  )
}
