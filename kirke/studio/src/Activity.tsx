import { useState } from 'react';
import type { ActivityEvent, ActivitySummary } from './types';

// What the agents are doing while the owner waits: one row per agent with what it does now and its running
// totals; after the turn, one line of totals that opens into the table per agent.

export function agentName(agent: string): string {
  if (agent === 'kirke') return 'Kirke';
  if (agent === 'kzai') return 'KZAI';
  if (agent === 'research') return 'Research';
  if (agent === 'summarizer') return 'Summary';
  if (agent.startsWith('desk_')) return `Desk · ${agent.slice(5).replace(/_/g, ' ')}`;
  return agent;
}

export const agentClass = (agent: string) => (agent.startsWith('desk_') ? 'desk' : agent);

export const tokens = (n: number) => (n >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : n >= 1e3 ? `${(n / 1e3).toFixed(1)}K` : String(n));
export const usd = (n: number) => (n >= 0.1 ? `$${n.toFixed(2)}` : `$${n.toFixed(3)}`);
// The model that answers: a fallback chain is named "a,b,c"; only the first one is the one at work unless it failed.
export const modelName = (m?: string | null) => (m ? (m.replace(/^fallback:/, '').split(',')[0].split(':').pop() || '') : '');

type Row = { agent: string; now: string; model: string | null; tin: number; tout: number; cost: number; requests: number; tools: number; done: boolean; error: boolean };

const TOOL_TEXT: Record<string, string> = {
  ask_desks: 'asking the desks', ask_kzai: 'asking KZAI', research: 'handing research over', remember: 'keeping a note',
  forget: 'forgetting a note', memory_search: 'searching memory', draw_chart: 'drawing a chart', plot: 'plotting',
  stats: 'setting figures', table: 'making a table', write_file: 'writing a file', draft_report: 'drafting a report',
  web_search: 'searching the web', web_fetch: 'reading a page',
};

export function describe(e: ActivityEvent): string {
  switch (e.kind) {
    case 'note': return e.say || '';
    case 'agent-start': return e.say || 'started';
    case 'agent-done': return 'done';
    case 'agent-error': return `failed: ${e.text || ''}`;
    case 'model-start': return `thinking${e.model ? ` · ${modelName(e.model)}` : ''}`;
    case 'model-done': return `answered · ${tokens((e.tokens_in || 0) + (e.tokens_out || 0))} tok · ${e.seconds}s`;
    case 'skill-done': return 'skill loaded';
    case 'skill-start': return e.say || 'loading a skill';
    case 'tool-start': {
      if (e.say) return e.say;
      const what = TOOL_TEXT[e.tool || ''] || (e.tool || '').replace(/_/g, ' ');
      return e.text ? `${what}: ${e.text}` : what;
    }
    case 'tool-done': return `${(e.tool || '').replace(/_/g, ' ')} ${e.ok === false ? 'refused' : 'done'} · ${e.seconds}s`;
    case 'tool-error': case 'skill-error': return `${e.tool} failed`;
    default: return e.kind;
  }
}

function rows(events: ActivityEvent[]): Row[] {
  const by = new Map<string, Row>();
  for (const e of events) {
    let r = by.get(e.agent);
    if (!r) {
      r = { agent: e.agent, now: '', model: null, tin: 0, tout: 0, cost: 0, requests: 0, tools: 0, done: false, error: false };
      by.set(e.agent, r);
    }
    if (e.kind === 'agent-start') r.done = false;
    if (e.kind === 'model-done') {
      r.tin += e.tokens_in || 0;
      r.tout += e.tokens_out || 0;
      r.cost += e.cost_usd || 0;
      r.requests += 1;
      r.model = e.model || r.model;
    }
    if (e.kind === 'model-start' && e.model) r.model = r.model || e.model;
    if (e.kind === 'tool-start' || e.kind === 'skill-start') r.tools += 1;
    if (e.kind === 'agent-done') r.done = true;
    if (e.kind === 'agent-error') { r.done = true; r.error = true; }
    if (e.kind !== 'note') r.now = describe(e);
  }
  return [...by.values()];
}

/** The one line under the chat: the latest step in plain English, and what Kirke said between its steps. */
export function StepLine({ events }: { events: ActivityEvent[] }) {
  const steps = events.filter((e) => e.say && e.kind !== 'note');
  const notes = events.filter((e) => e.kind === 'note' && e.say);
  const step = steps[steps.length - 1];
  const note = notes[notes.length - 1];
  if (!step && !note) return null;
  return (
    <div className="stepline" aria-live="polite">
      {step && <div className={`step ${agentClass(step.agent)}`}><i className="pulse" />{step.say}</div>}
      {note && (!step || note.n > step.n - 3) && <div className="say">“{note.say}”</div>}
    </div>
  );
}

/** The live view while a turn runs. */
export function LiveActivity({ events, running }: { events: ActivityEvent[]; running: boolean }) {
  if (!events.length) return null;
  const last = events[events.length - 1];
  return (
    <div className="activity live">
      {running && <StepLine events={events} />}
      <div className="activity-head mono"><span>Agents at work</span><span>{last.t.toFixed(1)}s</span></div>
      {rows(events).map((r) => (
        <div key={r.agent} className={`arow ${agentClass(r.agent)} ${r.done ? 'done' : running ? 'busy' : ''} ${r.error ? 'error' : ''}`}>
          <i className="pulse" />
          <span className="who">{agentName(r.agent)}</span>
          <span className="now">{r.now}</span>
          <span className="nums mono">
            {r.model && <span>{modelName(r.model)}</span>}
            <span>{tokens(r.tin + r.tout)} tok</span>
            <span>{usd(r.cost)}</span>
          </span>
        </div>
      ))}
    </div>
  );
}

/** The turn's totals, one line, opening into the table per agent. */
export function TurnSummary({ summary, cost, model }: { summary?: ActivitySummary | null; cost?: number; model?: string }) {
  const [open, setOpen] = useState(false);
  if (!summary && cost === undefined) return null;
  const total = cost ?? summary?.cost_usd ?? 0;
  return (
    <div className="turn-summary">
      <button className="summary-line mono" onClick={() => setOpen(!open)} disabled={!summary}>
        {summary && <span>{summary.agents.map((a) => agentName(a.agent)).join(' · ')}</span>}
        {summary && <span>{summary.requests} calls · {summary.tools} tools</span>}
        {summary && <span>{tokens(summary.tokens_in)} in · {tokens(summary.tokens_out)} out</span>}
        <span>{usd(total)}</span>
        {summary && <span>{summary.seconds}s</span>}
        {model && <span>{modelName(model)}</span>}
        {summary && <span className="open">{open ? '−' : '+'}</span>}
      </button>
      {open && summary && (
        <table className="agents-table">
          <thead><tr><th>Agent</th><th>Model</th><th>Calls</th><th>Tools</th><th>Tokens in</th><th>Out</th><th>Cost</th><th>Time</th></tr></thead>
          <tbody>
            {summary.agents.map((a) => (
              <tr key={a.agent}>
                <td className={`who ${agentClass(a.agent)}`}>{agentName(a.agent)}</td>
                <td className="mono">{modelName(a.model)}</td>
                <td className="n">{a.requests}</td><td className="n">{a.tools}</td>
                <td className="n">{tokens(a.tokens_in)}</td><td className="n">{tokens(a.tokens_out)}</td>
                <td className="n">{usd(a.cost_usd)}</td><td className="n">{a.seconds}s</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

/** Each step as a short notice in the corner while it happens. */
export type Toast = { id: number; agent: string; text: string };
export function Toasts({ toasts }: { toasts: Toast[] }) {
  return (
    <div className="toasts" aria-live="polite">
      {toasts.map((t) => (
        <div key={t.id} className={`toast ${agentClass(t.agent)}`}>
          <span className="who">{agentName(t.agent)}</span>
          <span>{t.text}</span>
        </div>
      ))}
    </div>
  );
}
