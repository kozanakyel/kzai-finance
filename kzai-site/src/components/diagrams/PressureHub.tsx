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
          <stop offset="0%" stopColor="#a4462b" />
          <stop offset="100%" stopColor="#4a7c47" />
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
              fill="#faf9f4"
              stroke="#dcd8cc"
            />
            <rect width={3} height={NODE_H} rx={1.5} fill={color} />
            <text
              x={16}
              y={20}
              fill="#14140f"
              fontSize={13}
              fontFamily="Helvetica Neue, Helvetica, Arial, sans-serif"
              fontWeight={500}
            >
              {p.label}
            </text>
            <text
              x={16}
              y={36}
              fill="#8a887f"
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
        fill="#f2f1ec"
        stroke="#dcd8cc"
        strokeDasharray="3 6"
      />
      <circle cx={HUB_X} cy={HUB_Y} r={HUB_R} fill="#faf9f4" stroke="#dcd8cc" />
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
        fill="#8a887f"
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
        fill="#14140f"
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
        fill="#8a887f"
        fontSize={10}
        textAnchor="middle"
        fontFamily="JetBrains Mono, monospace"
      >
        buy pressure
      </text>

      {/* hub → verdict */}
      <path
        d={`M${HUB_X + HUB_R + 18},${HUB_Y} L${HUB_X + 148},${HUB_Y}`}
        stroke="#dcd8cc"
        strokeWidth={2}
      />
      <path
        d={`M${HUB_X + 142},${HUB_Y - 5} l7,5 -7,5 z`}
        fill="#a4462b"
      />

      {/* verdict card */}
      <g transform={`translate(${HUB_X + 152} ${HUB_Y - 84})`}>
        <rect
          width={310}
          height={168}
          rx={9}
          fill="#faf9f4"
          stroke="#dcd8cc"
        />
        <text
          x={18}
          y={26}
          fill="#8a887f"
          fontSize={9.5}
          fontFamily="JetBrains Mono, monospace"
          letterSpacing="1.5"
        >
          SIMULATION RESULT
        </text>

        <text
          x={18}
          y={58}
          fill="#4a7c47"
          fontSize={26}
          fontFamily="Instrument Serif, Georgia, serif"
          fontWeight={400}
        >
          bullish
        </text>
        <text
          x={18}
          y={76}
          fill="#8a887f"
          fontSize={10.5}
          fontFamily="JetBrains Mono, monospace"
        >
          short-term bias · confidence 0.71
        </text>

        <line x1={18} y1={92} x2={292} y2={92} stroke="#dcd8cc" />

        <text
          x={18}
          y={114}
          fill="#6b6a63"
          fontSize={11}
          fontFamily="JetBrains Mono, monospace"
        >
          herding (headcount)
        </text>
        <text
          x={292}
          y={114}
          fill="#4a7c47"
          fontSize={11}
          textAnchor="end"
          fontFamily="JetBrains Mono, monospace"
        >
          +0.67
        </text>

        <text
          x={18}
          y={134}
          fill="#6b6a63"
          fontSize={11}
          fontFamily="JetBrains Mono, monospace"
        >
          herding (capital)
        </text>
        <text
          x={292}
          y={134}
          fill="#a4462b"
          fontSize={11}
          textAnchor="end"
          fontFamily="JetBrains Mono, monospace"
        >
          −0.20
        </text>

        <text
          x={18}
          y={155}
          fill="#a4462b"
          fontSize={10}
          fontFamily="Helvetica Neue, Helvetica, Arial, sans-serif"
        >
          crowd and capital on opposite sides
        </text>
      </g>
    </svg>
  )
}
