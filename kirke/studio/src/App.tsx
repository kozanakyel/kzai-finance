import { useCallback, useEffect, useMemo, useRef, useState, type CSSProperties, type KeyboardEvent as KeyEvent, type PointerEvent as PtrEvent } from 'react';
import { LiveActivity, Toasts, TurnSummary, describe, modelName, type Toast } from './Activity';
import { NoSeat, api } from './api';
import { boardCards, loadMarks, saveMarks, type Marks } from './board';
import { BudgetChip, BudgetPanel, MODE_TEXT } from './Budget';
import { CardBody, cardLabel } from './cards/Cards';
import { Markdown } from './Markdown';
import { Members } from './Members';
import { Memory } from './Memory';
import { streamTurn, type StreamEvent } from './stream';
import type { ActivityEvent, BoardCard, Chat, Msg, Part, Status, ToolPart, TurnDone } from './types';

// Chats in a sidebar on the left, the conversation in the middle (the owner's messages in bubbles on the right,
// Kirke's answers beside its mark), and every chart, figure, table and file on the board at the right. On a phone the
// sidebar is a drawer and the conversation and the board are tabs.

const TOOL_TEXT: Record<string, string> = {
  ask_desks: 'Asking the desks',
  ask_kzai: 'Asking KZAI',
  research: 'Researching the web',
  remember: 'Keeping a note',
  forget: 'Forgetting a note',
  memory_search: 'Searching memory',
  draw_chart: 'Drawing a chart',
  plot: 'Plotting',
  stats: 'Figures',
  table: 'Table',
  draft_report: 'Drafting a report',
};

const uid = () => Math.random().toString(36).slice(2, 10);

function apply(msgs: Msg[], e: StreamEvent): Msg[] {
  const last = msgs[msgs.length - 1];
  if (!last || last.role !== 'assistant') return msgs;
  const parts = [...last.parts];
  const tool = (id: string) => parts.findIndex((p) => p.kind === 'tool' && p.id === id);
  switch (e.type) {
    case 'text-start':
      parts.push({ kind: 'text', id: e.id, text: '' });
      break;
    case 'text-delta': {
      const i = parts.findIndex((p) => p.kind === 'text' && p.id === e.id);
      if (i >= 0) parts[i] = { ...(parts[i] as any), text: (parts[i] as any).text + e.delta };
      else parts.push({ kind: 'text', id: e.id, text: e.delta });
      break;
    }
    case 'tool-input-start':
      if (tool(e.toolCallId) < 0) parts.push({ kind: 'tool', id: e.toolCallId, name: e.toolName, state: 'running' });
      break;
    case 'tool-input-available': {
      const i = tool(e.toolCallId);
      const p: ToolPart = { kind: 'tool', id: e.toolCallId, name: e.toolName, input: e.input, state: 'running' };
      if (i >= 0) parts[i] = { ...(parts[i] as ToolPart), input: e.input };
      else parts.push(p);
      break;
    }
    case 'tool-output-available': {
      const i = tool(e.toolCallId);
      if (i >= 0) parts[i] = { ...(parts[i] as ToolPart), output: e.output, state: 'done' };
      break;
    }
    case 'tool-output-error': {
      const i = tool(e.toolCallId);
      if (i >= 0) parts[i] = { ...(parts[i] as ToolPart), error: e.errorText, state: 'error' };
      break;
    }
    default:
      return msgs;
  }
  return [...msgs.slice(0, -1), { ...last, parts }];
}

function CardLink({ part, onShow }: { part: ToolPart; onShow: (key: string) => void }) {
  const o = part.output;
  if (o?.card === 'memory')
    return (
      <div className="memline">
        <span className="chip mem">{o.id}</span>
        <span>{o.action === 'kept' ? o.item?.text : 'Forgotten'}</span>
      </div>
    );
  const kind = o.card === 'vega' || o.card === 'plot' || o.card === 'chart' ? 'Chart' : o.card === 'html' ? 'Interactive page'
    : o.card === 'table' ? 'Table' : o.card === 'file' ? 'File' : o.card === 'stats' ? 'Figures' : o.card === 'kzai' ? 'KZAI answer'
    : o.card === 'research' ? 'Research' : 'Card';
  return (
    <button className="cardlink" onClick={() => onShow(part.id)}>
      <span className="ico" aria-hidden="true">
        <svg viewBox="0 0 24 24" width="16" height="16"><path d="M4 19V5M4 19h16M8 15l4-5 3 3 5-6" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>
      </span>
      <span className="txt"><span className="t">{o.title || o.name || o.chart || kind}</span><span className="k">{kind} · open in Charts →</span></span>
    </button>
  );
}

const isCard = (p: Part) => p.kind === 'tool' && p.state === 'done' && p.output?.ok !== false && !!p.output?.card;

/** A run of tool calls folds into one line; open it to see each step. */
function ToolFold({ parts }: { parts: ToolPart[] }) {
  const [open, setOpen] = useState(false);
  const running = parts.find((p) => p.state === 'running');
  const failed = parts.filter((p) => p.state === 'error' || p.output?.ok === false).length;
  const label = (p: ToolPart) => TOOL_TEXT[p.name] || p.name.replace(/_/g, ' ');
  const head = running ? `${label(running)}…` : `Used ${parts.length} tool${parts.length > 1 ? 's' : ''}`;
  return (
    <div className={`fold ${open ? 'open' : ''}`}>
      <button className="fold-head" onClick={() => setOpen(!open)} aria-expanded={open}>
        <svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true"><path d="m9 6 6 6-6 6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" /></svg>
        <span>{head}</span>
        {!running && <span className="dim">{[...new Set(parts.map(label))].slice(0, 3).join(' · ')}</span>}
        {failed > 0 && <span className="bad">{failed} failed</span>}
        {running && <span className="dots" />}
      </button>
      {open && (
        <ol className="fold-list">
          {parts.map((p) => {
            const bad = p.state === 'error' || p.output?.ok === false;
            return (
              <li key={p.id} className={bad ? 'bad' : p.state === 'running' ? 'run' : ''}>
                <span className="mark">{bad ? '×' : p.state === 'running' ? '·' : '✓'}</span>
                <span className="name">{label(p)}</span>
                <span className="detail mono">{bad ? (p.error || p.output?.error || 'failed') : p.output?.title || p.output?.name || ''}</span>
              </li>
            );
          })}
        </ol>
      )}
    </div>
  );
}

function Turn({ msg, onShow, running }: { msg: Msg; onShow: (key: string) => void; running: boolean }) {
  if (msg.role === 'user') {
    const text = msg.parts.map((p) => (p.kind === 'text' ? p.text : '')).join('\n');
    return <div className="turn user"><div className="bubble">{text}</div></div>;
  }
  // Text in order; consecutive plain tool calls fold into one line; cards become links to the board.
  const blocks: ({ kind: 'text'; part: Part } | { kind: 'card'; part: ToolPart } | { kind: 'tools'; parts: ToolPart[] })[] = [];
  for (const p of msg.parts) {
    if (p.kind === 'text') { if (p.text.trim()) blocks.push({ kind: 'text', part: p }); continue; }
    if (isCard(p)) { blocks.push({ kind: 'card', part: p }); continue; }
    const last = blocks[blocks.length - 1];
    if (last?.kind === 'tools') last.parts.push(p);
    else blocks.push({ kind: 'tools', parts: [p] });
  }
  return (
    <div className="turn kirke">
      <img className="avatar" src="/favicon.svg" alt="Kirke" />
      <div className="body">
        {running && <LiveActivity events={msg.activity || []} running={running} />}
        {blocks.map((b, i) =>
          b.kind === 'text' ? <Markdown key={b.part.id} text={(b.part as any).text} />
            : b.kind === 'card' ? <CardLink key={b.part.id} part={b.part} onShow={onShow} />
              : <ToolFold key={`f${i}-${b.parts[0].id}`} parts={b.parts} />)}
        {!running && <TurnSummary summary={msg.summary} cost={msg.cost} model={msg.model} />}
      </div>
    </div>
  );
}

const DAY = 86_400_000;
function groupChats(chats: Chat[]): [string, Chat[]][] {
  const today = new Date(); today.setHours(0, 0, 0, 0);
  const t0 = today.getTime();
  const groups: [string, Chat[]][] = [['Today', []], ['Yesterday', []], ['Previous 7 days', []], ['Older', []]];
  for (const c of chats) {
    const t = new Date(c.updated_at).getTime();
    groups[t >= t0 ? 0 : t >= t0 - DAY ? 1 : t >= t0 - 7 * DAY ? 2 : 3][1].push(c);
  }
  return groups.filter(([, cs]) => cs.length);
}

export function App() {
  const [status, setStatus] = useState<Status | null>(null);
  const [chats, setChats] = useState<Chat[]>([]);
  const [chat, setChat] = useState<number | null>(null);
  const [sureDel, setSureDel] = useState<number | null>(null);
  const deleteChat = async (id: number) => {
    if (sureDel !== id) { setSureDel(id); setTimeout(() => setSureDel((x) => (x === id ? null : x)), 4000); return; }
    setSureDel(null);
    try {
      await api.deleteChat(id);
      setChats((c) => c.filter((x) => x.id !== id));
      if (chat === id) setChat(null);
    } catch { setError('Could not delete the chat.'); }
  };
  // Inline rename: which chat is being renamed, and where (the sidebar row or the header).
  const [renaming, setRenaming] = useState<{ id: number; where: 'side' | 'head' } | null>(null);
  const [nameDraft, setNameDraft] = useState('');
  const renameOpen = useRef(false); // Enter and the blur that follows must save once
  const startRename = (id: number, where: 'side' | 'head') => {
    renameOpen.current = true;
    setRenaming({ id, where });
    setNameDraft(chats.find((c) => c.id === id)?.title || '');
  };
  const saveRename = async () => {
    if (!renaming || !renameOpen.current) return;
    renameOpen.current = false;
    const { id } = renaming;
    const next = nameDraft.replace(/\s+/g, ' ').trim();
    setRenaming(null);
    const before = chats.find((c) => c.id === id)?.title;
    if (!next || next === before) return;
    setChats((cs) => cs.map((c) => (c.id === id ? { ...c, title: next } : c)));
    try {
      const done = await api.renameChat(id, next);
      setChats((cs) => cs.map((c) => (c.id === id ? { ...c, title: done.title } : c)));
    } catch {
      setChats((cs) => cs.map((c) => (c.id === id ? { ...c, title: before ?? null } : c)));
      setError('Could not rename the chat.');
    }
  };
  const renameKeys = (e: KeyEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') { e.preventDefault(); void saveRename(); }
    if (e.key === 'Escape') { e.preventDefault(); renameOpen.current = false; setRenaming(null); }
  };
  const renameBox = (label: string) => (
    <input className="rename" value={nameDraft} maxLength={120} autoFocus aria-label={label}
      onChange={(e) => setNameDraft(e.target.value)} onKeyDown={renameKeys} onBlur={() => void saveRename()}
      onFocus={(e) => e.currentTarget.select()} />
  );
  const [nav, setNav] = useState(false);
  const [boardOpen, setBoardOpen] = useState(true);
  // The board's width in px after the owner dragged the divider (kept per browser); null = the default split.
  const [boardW, setBoardW] = useState<number | null>(() => Number(localStorage.getItem('studio-board-w')) || null);
  const [resizing, setResizing] = useState(false);
  const fitBoard = (w: number) => Math.round(Math.max(320, Math.min(window.innerWidth - 264 - 360, w)));
  const saveBoardW = (w: number | null) => {
    setBoardW(w);
    if (w === null) localStorage.removeItem('studio-board-w'); else localStorage.setItem('studio-board-w', String(w));
  };
  const drag = (e: PtrEvent<HTMLDivElement>) => {
    e.preventDefault();
    const el = e.currentTarget;
    el.setPointerCapture(e.pointerId);
    setResizing(true);
    let w = boardW ?? fitBoard(window.innerWidth * 0.38);
    const move = (ev: PointerEvent) => { w = fitBoard(window.innerWidth - ev.clientX); setBoardW(w); };
    const up = () => {
      el.removeEventListener('pointermove', move);
      el.removeEventListener('pointerup', up);
      el.removeEventListener('pointercancel', up);
      setResizing(false);
      saveBoardW(w);
    };
    el.addEventListener('pointermove', move);
    el.addEventListener('pointerup', up);
    el.addEventListener('pointercancel', up);
  };
  const nudge = (e: KeyEvent) => {
    const step = e.shiftKey ? 96 : 32;
    const w = boardW ?? fitBoard(window.innerWidth * 0.38);
    if (e.key === 'ArrowLeft') { e.preventDefault(); saveBoardW(fitBoard(w + step)); }
    if (e.key === 'ArrowRight') { e.preventDefault(); saveBoardW(fitBoard(w - step)); }
    if (e.key === 'Home' || e.key === 'Enter') { e.preventDefault(); saveBoardW(null); }
  };
  const [query, setQuery] = useState('');
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [draft, setDraft] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // ?members (the link in the owner's request mail) opens the Members panel.
  const [panel, setPanel] = useState<'memory' | 'budget' | 'members' | null>(
    () => (new URLSearchParams(window.location.search).has('members') ? 'members' : null));
  const [noSeat, setNoSeat] = useState(false);
  const [tab, setTab] = useState<'desk' | 'board'>('desk');
  const [marks, setMarks] = useState<Marks>({ hidden: [], pinned: [] });
  const [lastTurn, setLastTurn] = useState<TurnDone | null>(null);
  const [toasts, setToasts] = useState<Toast[]>([]);
  const abort = useRef<AbortController | null>(null);
  // A conversation made by the first message is already on screen; loading it would drop the streaming turn.
  const fresh = useRef<number | null>(null);
  const end = useRef<HTMLDivElement>(null);

  const refresh = useCallback(() => {
    api.status().then(setStatus).catch((e) => (e instanceof NoSeat ? setNoSeat(true) : setError(String(e.message || e))));
    api.chats().then(setChats).catch(() => {});
  }, []);
  useEffect(refresh, [refresh]);
  useEffect(() => {
    setLastTurn(null);
    if (chat === null) { setMsgs([]); return; }
    setMarks(loadMarks(chat));
    if (fresh.current === chat) return;
    Promise.all([api.messages(chat), api.turns(chat).catch(() => [])])
      .then(([loaded, turns]) => {
        // The n-th answer is the n-th stored turn: put its cost and the agents' totals under it.
        let i = 0;
        setMsgs(loaded.map((m) => {
          if (m.role !== 'assistant') return m;
          const t = turns[i++];
          return t ? { ...m, cost: t.cost.total_usd, summary: t.cost.activity || null } : m;
        }));
      })
      .catch((e) => setError(String(e)));
  }, [chat]);
  useEffect(() => { end.current?.scrollIntoView({ block: 'end' }); }, [msgs]);

  const cards = useMemo(() => boardCards(msgs), [msgs]);
  const shown = useMemo(() => {
    const visible = cards.filter((c) => !marks.hidden.includes(c.key));
    const pinned = visible.filter((c) => marks.pinned.includes(c.key));
    const rest = visible.filter((c) => !marks.pinned.includes(c.key)).reverse();
    return [...pinned, ...rest];
  }, [cards, marks]);

  const mark = (key: string, what: 'hide' | 'pin') => {
    if (chat === null) return;
    const next: Marks =
      what === 'hide'
        ? { ...marks, hidden: [...marks.hidden, key] }
        : { ...marks, pinned: marks.pinned.includes(key) ? marks.pinned.filter((k) => k !== key) : [...marks.pinned, key] };
    setMarks(next);
    saveMarks(chat, next);
  };

  const show = (key: string) => {
    setTab('board');
    setBoardOpen(true);
    if (marks.hidden.includes(key) && chat !== null) {
      const next = { ...marks, hidden: marks.hidden.filter((k) => k !== key) };
      setMarks(next);
      saveMarks(chat, next);
    }
    // Two frames: the first lets the panel open (it may have been closed), the second scrolls inside it.
    requestAnimationFrame(() => requestAnimationFrame(() => {
      const el = document.getElementById(`card-${key}`);
      el?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      el?.classList.add('flash');
      setTimeout(() => el?.classList.remove('flash'), 1200);
    }));
  };

  const send = async () => {
    const text = draft.trim();
    if (!text || busy) return;
    setError(null);
    setBusy(true);
    let id = chat;
    try {
      if (id === null) {
        id = (await api.newChat()).id;
        fresh.current = id;
        setChat(id);
      }
      const messageId = uid();
      setDraft('');
      setMsgs((m) => [...m, { id: messageId, role: 'user', parts: [{ kind: 'text', id: `${messageId}-0`, text }] }, { id: uid(), role: 'assistant', parts: [] }]);
      abort.current = new AbortController();
      await streamTurn(id, messageId, text, (e) => {
        if (e.type === 'data-activity') {
          const a = e.data as ActivityEvent;
          setMsgs((m) => {
            const last = m[m.length - 1];
            return [...m.slice(0, -1), { ...last, activity: [...(last.activity || []), a] }];
          });
          if ((/-start$/.test(a.kind) || a.kind === 'note') && !(a.kind === 'agent-start' && a.agent === 'kirke')) {
            const toast = { id: a.n + Math.random(), agent: a.agent, text: describe(a) };
            setToasts([toast]);
            setTimeout(() => setToasts((t) => t.filter((x) => x.id !== toast.id)), 3500);
          }
        } else if (e.type === 'data-turn') {
          const done = e.data as TurnDone;
          setLastTurn(done);
          setStatus((s) => (s ? { ...s, budget: done.budget } : s));
          setMsgs((m) => {
            const last = m[m.length - 1];
            return [...m.slice(0, -1), { ...last, summary: done.activity, cost: done.cost_usd, model: done.model }];
          });
        } else if (e.type === 'error') setError(e.errorText || 'The turn failed.');
        else setMsgs((m) => apply(m, e));
      }, abort.current.signal);
    } catch (e) {
      if ((e as Error).name !== 'AbortError') setError((e as Error).message || String(e));
    } finally {
      setBusy(false);
      abort.current = null;
      refresh();
    }
  };

  const mode = status?.budget.mode;
  const pick = (id: number | null) => { setChat(id); setNav(false); setTab('desk'); };
  const found = chats.filter((c) => !query.trim() || (c.title || '').toLowerCase().includes(query.trim().toLowerCase()));
  const title = chat === null ? 'New chat' : chats.find((c) => c.id === chat)?.title || `Conversation ${chat}`;
  const withBoard = cards.length > 0 && boardOpen;
  const guest = status?.role === 'guest';
  if (noSeat) return <NoSeatPage />;
  return (
    <div className={`studio tab-${tab} ${nav ? 'nav-open' : ''} ${withBoard ? 'with-board' : ''} ${resizing ? 'resizing' : ''}`}
      style={boardW ? ({ '--board-w': `${boardW}px` } as CSSProperties) : undefined}>
      <aside className="side" aria-label="Chats">
        <div className="brand">
          <img src="/favicon.svg" alt="" />
          <span className="word">KIRKE</span>
          <span className="sub">Studio</span>
        </div>
        <button className="new-chat" onClick={() => pick(null)}>
          <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path d="M12 5v14M5 12h14" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" /></svg>
          New chat
        </button>
        <label className="search">
          <svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true"><circle cx="11" cy="11" r="7" fill="none" stroke="currentColor" strokeWidth="2" /><path d="m20 20-3.5-3.5" stroke="currentColor" strokeWidth="2" /></svg>
          <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search chats" aria-label="Search chats" />
        </label>
        <nav className="chat-list">
          {groupChats(found).map(([label, cs]) => (
            <div key={label} className="group">
              <p className="group-label">{label}</p>
              {cs.map((c) => (
                <div key={c.id} className={`chat-row ${c.id === chat ? 'on' : ''} ${renaming?.id === c.id && renaming.where === 'side' ? 'editing' : ''}`}>
                  {renaming?.id === c.id && renaming.where === 'side' ? renameBox('Chat name') : (
                    <button className="chat-open" onClick={() => pick(c.id)} onDoubleClick={() => startRename(c.id, 'side')}
                      title={c.title ? `${c.title}\n(double-click to rename)` : undefined}>{c.title || `Conversation ${c.id}`}</button>
                  )}
                  <button className="chat-ren" onClick={() => startRename(c.id, 'side')} aria-label="Rename this chat" title="Rename">
                    <svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true"><path d="M4 20h4L19 9l-4-4L4 16v4ZM13.5 6.5l4 4" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>
                  </button>
                  <button className={`chat-del ${sureDel === c.id ? 'sure' : ''}`} onClick={() => deleteChat(c.id)}
                    aria-label="Delete this chat" title="Delete this chat (its cost stays in the budget)">
                    {sureDel === c.id ? 'Delete?' : (
                      <svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true"><path d="M5 7h14M10 7V5h4v2M7 7l1 12h8l1-12" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>
                    )}
                  </button>
                </div>
              ))}
            </div>
          ))}
          {!found.length && <p className="group-label">{chats.length ? 'No chat matches.' : 'Your chats will be listed here.'}</p>}
        </nav>
        <div className="side-foot">
          <button className="foot-row" onClick={() => setPanel(panel === 'memory' ? null : 'memory')}>
            <span>Memory</span><span className="mono kz">{status ? `${status.memory_items} notes` : ''}</span>
          </button>
          {status?.role === 'owner' && (
            <button className="foot-row" onClick={() => setPanel(panel === 'members' ? null : 'members')}>
              <span>Members</span><span className="mono kz">guests</span>
            </button>
          )}
          {status && <BudgetChip budget={status.budget} onClick={() => setPanel(panel === 'budget' ? null : 'budget')} />}
          {status && (
            <div className="who-am-i" title={status.email}>
              <span className="avatar-u">{(status.name || status.email || '?').slice(0, 1).toUpperCase()}</span>
              <span className="name">{status.name}</span>
            </div>
          )}
        </div>
      </aside>
      <div className="scrim" onClick={() => setNav(false)} aria-hidden="true" />

      <section className="chat-col" aria-label="Conversation">
        <header className="chat-head">
          <button className="icon menu" onClick={() => setNav(true)} aria-label="Open chats">
            <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" /></svg>
          </button>
          {chat !== null && renaming?.id === chat && renaming.where === 'head' ? renameBox('Chat name') : chat !== null ? (
            <button className="chat-title editable" onClick={() => startRename(chat, 'head')} title="Rename this chat">
              <span>{title}</span>
              <svg viewBox="0 0 24 24" width="13" height="13" aria-hidden="true"><path d="M4 20h4L19 9l-4-4L4 16v4ZM13.5 6.5l4 4" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>
            </button>
          ) : <span className="chat-title">{title}</span>}
          {cards.length > 0 && (
            <>
              {/* Desktop: one button shows or hides the board panel. */}
              <button className={`board-toggle ${boardOpen ? 'on' : ''}`} onClick={() => setBoardOpen(!boardOpen)} aria-pressed={boardOpen}
                title={boardOpen ? 'Hide the charts panel' : 'Show the charts panel'}>
                <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2.5" fill="none" stroke="currentColor" strokeWidth="1.8" /><path d="M14 4v16" stroke="currentColor" strokeWidth="1.8" />{boardOpen && <rect x="14" y="4" width="7" height="16" rx="1" fill="currentColor" opacity=".35" />}</svg>
                <span>{boardOpen ? 'Hide charts' : 'Charts'}</span>
                <span className="count">{shown.length}</span>
              </button>
              {/* Phone: the conversation and the board are two tabs. */}
              <div className="view-tabs" role="tablist" aria-label="View">
                <button role="tab" aria-selected={tab === 'desk'} className={tab === 'desk' ? 'on' : ''} onClick={() => setTab('desk')}>Chat</button>
                <button role="tab" aria-selected={tab === 'board'} className={tab === 'board' ? 'on' : ''} onClick={() => setTab('board')}>Charts <span className="count">{shown.length}</span></button>
              </div>
            </>
          )}
        </header>
        <div className="turns">
          <div className="thread">
            {!msgs.length && (
              <div className="empty">
                <img src="/favicon.svg" alt="" />
                <h1>Ask Kirke.</h1>
                <p className="dim">Markets, the crowd, the week's news. Charts, figures, tables and files open in the Charts panel.</p>
              </div>
            )}
            {msgs.map((m, i) => <Turn key={m.id} msg={m} onShow={show} running={busy && i === msgs.length - 1} />)}
            {busy && !(msgs[msgs.length - 1]?.activity || []).length && <div className="thinking"><span className="dots" /></div>}
            {error && <p className="error">{error}</p>}
            {lastTurn?.compacted && !busy && <p className="turn-cost mono dim">Earlier turns were summarised to keep the chat short.</p>}
            <div ref={end} />
          </div>
        </div>
        <Toasts toasts={toasts} />
        <form className="composer" onSubmit={(e) => { e.preventDefault(); send(); }}>
          <div className="box">
            {mode && mode !== 'normal' && (
              <p className={`mode-note ${mode}`}>
                {mode === 'eco' && (guest ? 'Most of your trial is used: Haiku answers now.' : 'Eco mode: Haiku answers to save the budget.')}
                {mode === 'deepseek' && 'DeepSeek mode: research is off until next month.'}
                {mode === 'stop' && (guest ? 'Your trial is used up. Thank you for trying Kirke Studio.' : 'The month\'s budget is spent: paid tools are off.')}
              </p>
            )}
            <textarea
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); } }}
              placeholder={msgs.length ? 'Reply to Kirke…' : 'Ask Kirke anything about the market…'}
              aria-label="Message Kirke"
              rows={2}
            />
            <div className="box-row">
              {status && <span className="model-chip" title="The model Kirke answers with now">{modelName(status.budget.model)}</span>}
              {mode && <span className={`mode-chip ${mode}`}>{MODE_TEXT[mode]}</span>}
              <span className="hint">Enter to send · Shift+Enter for a new line</span>
              {busy ? (
                <button type="button" className="send stop" aria-label="Stop" title="Stop" onClick={() => abort.current?.abort()}><span className="sq" /></button>
              ) : (
                <button type="submit" className="send" aria-label="Send" title="Send" disabled={!draft.trim()}>
                  <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M12 19V5M5 12l7-7 7 7" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" /></svg>
                </button>
              )}
            </div>
          </div>
        </form>
      </section>

      <section className="board" aria-label="Charts">
        <div className="divider" role="separator" aria-orientation="vertical" aria-label="Resize the charts panel (double-click to reset)"
          aria-valuenow={boardW ?? undefined} tabIndex={0} onPointerDown={drag} onKeyDown={nudge} onDoubleClick={() => saveBoardW(null)} />
        <header className="board-head">
          <span>Charts</span>
          <div className="view-tabs" role="tablist" aria-label="View">
            <button role="tab" aria-selected={false} onClick={() => setTab('desk')}>Chat</button>
            <button role="tab" aria-selected={true} className="on">Charts <span className="count">{shown.length}</span></button>
          </div>
          <button className="icon" onClick={() => { setBoardOpen(false); setTab('desk'); }} aria-label="Close the charts panel">
            <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" /></svg>
          </button>
        </header>
        <div className="board-cards">
          {!shown.length && <p className="dim board-empty">Charts, figures, tables and files Kirke makes appear here.</p>}
          {shown.map((c: BoardCard) => (
            <article key={c.key} id={`card-${c.key}`} className={`card ${c.card} ${marks.pinned.includes(c.key) ? 'pinned' : ''}`}>
              <div className="card-head">
                <span>{cardLabel(c)} · turn {c.turn}</span>
                <span>
                  <button className="link" onClick={() => mark(c.key, 'pin')}>{marks.pinned.includes(c.key) ? 'Unpin' : 'Pin'}</button>
                  <button className="link" onClick={() => mark(c.key, 'hide')}>Hide</button>
                </span>
              </div>
              <CardBody card={c} />
            </article>
          ))}
        </div>
      </section>

      {panel === 'memory' && <Memory onClose={() => { setPanel(null); refresh(); }} />}
      {panel === 'budget' && status && <BudgetPanel status={status} onClose={() => setPanel(null)} />}
      {panel === 'members' && status?.role === 'owner' && <Members onClose={() => setPanel(null)} />}
    </div>
  );
}

/** Signed in through Cloudflare Access, but this email has no seat (not invited yet, or revoked). */
function NoSeatPage() {
  return (
    <main className="no-seat">
      <img src="/favicon.svg" alt="" />
      <h1>No seat yet</h1>
      <p>Kirke Studio is invite only, and this email does not have a seat. Ask for one on the waitlist: a person reads
        every request.</p>
      <p><a className="btn-link" href="https://kirkeai.org/studio">Join the waitlist</a></p>
    </main>
  );
}
