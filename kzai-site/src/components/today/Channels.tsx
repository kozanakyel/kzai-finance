import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { archetypeHex, archetypeInk, archetypeLabel } from '../../data/personalities'
import { usePopulation } from '../../hooks/usePopulation'
import type { Message } from '../../lib/api'

/** Past this many characters a message folds, with the rest one click away. */
const FOLD_AT = 240

type Channel = { id: string; label: string; sub: string; evening: boolean; messages: Message[] }

/** Round A, Round B, then each evening group, then any evening message outside a group. */
function channelsOf(messages: Message[]): Channel[] {
  const out: Channel[] = []
  const a = messages.filter((m) => m.round === 'A')
  const b = messages.filter((m) => m.round === 'B')
  if (a.length) out.push({ id: 'A', label: 'Round A', sub: 'early movers · post first', evening: false, messages: a })
  if (b.length) out.push({ id: 'B', label: 'Round B', sub: 'everyone else awake, the same day', evening: false, messages: b })
  const evening = messages.filter((m) => m.round === 'evening')
  const groups = [...new Set(evening.filter((m) => m.kind === 'group' && m.to).map((m) => m.to as string))]
  for (const g of groups) {
    out.push({ id: `g:${g}`, label: g, sub: 'evening group · words only', evening: true, messages: evening.filter((m) => m.kind === 'group' && m.to === g) })
  }
  const loose = evening.filter((m) => m.kind !== 'group' || !m.to)
  if (loose.length) out.push({ id: 'evening', label: 'evening', sub: 'posts and messages after the close', evening: true, messages: loose })
  return out
}

const initials = (code: string) => {
  const [a, b] = code.split('-')
  return `${a.slice(0, 2)}${b ?? ''}`
}

export function Channels({ messages, archetypeOf }: { messages: Message[]; archetypeOf: Map<string, string> }) {
  const { href } = usePopulation()
  const channels = useMemo(() => channelsOf(messages), [messages])
  const [tab, setTab] = useState<string | null>(null)
  const [open, setOpen] = useState<Set<string>>(() => new Set())
  if (channels.length === 0) {
    return (
      <p className="panel px-5 py-4 text-sm text-ink-dim">
        No messages are stored for this day. This population did not talk; the people decided alone.
      </p>
    )
  }
  const current = channels.find((c) => c.id === tab) ?? channels[0]
  const toggle = (key: string) =>
    setOpen((s) => {
      const next = new Set(s)
      if (next.has(key)) next.delete(key)
      else next.add(key)
      return next
    })

  const button = (c: Channel) => {
    const active = c.id === current.id
    return (
      <button
        key={c.id}
        type="button"
        onClick={() => setTab(c.id)}
        aria-pressed={active}
        className={`flex min-h-11 shrink-0 flex-col items-start gap-0.5 rounded-[10px] px-3 py-2.5 text-left transition-colors ${
          active ? 'bg-ink text-paper' : 'text-ink hover:bg-bg'
        }`}
      >
        <span className={`text-[14.5px] font-semibold ${c.evening ? 'num text-[13.5px]' : ''}`}>
          {c.evening ? `# ${c.label}` : c.label} <span className="num text-[11.5px] font-normal opacity-75">{c.messages.length}</span>
        </span>
        <span className="hidden text-xs opacity-80 md:block">{c.sub}</span>
      </button>
    )
  }

  const day = channels.filter((c) => !c.evening)
  const eve = channels.filter((c) => c.evening)
  return (
    <div className="flex flex-col overflow-hidden rounded-[18px] border-2 border-ink bg-panel md:flex-row">
      <nav aria-label="Channels" className="flex gap-1 overflow-x-auto border-b border-line bg-panel-2 p-2.5 md:w-64 md:shrink-0 md:flex-col md:overflow-visible md:border-b-0 md:border-r md:p-3">
        {day.length > 0 && <p className="num hidden px-2.5 py-1.5 text-[11px] uppercase tracking-[0.08em] text-ink-faint md:block">During the day</p>}
        {day.map(button)}
        {eve.length > 0 && <p className="num hidden px-2.5 pb-1.5 pt-3 text-[11px] uppercase tracking-[0.08em] text-ink-faint md:block">After the close</p>}
        {eve.map(button)}
      </nav>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-baseline gap-x-3.5 gap-y-1 border-b border-line px-5 py-4">
          <h3 className="font-display text-[22px] font-semibold">{current.evening ? `# ${current.label}` : current.label}</h3>
          <p className="text-[13.5px] text-ink-dim">
            {current.sub} · {current.messages.length} {current.messages.length === 1 ? 'message' : 'messages'}
          </p>
        </div>
        <ol>
          {current.messages.map((m, i) => {
            const key = `${current.id}-${i}`
            const arch = archetypeOf.get(m.from) ?? ''
            const long = m.text.length > FOLD_AT
            const isOpen = open.has(key)
            const text = long && !isOpen ? `${m.text.slice(0, FOLD_AT).replace(/\s+\S*$/, '')}…` : m.text
            return (
              <li key={key} className="grid grid-cols-[40px_minmax(0,1fr)] gap-3 border-b border-line px-5 py-3.5 last:border-b-0">
                <span
                  aria-hidden
                  className="num inline-flex size-9 items-center justify-center rounded-full text-[10.5px] font-semibold"
                  style={{ background: archetypeHex(arch), color: archetypeInk(arch) }}
                >
                  {initials(m.from)}
                </span>
                <div className="flex min-w-0 flex-col gap-1">
                  <p className="flex flex-wrap items-baseline gap-x-2.5 gap-y-1">
                    <Link to={`${href('/population')}#${m.from}`} className="num text-[13px] font-semibold text-ink hover:text-terracotta">
                      {m.from}
                    </Link>
                    <span className="text-[12.5px] text-ink-faint">{archetypeLabel(arch)}</span>
                    {m.kind === 'dm' && (
                      <span className="num rounded-full bg-terracotta-deep px-2 py-0.5 text-[11px] text-paper">DM → {m.to}</span>
                    )}
                  </p>
                  <p className="whitespace-pre-line text-[15px] leading-relaxed text-ink">{text}</p>
                  {long && (
                    <button type="button" onClick={() => toggle(key)} className="num min-h-8 self-start text-xs text-signature hover:text-ink">
                      {isOpen ? 'show less' : 'read the whole message'}
                    </button>
                  )}
                  {!m.grounded && (
                    <p className="num text-[10px] uppercase tracking-wider text-warn">not grounded · the validator could not place its quotes</p>
                  )}
                </div>
              </li>
            )
          })}
        </ol>
      </div>
    </div>
  )
}
