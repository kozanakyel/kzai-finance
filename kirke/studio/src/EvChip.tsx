import { useEffect, useRef, useState } from 'react';

type Ev = { id: string; source: string; kind: string; url: string | null; retrieved_at: string | null; data: string };

// An evidence id (E12) that opens where the figure came from: source, link, time and what came back.
export function EvChip({ id }: { id: string }) {
  const [open, setOpen] = useState(false);
  const [ev, setEv] = useState<Ev | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [at, setAt] = useState<{ left: number; top: number } | null>(null);
  const box = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    if (!open || ev || err) return;
    fetch(`/api/evidence/${id.replace(/\D/g, '')}`, { credentials: 'same-origin' })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then(setEv)
      .catch(() => setErr('Not found'));
  }, [open, ev, err, id]);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false); };
    document.addEventListener('mousedown', close);
    return () => document.removeEventListener('mousedown', close);
  }, [open]);
  return (
    <span className="ev-wrap" ref={box}>
      <button type="button" className="chip ev" onClick={(e) => {
        const r = e.currentTarget.getBoundingClientRect();
        const w = Math.min(420, window.innerWidth * 0.86);
        const below = r.bottom + 260 < window.innerHeight;
        setAt({ left: Math.max(8, Math.min(r.left, window.innerWidth - w - 8)), top: below ? r.bottom + 6 : Math.max(8, r.top - 266) });
        setOpen(!open);
      }} aria-expanded={open}>{id}</button>
      {open && (
        <span className="ev-pop" role="dialog" style={at ? { left: at.left, top: at.top } : undefined}>
          {!ev && !err && <span className="dim">Loading…</span>}
          {err && <span className="dim">{err}</span>}
          {ev && (
            <>
              <span className="ev-head"><b>{ev.id}</b> · {ev.source}{ev.kind ? <span className="dim"> · {ev.kind}</span> : null}</span>
              {ev.retrieved_at && <span className="dim mono">{new Date(ev.retrieved_at).toLocaleString()}</span>}
              {ev.url && /^https?:\/\//.test(ev.url) && <a href={ev.url} target="_blank" rel="noreferrer noopener">{ev.url.replace(/^https?:\/\/(www\.)?/, '').slice(0, 70)}</a>}
              <code className="ev-data">{ev.data}</code>
            </>
          )}
        </span>
      )}
    </span>
  );
}
