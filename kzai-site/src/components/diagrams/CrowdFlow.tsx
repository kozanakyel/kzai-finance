import type { CrowdRun, Person } from '../../lib/api'
import { TRAP_LABEL } from '../../lib/api'
import { num, ratioPctSigned, usd, usdSigned } from '../../lib/format'
import { ARCHETYPES, archetypeHex } from '../../data/personalities'

/**
 * The site's signature visual, fed live: six cohorts on the left sized by
 * the money they hold today, their orders flowing into the ledger, a
 * market-maker book taking the other side, and the verdict on the right —
 * arithmetic over what was actually filled.
 *
 * With no run or no people, the diagram draws its labels and no numbers.
 * It never shows a placeholder figure that could be mistaken for a real one.
 */

const MONO = 'JetBrains Mono, monospace'
const SANS = 'Helvetica Neue, Helvetica, Arial, sans-serif'
const SERIF = 'Instrument Serif, Georgia, serif'

const NODE_X = 8
const NODE_W = 232
const LEDGER_X = 380
const LEDGER_W = 170
const LEDGER_Y = 118
const LEDGER_H = 150
const MM_Y = 306
const MM_H = 82
const CARD_X = 640
const CARD_W = 322
const CARD_Y = 96
const CARD_H = 236

type Cohort = {
  id: string
  label: string
  n: number | null
  equity: number | null
  share: number
  buy: number
  sell: number
  hold: number
}

function cohorts(people: Person[] | undefined, asOf: string | undefined): Cohort[] {
  const total = people?.reduce((s, p) => s + (p.equity_usd ?? 0), 0) ?? 0
  return ARCHETYPES.map((a) => {
    const rows = people?.filter((p) => p.archetype === a.id) ?? []
    const equity = people ? rows.reduce((s, p) => s + (p.equity_usd ?? 0), 0) : null
    const counts = { buy: 0, sell: 0, hold: 0 }
    if (people && asOf) {
      for (const p of rows) {
        if (p.as_of !== asOf) continue
        const last = p.last_actions[p.last_actions.length - 1]
        if (last === 'BUY') counts.buy += 1
        else if (last === 'SELL') counts.sell += 1
        else if (last === 'HOLD') counts.hold += 1
      }
    }
    return {
      id: a.id,
      label: a.label,
      n: people ? rows.length : null,
      equity,
      share: total > 0 && equity !== null ? equity / total : 1 / ARCHETYPES.length,
      ...counts,
    }
  })
}

export function CrowdFlow({
  run,
  people,
  className = '',
}: {
  run?: CrowdRun
  people?: Person[]
  className?: string
}) {
  const rows = cohorts(people, run?.simulation_date)
  const showActions = Boolean(run && people && people.some((p) => p.as_of === run.simulation_date))

  // Block heights ∝ share of crowd equity; laid out top-down with a gap.
  const GAP = 9
  const heights = rows.map((c) => 26 + c.share * 150)
  const totalH = heights.reduce((s, h) => s + h, 0) + GAP * (rows.length - 1)
  const top = (420 - totalH) / 2
  const ys: number[] = []
  let cursor = top
  for (const h of heights) {
    ys.push(cursor)
    cursor += h + GAP
  }

  const ledgerCy = LEDGER_Y + LEDGER_H / 2
  const verdictColor =
    run?.verdict === 'bullish' ? '#4a7c47' : run?.verdict === 'bearish' ? '#a4462b' : '#57554c'

  return (
    <svg
      viewBox="0 0 980 420"
      className={`h-auto w-full ${className}`}
      role="img"
      aria-label={
        run
          ? `Six cohorts of simulated investors, sized by the money they hold, send their orders through a ledger where a market-maker book takes the other side; the crowd verdict for ${run.simulation_date} is ${run.verdict}, with ${run.heads_buy} buying, ${run.heads_sell} selling and ${run.heads_hold} holding`
          : 'Six cohorts of simulated investors send their orders through a ledger where a market-maker book takes the other side and a verdict is computed from the net flow; no stored day is available, so no numbers are shown'
      }
    >
      {/* flow lines — width ∝ share of equity */}
      {rows.map((c, i) => {
        const y = ys[i] + heights[i] / 2
        return (
          <path
            key={`flow-${c.id}`}
            d={`M${NODE_X + NODE_W},${y} C${NODE_X + NODE_W + 70},${y} ${LEDGER_X - 70},${ledgerCy} ${LEDGER_X - 2},${ledgerCy}`}
            fill="none"
            stroke={archetypeHex(c.id)}
            strokeWidth={1 + c.share * 14}
            strokeOpacity={0.5}
          />
        )
      })}

      {/* cohort blocks */}
      {rows.map((c, i) => {
        const h = heights[i]
        const color = archetypeHex(c.id)
        const tall = h >= 44
        return (
          <g key={c.id} transform={`translate(${NODE_X} ${ys[i]})`}>
            <rect width={NODE_W} height={h} fill="#faf9f4" stroke="#dcd8cc" />
            <rect width={3} height={h} fill={color} />
            <text x={14} y={tall ? 18 : h / 2 + 4} fill="#14140f" fontSize={12.5} fontFamily={SANS} fontWeight={500}>
              {c.label}
            </text>
            {c.n !== null && (
              <text
                x={NODE_W - 12}
                y={tall ? 18 : h / 2 + 4}
                fill={color}
                fontSize={12}
                textAnchor="end"
                fontFamily={MONO}
                fontWeight={700}
              >
                {c.n} {c.n === 1 ? 'person' : 'people'}
              </text>
            )}
            {tall && c.equity !== null && (
              <text x={14} y={34} fill="#8a887f" fontSize={10} fontFamily={MONO}>
                {usd(c.equity)} · {(c.share * 100).toFixed(0)}% of the money
              </text>
            )}
            {tall && showActions && h >= 58 && (
              <text x={14} y={50} fill="#6b6a63" fontSize={10} fontFamily={MONO}>
                {c.buy} buy · {c.sell} sell · {c.hold} hold
              </text>
            )}
          </g>
        )
      })}

      {/* ledger */}
      <g transform={`translate(${LEDGER_X} ${LEDGER_Y})`}>
        <rect width={LEDGER_W} height={LEDGER_H} fill="#faf9f4" stroke="#dcd8cc" />
        <text x={14} y={24} fill="#8a887f" fontSize={9.5} fontFamily={MONO} letterSpacing="1.5">
          LEDGER
        </text>
        <text x={14} y={42} fill="#6b6a63" fontSize={10} fontFamily={SANS}>
          caps · fills at the close · fee
        </text>
        <line x1={14} y1={54} x2={LEDGER_W - 14} y2={54} stroke="#dcd8cc" />
        <text x={14} y={76} fill="#6b6a63" fontSize={10} fontFamily={MONO}>
          bought
        </text>
        <text x={LEDGER_W - 14} y={76} fill="#4a7c47" fontSize={11} textAnchor="end" fontFamily={MONO} fontWeight={700}>
          {run ? usd(run.buy_usd) : ''}
        </text>
        <text x={14} y={96} fill="#6b6a63" fontSize={10} fontFamily={MONO}>
          sold
        </text>
        <text x={LEDGER_W - 14} y={96} fill="#a4462b" fontSize={11} textAnchor="end" fontFamily={MONO} fontWeight={700}>
          {run ? usd(run.sell_usd) : ''}
        </text>
        <text x={14} y={116} fill="#6b6a63" fontSize={10} fontFamily={MONO}>
          net flow
        </text>
        <text x={LEDGER_W - 14} y={116} fill="#14140f" fontSize={11} textAnchor="end" fontFamily={MONO} fontWeight={700}>
          {run ? usdSigned(run.net_flow_usd) : ''}
        </text>
        <g transform={`translate(${LEDGER_W - 52} ${LEDGER_H - 24})`}>
          <rect width={38} height={16} rx={8} fill="#f2f1ec" stroke="#4a7c47" strokeOpacity={0.5} />
          <text x={19} y={11.5} fill="#4a7c47" fontSize={9.5} textAnchor="middle" fontFamily={MONO} fontWeight={700}>
            MATH
          </text>
        </g>
      </g>

      {/* ledger ⇄ market maker */}
      <line x1={LEDGER_X + LEDGER_W / 2} y1={LEDGER_Y + LEDGER_H} x2={LEDGER_X + LEDGER_W / 2} y2={MM_Y} stroke="#dcd8cc" strokeWidth={1.5} />
      <path d={`M${LEDGER_X + LEDGER_W / 2 - 4.5},${MM_Y - 7} l4.5,7 4.5,-7 z`} fill="#a4462b" />
      <path d={`M${LEDGER_X + LEDGER_W / 2 - 4.5},${LEDGER_Y + LEDGER_H + 7} l4.5,-7 4.5,7 z`} fill="#a4462b" />
      <text x={LEDGER_X + LEDGER_W / 2 + 10} y={MM_Y - 14} fill="#8a887f" fontSize={9.5} fontFamily={MONO}>
        the other side
      </text>

      {/* market-maker book */}
      <g transform={`translate(${LEDGER_X} ${MM_Y})`}>
        <rect width={LEDGER_W} height={MM_H} fill="#faf9f4" stroke="#dcd8cc" />
        <text x={14} y={22} fill="#8a887f" fontSize={9.5} fontFamily={MONO} letterSpacing="1.5">
          MARKET-MAKER BOOK
        </text>
        <text x={14} y={44} fill="#6b6a63" fontSize={10} fontFamily={MONO}>
          inventory
        </text>
        <text x={LEDGER_W - 14} y={44} fill="#14140f" fontSize={11} textAnchor="end" fontFamily={MONO} fontWeight={700}>
          {run ? `${num(run.market_maker.inventory_btc, 2)} BTC` : ''}
        </text>
        <text x={14} y={64} fill="#6b6a63" fontSize={10} fontFamily={MONO}>
          fees earned
        </text>
        <text x={LEDGER_W - 14} y={64} fill="#4a7c47" fontSize={11} textAnchor="end" fontFamily={MONO} fontWeight={700}>
          {run ? usd(run.market_maker.fee_income_usd) : ''}
        </text>
      </g>

      {/* ledger → verdict */}
      <path d={`M${LEDGER_X + LEDGER_W + 2},${ledgerCy} L${CARD_X - 10},${ledgerCy}`} stroke="#dcd8cc" strokeWidth={2} />
      <path d={`M${CARD_X - 16},${ledgerCy - 5} l7,5 -7,5 z`} fill="#a4462b" />
      <text x={(LEDGER_X + LEDGER_W + CARD_X) / 2} y={ledgerCy - 10} fill="#8a887f" fontSize={9.5} textAnchor="middle" fontFamily={MONO}>
        {run ? `${ratioPctSigned(run.flow_ratio)} of equity` : 'net flow ÷ equity'}
      </text>

      {/* verdict card */}
      <g transform={`translate(${CARD_X} ${CARD_Y})`}>
        <rect width={CARD_W} height={CARD_H} fill="#faf9f4" stroke="#dcd8cc" />
        <text x={18} y={26} fill="#8a887f" fontSize={9.5} fontFamily={MONO} letterSpacing="1.5">
          CROWD VERDICT{run ? ` · ${run.simulation_date}` : ''}
        </text>
        {run ? (
          <>
            <text x={18} y={62} fill={verdictColor} fontSize={30} fontFamily={SERIF}>
              {run.verdict}
            </text>
            <text x={18} y={82} fill="#8a887f" fontSize={10.5} fontFamily={MONO}>
              net flow {ratioPctSigned(run.flow_ratio)} · margin ±{(run.verdict_margin * 100).toFixed(0)}%
            </text>
            <line x1={18} y1={98} x2={CARD_W - 18} y2={98} stroke="#dcd8cc" />
            {[
              ['heads · buy / sell / hold', `${run.heads_buy} / ${run.heads_sell} / ${run.heads_hold}`, '#14140f'],
              ['herding · headcount', num(run.headcount_herding, 3), '#14140f'],
              ['herding · capital', num(run.capital_herding, 3), '#14140f'],
              ['trap side', TRAP_LABEL[run.trap_side], run.trap_side === 'none' ? '#8a887f' : '#a4462b'],
              ['fallbacks', `${run.n_fallback} of ${run.n_personas}`, '#14140f'],
            ].map(([k, v, color], i) => (
              <g key={k} transform={`translate(0 ${120 + i * 21})`}>
                <text x={18} y={0} fill="#6b6a63" fontSize={10.5} fontFamily={MONO}>
                  {k}
                </text>
                <text x={CARD_W - 18} y={0} fill={color} fontSize={11} textAnchor="end" fontFamily={MONO} fontWeight={700}>
                  {v}
                </text>
              </g>
            ))}
          </>
        ) : (
          <>
            <text x={18} y={62} fill="#8a887f" fontSize={22} fontFamily={SERIF}>
              no stored day yet
            </text>
            <text x={18} y={84} fill="#8a887f" fontSize={10.5} fontFamily={MONO}>
              numbers appear when the record has a day
            </text>
          </>
        )}
      </g>
    </svg>
  )
}
