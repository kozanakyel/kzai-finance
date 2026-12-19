import { useEffect, useState } from 'react';
import { api } from './api';
import type { MemoryItem } from './types';

const KINDS: MemoryItem['kind'][] = ['profile', 'preference', 'decision', 'open', 'finding', 'hypothesis', 'fact'];

/** Kirke's long-term memory: what it keeps between conversations. The owner reads, adds, pins and forgets here. */
export function Memory({ onClose }: { onClose: () => void }) {
  const [items, setItems] = useState<MemoryItem[]>([]);
  const [q, setQ] = useState('');
  const [text, setText] = useState('');
  const [kind, setKind] = useState<MemoryItem['kind']>('fact');
  const [error, setError] = useState<string | null>(null);

  const load = (query = q) => api.memory(query.trim() || undefined).then(setItems).catch((e) => setError(String(e)));
  useEffect(() => { load(''); }, []);

  const add = async () => {
    if (!text.trim()) return;
    await api.addMemory({ kind, text: text.trim() }).catch((e) => setError(String(e)));
    setText('');
    load();
  };
  const pin = async (m: MemoryItem) => { await api.editMemory(m.id, { pinned: !m.pinned }); load(); };
  const forget = async (m: MemoryItem) => { await api.forget(m.id); load(); };

  return (
    <aside className="drawer" aria-label="Memory">
      <header>
        <h2>Memory</h2>
        <button className="link" onClick={onClose}>Close</button>
      </header>
      <form onSubmit={(e) => { e.preventDefault(); load(); }}>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search memory" />
      </form>
      <div className="add">
        <select value={kind} onChange={(e) => setKind(e.target.value as MemoryItem['kind'])}>
          {KINDS.map((k) => <option key={k}>{k}</option>)}
        </select>
        <textarea value={text} onChange={(e) => setText(e.target.value)} rows={2} placeholder="Something Kirke should keep" />
        <button onClick={add} disabled={!text.trim()}>Keep</button>
      </div>
      {error && <p className="error">{error}</p>}
      <ul className="items">
        {items.map((m) => (
          <li key={m.id} className={m.pinned ? 'pinned' : ''}>
            <div className="meta mono">
              <span className="chip mem">M{m.id}</span>
              <span className={`kind ${m.kind}`}>{m.kind}</span>
              {m.auto && <span className="dim" title="Kept by Kirke on its own after a turn">auto</span>}
              {m.tags.map((t) => <span key={t} className="dim">#{t}</span>)}
            </div>
            <p>{m.text}</p>
            {m.conversation_id && <p className="dim src">from: {m.chat_title || `chat ${m.conversation_id}`}</p>}
            <div className="actions">
              <button className="link" onClick={() => pin(m)}>{m.pinned ? 'Unpin' : 'Pin'}</button>
              <button className="link" onClick={() => forget(m)}>Forget</button>
            </div>
          </li>
        ))}
        {!items.length && <li className="dim">Nothing kept yet.</li>}
      </ul>
    </aside>
  );
}
