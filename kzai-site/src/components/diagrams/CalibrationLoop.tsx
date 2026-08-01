import { GA } from '../../data/science'

/**
 * M3 in one picture: a genetic algorithm breeds engine parameter sets,
 * scores each one by how statistically real its simulated market looks
 * against actual BTC, and only releases a winner that also survives a
 * walk-forward test on data it never trained on.
 */

const MONO = 'JetBrains Mono, monospace'
const SANS = 'Inter, sans-serif'

function Node({
  x,
  y,
  w,
  h,
  title,
  lines,
  titleColor = '#eef0fb',
}: {
  x: number
  y: number
  w: number
  h: number
  title: string
  lines: string[]
  titleColor?: string
}) {
  return (
    <g transform={`translate(${x} ${y})`}>
      <rect width={w} height={h} rx={7} fill="#121732" stroke="#272d55" />
      <text x={16} y={26} fill={titleColor} fontSize={12.5} fontFamily={SANS} fontWeight={500}>
        {title}
      </text>
      {lines.map((line, i) => (
        <text key={line} x={16} y={44 + i * 15} fill="#6d7299" fontSize={9.5} fontFamily={MONO}>
          {line}
        </text>
      ))}
    </g>
  )
}

function Head({ x, y, dir }: { x: number; y: number; dir: 'right' | 'left' | 'down' | 'up' }) {
  const d = {
    right: `M${x},${y - 4.5} l6.5,4.5 -6.5,4.5 z`,
    left: `M${x},${y - 4.5} l-6.5,4.5 6.5,4.5 z`,
    down: `M${x - 4.5},${y} l4.5,6.5 4.5,-6.5 z`,
    up: `M${x - 4.5},${y} l4.5,-6.5 4.5,6.5 z`,
  }[dir]
  return <path d={d} fill="#6366f1" />
}

export function CalibrationLoop({ className = '' }: { className?: string }) {
  const { params } = GA
  return (
    <svg
      viewBox="0 0 1080 545"
      className={`h-auto w-full ${className}`}
      role="img"
      aria-label="Genetic-algorithm calibration loop: parameter sets run through the population engine, their simulated markets are scored against real BTC statistics, GA operators breed the next generation, and the final winner must pass a walk-forward check on unseen data"
    >
      {/* status pill */}
      <g transform="translate(10 12)">
        <rect width={110} height={20} rx={10} fill="#0a0d1f" stroke="#22c55e" strokeOpacity={0.6} />
        <text x={55} y={14} fill="#22c55e" fontSize={9.5} textAnchor="middle" fontFamily={MONO} fontWeight={700} letterSpacing="1">
          M3 · SHIPPED
        </text>
      </g>

      {/* ghost stack behind the engine node — 10 replications per θ */}
      <rect x={442} y={72} width={250} height={74} rx={7} fill="#121732" stroke="#272d55" strokeOpacity={0.5} />
      <rect x={436} y={66} width={250} height={74} rx={7} fill="#121732" stroke="#272d55" strokeOpacity={0.7} />

      <Node
        x={70}
        y={60}
        w={250}
        h={74}
        title="Parameter set θ"
        lines={['~15 bounded genes', 'shares · transitions · herding · noise']}
      />
      <Node
        x={430}
        y={60}
        w={250}
        h={74}
        title="Population engine"
        lines={[`${params.replications} independent replications`, 'milliseconds per run · no LLM']}
      />
      <Node
        x={790}
        y={60}
        w={220}
        h={74}
        title="Stylized-facts report"
        lines={['(model)']}
      />

      {/* the real-world yardstick */}
      <Node
        x={430}
        y={168}
        w={250}
        h={54}
        title="Real BTC — window A"
        lines={['→ stylized-facts report (real)']}
      />
      <path d="M680,195 C740,195 770,225 790,248" fill="none" stroke="#272d55" strokeWidth={1.5} />
      <Head x={787} y={245} dir="right" />

      <Node
        x={760}
        y={250}
        w={280}
        h={84}
        title="fitness = Σ wᵢ(model − real)²"
        lines={['→ minimize', 'smaller distance = more realistic market']}
      />
      <Node
        x={70}
        y={250}
        w={280}
        h={84}
        title="GA operators"
        lines={[
          `tournament k=${params.tournamentK} · crossover ${params.crossover} · mutation ${params.mutation} · elitism ${params.elitism}`,
          `population ${params.populationSize} parameter sets · warm start`,
        ]}
      />

      {/* loop arrows (clockwise) */}
      <path d="M320,97 L424,97" stroke="#272d55" strokeWidth={1.5} />
      <Head x={421} y={97} dir="right" />
      <path d="M680,97 L784,97" stroke="#272d55" strokeWidth={1.5} />
      <Head x={781} y={97} dir="right" />
      <path d="M900,134 L900,244" stroke="#272d55" strokeWidth={1.5} />
      <Head x={900} y={241} dir="down" />
      <path d="M760,292 L356,292" stroke="#272d55" strokeWidth={1.5} />
      <Head x={359} y={292} dir="left" />
      <path d="M210,250 L210,140" stroke="#272d55" strokeWidth={1.5} />
      <Head x={210} y={143} dir="up" />
      <text x={190} y={200} fill="#6d7299" fontSize={9.5} textAnchor="end" fontFamily={MONO}>
        next generation
      </text>

      {/* exit: fitness → walk-forward gate → calibrated θ */}
      <path d="M900,334 L900,384" stroke="#272d55" strokeWidth={1.5} />
      <Head x={900} y={381} dir="down" />
      <text x={912} y={364} fill="#6d7299" fontSize={9.5} fontFamily={MONO}>
        best θ
      </text>

      {/* gate: double border */}
      <g transform="translate(700 388)">
        <rect x={-5} y={-5} width={350} height={84} rx={10} fill="none" stroke="#272d55" />
        <rect width={340} height={74} rx={7} fill="#121732" stroke="#f59e0b" strokeOpacity={0.45} />
        <text x={16} y={26} fill="#eef0fb" fontSize={12.5} fontFamily={SANS} fontWeight={500}>
          Walk-forward check — most recent 150 closes
        </text>
        <text x={16} y={46} fill="#6d7299" fontSize={9.5} fontFamily={MONO}>
          data the winner has never seen · fresh seeds
        </text>
        <text x={16} y={62} fill="#f59e0b" fontSize={9.5} fontFamily={MONO}>
          wins in-sample only ⇒ rejected
        </text>
      </g>

      <path d="M870,467 L870,497" stroke="#272d55" strokeWidth={1.5} />
      <Head x={870} y={494} dir="down" />
      <g transform="translate(760 500)">
        <rect width={220} height={36} rx={7} fill="#121732" stroke="#22c55e" strokeOpacity={0.5} />
        <text x={110} y={23} fill="#22c55e" fontSize={12} textAnchor="middle" fontFamily={MONO} fontWeight={700}>
          calibrated θ
        </text>
      </g>

      {/* footnote inside the loop's empty corner */}
      <text x={70} y={380} fill="#6d7299" fontSize={9.5} fontFamily={MONO}>
        {`gene examples: ${GA.geneExamples}`}
      </text>
    </svg>
  )
}
