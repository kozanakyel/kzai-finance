import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { LiveActivity, Toasts, TurnSummary, describe, type Toast } from './Activity';
import { api } from './api';
import { boardCards, loadMarks, saveMarks, type Marks } from './board';
import { BudgetChip, BudgetPanel } from './Budget';
import { CardBody, cardLabel } from './cards/Cards';
import { Markdown } from './Markdown';
import { Memory } from './Memory';
import { streamTurn, type StreamEvent } from './stream';
import type { ActivityEvent, BoardCard, Chat, Msg, Part, Status, ToolPart, TurnDone } from './types';

// "Desk + Board": the conversation on the left, every chart, figure, table and file the conversation made on
// the right. On a phone the two are tabs.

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

function ToolRow({ part, onShow }: { part: ToolPart; onShow: (key: string) => void }) {
  const o = part.output;
  const label = TOOL_TEXT[part.name] || part.name;
  if (part.state === 'error' || o?.ok === false)
    return <div className="tool err"><span>{label}</span><span className="dim">{part.error || o?.error || 'failed'}</span></div>;
  if (part.state === 'running') return <div className="tool run"><span>{label}</span><span className="dots" /></div>;
  if (o?.card === 'memory')
    return (
      <div className="tool mem">
        <span className="chip mem">{o.id}</span>
        <span>{o.action === 'kept' ? o.item?.text : 'Forgotten'}</span>
      </div>
    );
  if (o?.card)
    return (
      <button className="tool card" onClick={() => onShow(part.id)}>
        <span>{label}</span>
        <span className="mono">{o.title || o.name || o.chart || ''}</span>
        <span className="go">board →</span>
      </button>
    );
  return <div className="tool"><span>{label}</span></div>;
}

function Turn({ msg, onShow, running }: { msg: Msg; onShow: (key: string) => void; running: boolean }) {
  if (msg.role === 'user') {
    const text = msg.parts.map((p) => (p.kind === 'text' ? p.text : '')).join('\n');
    return <div className="turn user"><p>{text}</p></div>;
  }
  return (
    <div className="turn kirke">
      {running && <LiveActivity events={msg.activity || []} running={running} />}
      {msg.parts.map((p: Part) => (p.kind === 'text' ? <Markdown key={p.id} text={p.text} /> : <ToolRow key={p.id} part={p} onShow={onShow} />))}
      {!running && <TurnSummary summary={msg.summary} cost={msg.cost} model={msg.model} />}
    </div>
  );
}

export function App() {
  const [status, setStatus] = useState<Status | null>(null);
  const [chats, setChats] = useState<Chat[]>([]);
  const [chat, setChat] = useState<number | null>(null);
  const [sureDel, setSureDel] = useState(false);
  const deleteChat = async () => {
    if (chat === null) return;
    if (!sureDel) { setSureDel(true); setTimeout(() => setSureDel(false), 4000); return; }
    setSureDel(false);
    try {
      await api.deleteChat(chat);
      setChats((c) => c.filter((x) => x.id !== chat));
      setChat(null);
    } catch { setError('Could not delete the chat.'); }
  };
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [draft, setDraft] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [panel, setPanel] = useState<'memory' | 'budget' | null>(null);
  const [tab, setTab] = useState<'desk' | 'board'>('desk');
  const [marks, setMarks] = useState<Marks>({ hidden: [], pinned: [] });
  const [lastTurn, setLastTurn] = useState<TurnDone | null>(null);
  const [toasts, setToasts] = useState<Toast[]>([]);
  const abort = useRef<AbortController | null>(null);
  // A conversation made by the first message is already on screen; loading it would drop the streaming turn.
  const fresh = useRef<number | null>(null);
  const end = useRef<HTMLDivElement>(null);

  const refresh = useCallback(() => {
    api.status().then(setStatus).catch((e) => setError(String(e)));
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
    if (marks.hidden.includes(key) && chat !== null) {
      const next = { ...marks, hidden: marks.hidden.filter((k) => k !== key) };
      setMarks(next);
      saveMarks(chat, next);
    }
    requestAnimationFrame(() => {
      const el = document.getElementById(`card-${key}`);
      el?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      el?.classList.add('flash');
      setTimeout(() => el?.classList.remove('flash'), 1200);
    });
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
            setToasts((t) => [...t.slice(-3), toast]);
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
      if ((e as Error).name !== 'AbortError') setError(String(e));
    } finally {
      setBusy(false);
      abort.current = null;
      refresh();
    }
  };

  const mode = status?.budget.mode;
  return (
    <div className={`studio tab-${tab}`}>
      <header className="top">
        <div className="brand">
          <img src="/favicon.svg" alt="" />
          <span className="word">KIRKE</span>
          <span className="sub">Studio</span>
        </div>
        <select className="chats" value={chat ?? ''} onChange={(e) => setChat(e.target.value ? Number(e.target.value) : null)}>
          <option value="">New conversation</option>
          {chats.map((c) => <option key={c.id} value={c.id}>{c.title || `Conversation ${c.id}`}</option>)}
        </select>
        {chat !== null && (
          <button className={`link del-chat ${sureDel ? 'sure' : ''}`} onClick={deleteChat} title="Delete this conversation (its cost stays in the budget)">
            {sureDel ? 'Sure? Delete' : 'Delete'}
          </button>
        )}
        <nav className="tabs">
          <button className={tab === 'desk' ? 'on' : ''} onClick={() => setTab('desk')}>Chat</button>
          <button className={tab === 'board' ? 'on' : ''} onClick={() => setTab('board')}>Charts{cards.length ? ` ${shown.length}` : ''}</button>
        </nav>
        <div className="right">
          {status && (
            <span className="who-am-i">
              <span className="name">{status.name}</span>
              <span className="mono dim">{status.owner}</span>
            </span>
          )}
          {status && <span className="model-chip mono" title="The model Kirke answers with now">{status.budget.model.split(':').pop()}</span>}
          <button className="link" onClick={() => setPanel(panel === 'memory' ? null : 'memory')}>
            Memory{status ? ` ${status.memory_items}` : ''}
          </button>
          {status && <BudgetChip budget={status.budget} onClick={() => setPanel(panel === 'budget' ? null : 'budget')} />}
        </div>
      </header>

      <main className={cards.length ? "" : "no-board"}>
        <section className="desk-col" aria-label="Conversation">
          <div className="turns">
            {!msgs.length && (
              <div className="empty">
                <h1>Ask Kirke.</h1>
                <p className="dim">Markets, the crowd, the week's news. Charts, figures and files land on the board.</p>
              </div>
            )}
            {msgs.map((m, i) => <Turn key={m.id} msg={m} onShow={show} running={busy && i === msgs.length - 1} />)}
            {busy && !(msgs[msgs.length - 1]?.activity || []).length && <div className="thinking"><span className="dots" /></div>}
            {error && <p className="error">{error}</p>}
            {lastTurn?.compacted && !busy && <p className="turn-cost mono dim">Earlier turns were summarised to keep the chat short.</p>}
            <div ref={end} />
          </div>
          <form className="composer" onSubmit={(e) => { e.preventDefault(); send(); }}>
            {mode && mode !== 'normal' && (
              <p className={`mode-note ${mode}`}>
                {mode === 'eco' && 'Eco mode: Haiku answers to save the budget.'}
                {mode === 'deepseek' && 'DeepSeek mode: research is off until next month.'}
                {mode === 'stop' && 'The month\'s budget is spent: paid tools are off.'}
              </p>
            )}
            <textarea
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); } }}
              placeholder="Ask Kirke anything about the market…"
              rows={2}
            />
            {busy ? (
              <button type="button" className="send stop" aria-label="Stop" title="Stop" onClick={() => abort.current?.abort()}><span className="sq" /></button>
            ) : (
              <button type="submit" className="send" aria-label="Send" title="Send" disabled={!draft.trim()}>
                <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M12 19V5M5 12l7-7 7 7" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" /></svg>
              </button>
            )}
          </form>
        </section>

        <section className="board" aria-label="Board">
          {!shown.length && <p className="dim board-empty">The board fills as Kirke draws charts, figures, tables and files.</p>}
          {shown.map((c: BoardCard) => (
            <article key={c.key} id={`card-${c.key}`} className={`card ${c.card} ${marks.pinned.includes(c.key) ? 'pinned' : ''}`}>
              <div className="card-head mono">
                <span>{cardLabel(c)} · turn {c.turn}</span>
                <span>
                  <button className="link" onClick={() => mark(c.key, 'pin')}>{marks.pinned.includes(c.key) ? 'Unpin' : 'Pin'}</button>
                  <button className="link" onClick={() => mark(c.key, 'hide')}>Hide</button>
                </span>
              </div>
              <CardBody card={c} />
            </article>
          ))}
        </section>
      </main>

      <Toasts toasts={toasts} />
      {panel === 'memory' && <Memory onClose={() => { setPanel(null); refresh(); }} />}
      {panel === 'budget' && status && <BudgetPanel status={status} onClose={() => setPanel(null)} />}
    </div>
  );
}
