import { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { Check, ChevronDown, X } from 'lucide-react'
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
      aria-pressed={current}
      onClick={onPick}
      className="arena-row"
    >
      <CoinMark coin={coin} size={30} />
      <span className="flex items-center gap-2 text-[15px] font-medium">
        {coin.name}
        {run && <span className={`text-xs font-normal ${VERDICT_TONE[run.verdict]}`}>{run.verdict}</span>}
        {current && <Check size={15} aria-hidden />}
      </span>
      <span className="num text-sm">{run ? price(run.close) : '—'}</span>
      <span className="num text-paper/65">
        {run ? (
          <>
            {run.heads_sell} sold · {run.heads_buy} bought · {run.heads_hold} held
          </>
        ) : latest.status === 'error' ? 'Close unavailable' : 'Loading…'}
      </span>
      <span className="num text-paper/60">{run?.simulation_date.slice(5).replace('-', '/')}</span>
    </button>
  )
}

export function CoinMenu({ compact = false }: { compact?: boolean }) {
  const coin = useCoin()
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const sheet = useRef<HTMLDialogElement>(null)
  const trigger = useRef<HTMLButtonElement>(null)
  const navigate = useNavigate()
  const { pathname, search } = useLocation()

  useEffect(() => {
    if (!open) return
    const panel = sheet.current
    panel?.showModal()
    const breakpoint = matchMedia('(min-width: 80rem)')
    const phone = matchMedia('(min-width: 40rem)')
    const close = () => setOpen(false)
    const onKey = (e: KeyboardEvent) => {
      if (!compact && e.key === 'Escape') {
        close()
        trigger.current?.focus()
      }
    }
    const onDown = (e: PointerEvent) => {
      if (box.current && !box.current.contains(e.target as Node)) setOpen(false)
    }
    breakpoint.addEventListener('change', close)
    phone.addEventListener('change', close)
    window.addEventListener('keydown', onKey)
    window.addEventListener('pointerdown', onDown)
    return () => {
      panel?.close()
      breakpoint.removeEventListener('change', close)
      phone.removeEventListener('change', close)
      window.removeEventListener('keydown', onKey)
      window.removeEventListener('pointerdown', onDown)
    }
  }, [open, compact])

  const pick = (next: Coin) => {
    setOpen(false)
    trigger.current?.focus()
    const q = new URLSearchParams(search)
    q.delete('date') // each arena has its own days
    if (next.id === 'btc') q.delete('coin')
    else q.set('coin', next.id)
    const s = q.toString()
    navigate(s ? `${pathname}?${s}` : pathname)
    if (pathname === '/') window.dispatchEvent(new Event('arena-change'))
  }

  const list = (
    <>
      <div className="flex items-center justify-between px-3 py-2">
        <div>
          <h2 className="font-display text-2xl">Select coin</h2>
          <p className="num text-[11px] text-paper/60">Latest close · 00:00 UTC</p>
        </div>
        {compact && (
          <button type="button" aria-label="Close selector" className="grid size-11 place-items-center rounded-full bg-white/5" onClick={() => setOpen(false)}>
            <X size={18} />
          </button>
        )}
      </div>
      <div role="group" aria-label="Arena">
        {COINS.map((c) => (
          <Row key={c.id} coin={c} current={c.id === coin.id} onPick={() => pick(c)} />
        ))}
      </div>
      <p className="mx-3 mt-2 border-t border-paper/15 pt-3 pb-1 text-xs leading-relaxed text-paper/65">
        The same 38 agents use a separate $10M wallet for each coin. Prices show the close they traded, not live quotes.
      </p>
    </>
  )

  return (
    <div ref={box} className="relative" onBlur={(e) => {
      if (!compact && e.relatedTarget && !e.currentTarget.contains(e.relatedTarget)) setOpen(false)
    }}>
      <button
        ref={trigger}
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-haspopup={compact ? 'dialog' : undefined}
        aria-label={`Arena: ${coin.name}. Change coin`}
        className="arena-trigger"
      >
        <CoinMark coin={coin} size={21} />
        {coin.tick}
        <ChevronDown size={14} aria-hidden />
      </button>
      {open && (compact ? (
        <dialog ref={sheet} className="arena-panel" aria-label="Select coin"
          onCancel={() => setOpen(false)}
          onClick={(e) => {
            if (e.clientY < e.currentTarget.getBoundingClientRect().top) setOpen(false)
          }}>
          {list}
        </dialog>
      ) : (
        <div className="arena-panel absolute right-0 top-14 z-[80]">{list}</div>
      ))}
    </div>
  )
}
