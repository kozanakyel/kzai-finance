import { useEffect, useState } from 'react';
import { api } from './api';
import type { Member } from './types';

const ORDER: Member['status'][] = ['pending', 'active', 'revoked', 'rejected'];
const HEAD: Record<Member['status'], string> = { pending: 'Waiting for you', active: 'Guests', revoked: 'Revoked', rejected: 'Rejected' };

/** The owner's panel: who asked for a seat, who has one, what each guest has spent of their trial. */
export function Members({ onClose }: { onClose: () => void }) {
  const [rows, setRows] = useState<Member[]>([]);
  const [email, setEmail] = useState('');
  const [busy, setBusy] = useState<number | 'add' | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () => api.members().then(setRows).catch((e) => setError(String(e.message || e)));
  useEffect(() => { load(); }, []);

  const act = async (m: Member, action: 'approve' | 'reject' | 'revoke') => {
    if (action === 'revoke' && !window.confirm(`Close ${m.email}'s seat? Their chats stay, but they can no longer sign in.`)) return;
    setBusy(m.id);
    setError(null);
    try { await api.decide(m.id, action); } catch (e) { setError(String((e as Error).message)); }
    setBusy(null);
    load();
  };
  const trial = async (m: Member) => {
    const value = window.prompt(`Trial budget for ${m.email} in dollars (used so far: $${(m.spent_usd || 0).toFixed(2)})`, String(m.budget_usd ?? 5));
    if (value === null || value.trim() === '' || Number.isNaN(Number(value))) return;
    try { await api.setTrial(m.id, Number(value)); } catch (e) { setError(String((e as Error).message)); }
    load();
  };
  const add = async () => {
    if (!email.trim()) return;
    setBusy('add');
    setError(null);
    try { await api.addMember(email.trim()); setEmail(''); } catch (e) { setError(String((e as Error).message)); }
    setBusy(null);
    load();
  };

  const guests = rows.filter((m) => m.role === 'guest');
  return (
    <aside className="drawer members" aria-label="Members">
      <header>
        <h2>Members</h2>
        <button className="link" onClick={onClose}>Close</button>
      </header>
      <p className="dim">
        Requests from kirkeai.org/studio land here. Approving one lets that email past Cloudflare Access, sends a welcome
        mail and gives a one-time trial. Revoking closes the seat at once.
      </p>
      <form className="add-member" onSubmit={(e) => { e.preventDefault(); add(); }}>
        <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Let someone in: their email" aria-label="Email to let in" />
        <button disabled={busy === 'add'}>{busy === 'add' ? 'Adding…' : 'Add'}</button>
      </form>
      {error && <p className="error">{error}</p>}
      {ORDER.map((status) => {
        const group = guests.filter((m) => m.status === status);
        if (!group.length) return null;
        return (
          <section key={status}>
            <h3>{HEAD[status]} <span className="mono dim">{group.length}</span></h3>
            <ul className="items">
              {group.map((m) => (
                <li key={m.id}>
                  <div className="meta">
                    <span className="mono">{m.email}</span>
                    {m.requested_at && <span className="kind">{new Date(m.requested_at).toLocaleDateString()}</span>}
                  </div>
                  {m.note && <p className="dim">“{m.note}”</p>}
                  {status === 'active' && (
                    <p className="mono">
                      ${(m.spent_usd || 0).toFixed(2)} of ${(m.budget_usd ?? 0).toFixed(2)} used
                      {m.exhausted && ' · trial used up'}
                      {!m.access_synced && ' · Access list not updated yet'}
                      {!m.welcomed && ' · welcome mail not sent yet'}
                    </p>
                  )}
                  <div className="actions">
                    {status === 'pending' && <>
                      <button className="link" disabled={busy === m.id} onClick={() => act(m, 'reject')}>Reject</button>
                      <button disabled={busy === m.id} onClick={() => act(m, 'approve')}>Approve</button>
                    </>}
                    {status === 'active' && <>
                      <button className="link" onClick={() => trial(m)}>Trial budget</button>
                      <button className="link" disabled={busy === m.id} onClick={() => act(m, 'revoke')}>Revoke</button>
                    </>}
                    {(status === 'revoked' || status === 'rejected') && (
                      <button className="link" disabled={busy === m.id} onClick={() => act(m, 'approve')}>Let in again</button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          </section>
        );
      })}
      {!guests.length && <p className="dim">No requests yet.</p>}
    </aside>
  );
}
