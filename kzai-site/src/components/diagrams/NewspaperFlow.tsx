import { NEWS_THEMES, SENTIMENT_SCORES } from '../../data/newspaper'

/**
 * Six themed queries, one search route each with a fallback, distilled
 * into one daily paper; five sentiment scores are derived from it; and the
 * crowd reads it — each person their own pages at their own depth.
 */

const MONO = 'JetBrains Mono, monospace'
const SANS = 'Helvetica Neue, Helvetica, Arial, sans-serif'

const SRC_YS = [40, 104, 168, 232, 296, 360]
const HUB_X = 478
const HUB_Y = 200
const HUB_R = 60

const NOTE_LINES = [
  'Each person reads only their sections — a FOMO trader gets the social pulse',
  'and market headlines, a methodical investor the macro column in full. Everyone',
  'sees yesterday’s whale action as a public alert and the feed their friends wrote;',
  'a few hold a read-only web search. A missing section is a labeled empty page.',
]

export function NewspaperFlow({ className = '' }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 980 470"
      className={`h-auto w-full ${className}`}
      role="img"
      aria-label="Six themed queries, each answered by its own search source with a fallback route, are distilled into one daily newspaper with six nullable sections; five sentiment scores are derived from it; every person in the crowd reads their own pages at their own depth"
    >
      {/* theme → distillation edges */}
      {SRC_YS.map((y) => (
        <path
          key={`edge-${y}`}
          d={`M270,${y} C330,${y} ${HUB_X - 130},${HUB_Y} ${HUB_X - HUB_R - 14},${HUB_Y}`}
          fill="none"
          stroke="#a4462b"
          strokeWidth={1.3}
          strokeOpacity={0.35}
        />
      ))}

      {/* six themes with their routes */}
      {NEWS_THEMES.map((t, i) => {
        const y = SRC_YS[i]
        return (
          <g key={t.id} transform={`translate(8 ${y - 24})`}>
            <rect width={262} height={48} fill="#faf9f4" stroke="#dcd8cc" />
            <text x={13} y={19} fill="#14140f" fontSize={11.5} fontFamily={SANS} fontWeight={500}>
              {t.label}
            </text>
            <text x={13} y={35} fill="#8a887f" fontSize={9.5} fontFamily={MONO}>
              {t.source}
              {t.fallback ? ` · ↳ ${t.fallback}` : ''}
            </text>
          </g>
        )
      })}

      {/* distillation hub */}
      <circle cx={HUB_X} cy={HUB_Y} r={HUB_R + 12} fill="#f2f1ec" stroke="#dcd8cc" strokeDasharray="3 6" />
      <circle cx={HUB_X} cy={HUB_Y} r={HUB_R} fill="#faf9f4" stroke="#dcd8cc" />
      <text x={HUB_X} y={HUB_Y - 12} fill="#14140f" fontSize={11.5} textAnchor="middle" fontFamily={SANS} fontWeight={500}>
        Distillation
      </text>
      <text x={HUB_X} y={HUB_Y + 5} fill="#8a887f" fontSize={9.5} textAnchor="middle" fontFamily={MONO}>
        one call
      </text>
      <text x={HUB_X} y={HUB_Y + 21} fill="#8a887f" fontSize={9.5} textAnchor="middle" fontFamily={MONO}>
        six nullable sections
      </text>

      {/* hub → paper */}
      <path d={`M${HUB_X + HUB_R + 14},${HUB_Y} L596,${HUB_Y}`} stroke="#dcd8cc" strokeWidth={1.5} />
      <path d={`M590,${HUB_Y - 4.5} l6.5,4.5 -6.5,4.5 z`} fill="#a4462b" />

      {/* the daily paper */}
      <g transform="translate(600 155)">
        <rect width={150} height={90} fill="#faf9f4" stroke="#dcd8cc" />
        <text x={14} y={24} fill="#8a887f" fontSize={9.5} fontFamily={MONO} letterSpacing="1">
          DAILY NEWSPAPER
        </text>
        {[38, 48, 58, 68].map((y, i) => (
          <line key={y} x1={14} y1={y} x2={i === 3 ? 88 : 136} y2={y} stroke="#dcd8cc" strokeWidth={4} strokeLinecap="round" />
        ))}
        <text x={14} y={82} fill="#8a887f" fontSize={9} fontFamily={MONO}>
          today only · cache-first
        </text>
      </g>

      {/* paper → sentiment */}
      <path d="M750,200 L786,200" stroke="#dcd8cc" strokeWidth={1.5} />
      <path d="M780,195.5 l6.5,4.5 -6.5,4.5 z" fill="#a4462b" />

      {/* sentiment scores */}
      <g transform="translate(790 145)">
        <rect width={182} height={110} fill="#faf9f4" stroke="#dcd8cc" />
        <text x={14} y={22} fill="#14140f" fontSize={11.5} fontFamily={SANS} fontWeight={500}>
          Sentiment · 5 scores
        </text>
        {SENTIMENT_SCORES.map((b, i) => (
          <g key={b.id} transform={`translate(14 ${34 + i * 14})`}>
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

      {/* paper → the people */}
      <path d="M675,245 L675,300" stroke="#dcd8cc" strokeWidth={1.5} />
      <path d="M670.5,294 l4.5,6.5 4.5,-6.5 z" fill="#a4462b" />
      <path d="M881,255 L881,300" stroke="#dcd8cc" strokeWidth={1.5} />
      <path d="M876.5,294 l4.5,6.5 4.5,-6.5 z" fill="#a4462b" />

      {/* the readers */}
      <g transform="translate(300 316)">
        <rect width={660} height={130} fill="#faf9f4" stroke="#4a7c47" strokeOpacity={0.45} />
        <g transform="translate(14 -8)">
          <rect width={268} height={16} rx={8} fill="#f2f1ec" stroke="#4a7c47" strokeOpacity={0.7} />
          <text x={134} y={11.5} fill="#4a7c47" fontSize={9.5} textAnchor="middle" fontFamily={MONO} fontWeight={700}>
            THE CROWD · EACH WITH A READING MAP
          </text>
        </g>
        {NOTE_LINES.map((line, i) => (
          <text key={line} x={16} y={32 + i * 17} fill="#6b6a63" fontSize={10.5} fontFamily={SANS}>
            {line}
          </text>
        ))}
        <text x={16} y={112} fill="#8a887f" fontSize={9.5} fontFamily={MONO}>
          depth per section: full · headlines · none
        </text>
      </g>
    </svg>
  )
}
