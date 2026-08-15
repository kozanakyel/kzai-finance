import { NEWS_SOURCES, SENTIMENT_BUCKETS } from '../../data/newspaper'

/**
 * Six independent search tools write one daily newspaper: each source is
 * queried with a question matched to its strength, the answers are
 * triangulated against each other, and the resulting sentiment feeds
 * every simulated agent.
 *
 * The bottom annotation is drawn solid: per-archetype reading slices
 * shipped 2026-08-01 (juve plan 014).
 */

const MONO = 'JetBrains Mono, monospace'
const SANS = 'Helvetica Neue, Helvetica, Arial, sans-serif'

const SRC_YS = [40, 106, 172, 238, 304, 370]
const TRI_X = 430
const TRI_Y = 205
const TRI_R = 62

// COMPREHENSION_NOTE.text, wrapped by hand — SVG text does not wrap.
const NOTE_LINES = [
  'Each archetype reads only its own sections of the paper — the',
  'FOMO trader gets the social and market pulse, the Methodical',
  'Investor gets the macro and regulatory sourcing. The scenario,',
  'market-maker and game-theory layers read the full six-theme digest.',
]

export function NewspaperFlow({ className = '' }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 980 424"
      className={`h-auto w-full ${className}`}
      role="img"
      aria-label="Six independent search sources are triangulated into one daily newspaper, scored into five sentiment buckets that feed every simulated agent; each archetype reads only its own sections of the paper, while the scenario, market-maker and game-theory layers read the full six-theme digest"
    >
      {/* source → triangulation edges */}
      {SRC_YS.map((y) => (
        <path
          key={`edge-${y}`}
          d={`M188,${y} C280,${y} ${TRI_X - 130},${TRI_Y} ${TRI_X - TRI_R - 14},${TRI_Y}`}
          fill="none"
          stroke="#a4462b"
          strokeWidth={1.3}
          strokeOpacity={0.35}
        />
      ))}

      {/* ── six sources ── */}
      {NEWS_SOURCES.map((s, i) => {
        const y = SRC_YS[i]
        return (
          <g key={s.id} transform={`translate(8 ${y - 22})`}>
            <rect width={180} height={44} rx={7} fill="#faf9f4" stroke="#dcd8cc" />
            <text x={13} y={19} fill="#14140f" fontSize={11.5} fontFamily={SANS} fontWeight={500}>
              {s.label}
            </text>
            <text x={13} y={34} fill="#8a887f" fontSize={9.5} fontFamily={MONO}>
              {s.strength}
            </text>
          </g>
        )
      })}

      {/* ── triangulation hub ── */}
      <circle cx={TRI_X} cy={TRI_Y} r={TRI_R + 12} fill="#f2f1ec" stroke="#dcd8cc" strokeDasharray="3 6" />
      <circle cx={TRI_X} cy={TRI_Y} r={TRI_R} fill="#faf9f4" stroke="#dcd8cc" />
      <text x={TRI_X} y={TRI_Y - 14} fill="#14140f" fontSize={11.5} textAnchor="middle" fontFamily={SANS} fontWeight={500}>
        Cross-source
      </text>
      <text x={TRI_X} y={TRI_Y + 2} fill="#14140f" fontSize={11.5} textAnchor="middle" fontFamily={SANS} fontWeight={500}>
        triangulation
      </text>
      <text x={TRI_X} y={TRI_Y + 22} fill="#8a887f" fontSize={9.5} textAnchor="middle" fontFamily={MONO}>
        5 of 6 agree → high
      </text>

      {/* triangulation → newspaper */}
      <path d={`M${TRI_X + TRI_R + 14},${TRI_Y} L556,${TRI_Y}`} stroke="#dcd8cc" strokeWidth={1.5} />
      <path d={`M550,${TRI_Y - 4.5} l6.5,4.5 -6.5,4.5 z`} fill="#a4462b" />

      {/* ── the daily paper ── */}
      <g transform="translate(560 160)">
        <rect width={150} height={90} rx={6} fill="#faf9f4" stroke="#dcd8cc" />
        <text x={14} y={24} fill="#8a887f" fontSize={9.5} fontFamily={MONO} letterSpacing="1">
          DAILY NEWSPAPER
        </text>
        {[38, 48, 58, 68].map((y, i) => (
          <line key={y} x1={14} y1={y} x2={i === 3 ? 88 : 136} y2={y} stroke="#dcd8cc" strokeWidth={4} strokeLinecap="round" />
        ))}
      </g>

      {/* newspaper → sentiment */}
      <path d="M710,205 L756,205" stroke="#dcd8cc" strokeWidth={1.5} />
      <path d="M750,200.5 l6.5,4.5 -6.5,4.5 z" fill="#a4462b" />

      {/* ── sentiment buckets ── */}
      <g transform="translate(760 150)">
        <rect width={200} height={110} rx={7} fill="#faf9f4" stroke="#dcd8cc" />
        <text x={14} y={22} fill="#14140f" fontSize={11.5} fontFamily={SANS} fontWeight={500}>
          Sentiment · 5 buckets
        </text>
        {SENTIMENT_BUCKETS.map((b, i) => (
          <g key={b.id} transform={`translate(14 ${34 + i * 15})`}>
            <rect width={10} height={10} rx={2} fill={b.hex} opacity={0.85} />
            <text x={18} y={9} fill="#6b6a63" fontSize={9.5} fontFamily={MONO}>
              {b.label}
            </text>
          </g>
        ))}
        <text x={110} y={70} fill="#8a887f" fontSize={9.5} fontFamily={MONO}>
          −1 … +1
        </text>
      </g>

      {/* sentiment → agents */}
      <path d="M860,260 L860,296" stroke="#dcd8cc" strokeWidth={1.5} />
      <path d="M855.5,290 l4.5,6.5 4.5,-6.5 z" fill="#a4462b" />
      <text x={860} y={316} fill="#a4462b" fontSize={10.5} textAnchor="middle" fontFamily={SANS}>
        feeds every simulated agent
      </text>

      {/* ── shipped 2026-08-01: per-archetype reading slices ── */}
      <g transform="translate(240 316)">
        <rect width={440} height={100} rx={7} fill="#faf9f4" stroke="#4a7c47" strokeOpacity={0.45} />
        <g transform="translate(14 -8)">
          <rect width={62} height={16} rx={8} fill="#f2f1ec" stroke="#4a7c47" strokeOpacity={0.7} />
          <text x={31} y={11.5} fill="#4a7c47" fontSize={9.5} textAnchor="middle" fontFamily={MONO} fontWeight={700}>
            SHIPPED
          </text>
        </g>
        {NOTE_LINES.map((line, i) => (
          <text key={line} x={16} y={28 + i * 17} fill="#6b6a63" fontSize={10.5} fontFamily={SANS}>
            {line}
          </text>
        ))}
      </g>
    </svg>
  )
}
