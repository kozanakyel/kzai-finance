import { useState } from 'react'
import { Minus, Plus } from 'lucide-react'

/** Questions that open one at a time; the first is open. */
export function Questions({ items }: { items: readonly (readonly [string, string])[] }) {
  const [open, setOpen] = useState(0)
  return (
    <div className="border-t border-hair">
      {items.map(([q, a], i) => (
        <div key={q} className="border-b border-hair">
          <button type="button" onClick={() => setOpen(open === i ? -1 : i)} aria-expanded={open === i} className="flex min-h-11 w-full items-center justify-between gap-4 py-5 text-left">
            <span className="font-display text-[19px] font-light text-ink sm:text-[21px]">{q}</span>
            {open === i ? <Minus size={20} className="shrink-0 text-signature" aria-hidden /> : <Plus size={20} className="shrink-0 text-signature" aria-hidden />}
          </button>
          {open === i && <p className="mb-5 max-w-3xl text-base leading-relaxed text-ink-soft">{a}</p>}
        </div>
      ))}
    </div>
  )
}
