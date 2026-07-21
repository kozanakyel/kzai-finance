import { PERSONALITIES, TONE_HEX } from '../../data/personalities'

/**
 * The site's signature visual: six archetypes feeding a capital-weighted
 * pressure hub, which resolves into a bias verdict.
 *
 * The stroke width of each flow line is proportional to that archetype's
 * capital share — which is the whole argument. The Whale is 3% of the
 * participants and the thickest line on the diagram.
 */

const NODE_W = 236
const NODE_H = 46
const ROW_Y = [40, 118, 196, 274, 352, 430]
const HUB_X = 500
const HUB_Y = 235
const HUB_R = 66

export function PressureHub({ className = '' }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 980 470"
      className={`h-auto w-full ${className}`}
      role="img"
      aria-label="Six behavioral archetypes feeding a capital-weighted market pressure hub that resolves into a bias verdict"
    >
      <defs>
        <linearGradient id="hub-arc" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#6366f1" />
          <stop offset="100%" stopColor="#22c55e" />
        </linearGradient>
      </defs>

      {/* flow lines — width ∝ capital share */}
      {PERSONALITIES.map((p, i) => {
        const y = ROW_Y[i]
        const color = TONE_HEX[p.tone]
        return (
          <path
            key={`flow-${p.id}`}
            d={`M${NODE_W + 8},${y} C${NODE_W + 90},${y} ${HUB_X - 160},${HUB_Y} ${HUB_X - HUB_R - 4},${HUB_Y}`}
            fill="none"
            stroke={color}
            strokeWidth={1 + p.capital * 14}
            strokeOpacity={0.5}
          />
        )
      })}

      {/* archetype nodes */}
      {PERSONALITIES.map((p, i) => {
        const y = ROW_Y[i]
        const color = TONE_HEX[p.tone]
        return (
          <g key={p.id} transform={`translate(8 ${y - NODE_H / 2})`}>
            <rect
              width={NODE_W}
              height={NODE_H}
              rx={7}
              fill="#121732"
              stroke="#272d55"
            />
            <rect width={3} height={NODE_H} rx={1.5} fill={color} />
            <text
              x={16}
              y={20}
              fill="#eef0fb"
              fontSize={13}
              fontFamily="Inter, sans-serif"
              fontWeight={500}
            >
              {p.label}
            </text>
            <text
              x={16}
              y={36}
              fill="#6d7299"
              fontSize={11}
              fontFamily="JetBrains Mono, monospace"
            >
              {(p.population * 100).toFixed(0)}% of people
            </text>
            <text
              x={NODE_W - 14}
              y={30}
              fill={color}
              fontSize={14}
              textAnchor="end"
              fontFamily="JetBrains Mono, monospace"
              fontWeight={700}
            >
              {(p.capital * 100).toFixed(0)}%
            </text>
          </g>
        )
      })}

      {/* hub */}
      <circle
        cx={HUB_X}
        cy={HUB_Y}
        r={HUB_R + 14}
        fill="#0a0d1f"
        stroke="#272d55"
        strokeDasharray="3 6"
      />
      <circle cx={HUB_X} cy={HUB_Y} r={HUB_R} fill="#121732" stroke="#272d55" />
      <circle
        cx={HUB_X}
        cy={HUB_Y}
        r={HUB_R}
        fill="none"
        stroke="url(#hub-arc)"
        strokeWidth={4}
        strokeLinecap="round"
        strokeDasharray={`${2 * Math.PI * HUB_R * 0.62} ${2 * Math.PI * HUB_R}`}
        transform={`rotate(-90 ${HUB_X} ${HUB_Y})`}
      />
      <text
        x={HUB_X}
        y={HUB_Y - 18}
        fill="#6d7299"
        fontSize={9.5}
        textAnchor="middle"
        fontFamily="JetBrains Mono, monospace"
        letterSpacing="1.5"
      >
        MARKET PRESSURE
      </text>
      <text
        x={HUB_X}
        y={HUB_Y + 12}
        fill="#eef0fb"
        fontSize={27}
        textAnchor="middle"
        fontFamily="JetBrains Mono, monospace"
        fontWeight={700}
      >
        0.62
      </text>
      <text
        x={HUB_X}
        y={HUB_Y + 32}
        fill="#6d7299"
        fontSize={10}
        textAnchor="middle"
        fontFamily="JetBrains Mono, monospace"
      >
        buy pressure
      </text>

      {/* hub → verdict */}
      <path
        d={`M${HUB_X + HUB_R + 18},${HUB_Y} L${HUB_X + 148},${HUB_Y}`}
        stroke="#272d55"
        strokeWidth={2}
      />
      <path
        d={`M${HUB_X + 142},${HUB_Y - 5} l7,5 -7,5 z`}
        fill="#6366f1"
      />

      {/* verdict card */}
      <g transform={`translate(${HUB_X + 152} ${HUB_Y - 84})`}>
        <rect
          width={310}
          height={168}
          rx={9}
          fill="#121732"
          stroke="#272d55"
        />
        <text
          x={18}
          y={26}
          fill="#6d7299"
          fontSize={9.5}
          fontFamily="JetBrains Mono, monospace"
          letterSpacing="1.5"
        >
          SIMULATION RESULT
        </text>

        <text
          x={18}
          y={58}
          fill="#22c55e"
          fontSize={22}
          fontFamily="Space Grotesk Variable, sans-serif"
          fontWeight={600}
        >
          bullish
        </text>
        <text
          x={18}
          y={76}
          fill="#6d7299"
          fontSize={10.5}
          fontFamily="JetBrains Mono, monospace"
        >
          short-term bias · confidence 0.71
        </text>

        <line x1={18} y1={92} x2={292} y2={92} stroke="#272d55" />

        <text
          x={18}
          y={114}
          fill="#a3a9cf"
          fontSize={11}
          fontFamily="JetBrains Mono, monospace"
        >
          herding (headcount)
        </text>
        <text
          x={292}
          y={114}
          fill="#22c55e"
          fontSize={11}
          textAnchor="end"
          fontFamily="JetBrains Mono, monospace"
        >
          +0.67
        </text>

        <text
          x={18}
          y={134}
          fill="#a3a9cf"
          fontSize={11}
          fontFamily="JetBrains Mono, monospace"
        >
          herding (capital)
        </text>
        <text
          x={292}
          y={134}
          fill="#ef4444"
          fontSize={11}
          textAnchor="end"
          fontFamily="JetBrains Mono, monospace"
        >
          −0.20
        </text>

        <text
          x={18}
          y={155}
          fill="#f59e0b"
          fontSize={10}
          fontFamily="Inter, sans-serif"
        >
          crowd and capital on opposite sides
        </text>
      </g>
    </svg>
  )
}
