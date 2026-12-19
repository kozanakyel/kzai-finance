import { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { ChevronDown } from 'lucide-react'
import { useApi } from '../../hooks/useApi'
import { useCoin } from '../../hooks/useCoin'
import { COINS, type Coin } from '../../lib/coins'
import type { CrowdLatest } from '../../lib/api'
import { price } from '../../lib/format'

/* The arena switch in the header: Bitcoin by default, Ethereum and Starknet a click away.
   The menu shows each crowd's newest close and verdict from /crowd/latest, fetched only
   while it is open: the price is the close the crowd traded on, never a live feed.
   On a phone the list opens as a sheet from the bottom. */

const VERDICT_TONE: Record<string, string> = { bullish: 'text-sea-light', bearish: 'text-[#e0714a]', neutral: 'text-paper/60' }

export function CoinMark({ coin, size = 20 }: { coin: Pick<Coin, 'logo'>; size?: number }) {
  return <img src={coin.logo} alt="" width={size} height={size} className="inline-block shrink-0 rounded-full" style={{ width: size, height: size }} />
}

function Row({ coin, current, onPick }: { coin: Coin; current: boolean; onPick: () => void }) {
  const latest = useApi<CrowdLatest>(`/crowd/latest/${coin.symbol}`)
  const run = latest.status === 'ok' ? latest.data.run : null
  return (
    <button
      type="button"
      role="menuitemradio"
      aria-checked={current}
      onClick={onPick}
      className={`grid w-full grid-cols-[32px_1fr_auto] items-center gap-3.5 border-t border-paper/15 px-[18px] py-3.5 text-left transition-colors hover:bg-white/5 ${current ? 'bg-white/[0.04] shadow-[inset_3px_0_0_var(--color-sea-light)]' : ''}`}
    >
      <CoinMark coin={coin} size={32} />
      <span className="flex min-w-0 flex-col gap-1">
        <span className="label-caps text-paper">
          {coin.name}
          {coin.id === 'btc' && <span className="ml-2 text-[11px] text-sea-light">default</span>}
        </span>
        <span className="num truncate text-xs text-paper/60">
          {run ? (
            <>
              crowd: <span className={VERDICT_TONE[run.verdict] ?? ''}>{run.verdict}</span> · sold {run.heads_sell} · bought {run.heads_buy} · held{' '}
              {run.heads_hold}
            </>
          ) : latest.status === 'error' ? (
            'first day not run yet'
          ) : (
            'loading…'
          )}
        </span>
      </span>
      <span className="num flex flex-col items-end gap-1 text-[13px]">
        <span className="text-paper">{run ? price(run.close) : '—'}</span>
        <span className="text-paper/60">{run ? run.simulation_date.slice(5).replace('-', '/') : ''}</span>
      </span>
    </button>
  )
}

export function CoinMenu({ compact = false }: { compact?: boolean }) {
  const coin = useCoin()
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const navigate = useNavigate()
  const { pathname, search } = useLocation()

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    const onDown = (e: PointerEvent) => {
      if (box.current && !box.current.contains(e.target as Node)) setOpen(false)
    }
    window.addEventListener('keydown', onKey)
    window.addEventListener('pointerdown', onDown)
    return () => {
      window.removeEventListener('keydown', onKey)
      window.removeEventListener('pointerdown', onDown)
    }
  }, [open])

  const pick = (next: Coin) => {
    setOpen(false)
    const q = new URLSearchParams(search)
    q.delete('date') // each arena has its own days
    if (next.id === 'btc') q.delete('coin')
    else q.set('coin', next.id)
    const s = q.toString()
    navigate(s ? `${pathname}?${s}` : pathname)
  }

  const list = (
    <>
      <div className="num px-[18px] py-3 text-[11px] tracking-[0.04em] text-paper/60">WHICH CROWD · NEWEST CLOSE, 00:00 UTC</div>
      <div role="menu" aria-label="Arena">
        {COINS.map((c) => (
          <Row key={c.id} coin={c} current={c.id === coin.id} onPick={() => pick(c)} />
        ))}
      </div>
      <p className="border-t border-paper/15 px-[18px] py-3 text-[12.5px] leading-snug text-paper/60">
        The same 38 people trade each coin from a separate $10M wallet. The price is the close they traded on, not a live feed.
      </p>
    </>
  )

  return (
    <div ref={box} className="relative">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-haspopup="menu"
        aria-label={`Arena: ${coin.name}. Change coin`}
        className={`label-caps inline-flex min-h-11 items-center gap-2 whitespace-nowrap border border-sea-light px-3 text-paper transition-colors hover:bg-white/5 ${open ? 'bg-[#16222a]' : ''}`}
      >
        <CoinMark coin={coin} size={compact ? 18 : 20} />
        {coin.tick}
        <ChevronDown size={14} className="text-sea-light" aria-hidden />
      </button>
      {open &&
        (compact ? (
          <div className="fixed inset-0 z-[90] flex items-end bg-black/60" onClick={() => setOpen(false)}>
            <div className="w-full border-t border-paper/25 bg-black pb-6 pt-2.5 text-paper" onClick={(e) => e.stopPropagation()}>
              <div className="mx-auto mb-2 mt-1 h-1 w-10 rounded bg-paper/30" />
              <div className="flex items-baseline justify-between px-[18px] pb-1">
                <span className="font-display text-2xl">Which crowd?</span>
              </div>
              {list}
            </div>
          </div>
        ) : (
          <div className="absolute right-0 top-14 z-[80] w-[480px] max-w-[calc(100vw-2rem)] border border-paper/25 bg-black text-paper shadow-[0_18px_40px_#0006]">
            {list}
          </div>
        ))}
    </div>
  )
}
