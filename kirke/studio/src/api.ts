import type { Chat, Member, MemoryItem, Msg, Part, Status, TurnCost } from './types';

/** Signed in, but this account has no seat (not invited, or the seat was revoked). */
export class NoSeat extends Error {}

/** The server's ``detail`` when there is one, else the status and body. */
export async function failure(res: Response): Promise<Error> {
  const body = await res.text();
  if (res.status === 403) return new NoSeat(body);
  try {
    const detail = JSON.parse(body).detail;
    if (typeof detail === 'string') return new Error(detail);
  } catch { /* not JSON */ }
  return new Error(`${res.status}: ${body}`);
}

async function json<T>(res: Response): Promise<T> {
  if (res.status === 401) {
    // Cloudflare Access sends the browser to its login when the session has ended.
    window.location.reload();
    throw new Error('signed out');
  }
  if (!res.ok) throw await failure(res);
  return res.json() as Promise<T>;
}

const send = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: body === undefined ? undefined : JSON.stringify(body),
  credentials: 'same-origin',
});

export const api = {
  status: () => fetch('/api/status', { credentials: 'same-origin' }).then(json<Status>),
  chats: () => fetch('/api/conversations', { credentials: 'same-origin' }).then(json<Chat[]>),
  newChat: () => fetch('/api/conversations', send('POST', {})).then(json<{ id: number }>),
  messages: (id: number) => fetch(`/api/conversations/${id}/messages`, { credentials: 'same-origin' }).then(json<any[]>).then(fromUi),
  turns: (id: number) => fetch(`/api/conversations/${id}/turns`, { credentials: 'same-origin' }).then(json<TurnCost[]>),
  memory: (q?: string) => fetch(`/api/memory${q ? `?q=${encodeURIComponent(q)}` : ''}`, { credentials: 'same-origin' }).then(json<MemoryItem[]>),
  addMemory: (item: Partial<MemoryItem>) => fetch('/api/memory', send('POST', item)).then(json<MemoryItem>),
  editMemory: (id: number, item: Partial<MemoryItem>) => fetch(`/api/memory/${id}`, send('PATCH', item)).then(json<MemoryItem>),
  renameChat: (id: number, title: string) => fetch(`/api/conversations/${id}`, send('PATCH', { title })).then(json<{ id: number; title: string }>),
  deleteChat: (id: number) => fetch(`/api/conversations/${id}`, send('DELETE')).then((r) => { if (!r.ok) throw new Error(String(r.status)); }),
  forget: (id: number) => fetch(`/api/memory/${id}`, send('DELETE')).then(json<unknown>),
  members: () => fetch('/api/members', { credentials: 'same-origin' }).then(json<Member[]>),
  addMember: (email: string, budget_usd?: number) => fetch('/api/members', send('POST', { email, budget_usd })).then(json<Member>),
  decide: (id: number, action: 'approve' | 'reject' | 'revoke') => fetch(`/api/members/${id}/${action}`, send('POST')).then(json<Member>),
  setTrial: (id: number, budget_usd: number) => fetch(`/api/members/${id}`, send('PATCH', { budget_usd })).then(json<Member>),
};

/** The server's stored turns (AI SDK UI messages) as the UI's messages. */
export function fromUi(messages: any[]): Msg[] {
  const out: Msg[] = [];
  for (const m of messages) {
    if (m.role !== 'user' && m.role !== 'assistant') continue;
    const parts: Part[] = [];
    (m.parts || []).forEach((p: any, i: number) => {
      if (p.type === 'text' && p.text) parts.push({ kind: 'text', id: `${m.id}-${i}`, text: p.text });
      else if (typeof p.type === 'string' && p.type.startsWith('tool-'))
        parts.push({
          kind: 'tool', id: p.toolCallId, name: p.type.slice(5), input: p.input, output: p.output,
          state: p.state === 'output-error' ? 'error' : p.state === 'output-available' ? 'done' : 'running', error: p.errorText,
        });
    });
    // The server splits an answer into one message per model step; the UI shows one answer per turn.
    const last = out[out.length - 1];
    if (last && last.role === m.role && m.role === 'assistant') last.parts.push(...parts);
    else out.push({ id: m.id, role: m.role, parts });
  }
  return out;
}
