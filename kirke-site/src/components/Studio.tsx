import { useId, useState, type CSSProperties, type FormEvent } from 'react';
import type { Copy } from '../copy';

// kirkeai.org/studio: Kirke Studio, the chat with Kirke, invite only. Ported from the "1 · Window" design:
// the pitch and a waitlist form shaped like Studio's composer, a real Studio turn as the hero, four features,
// the toy-model card, two phone screens and the form again. The form posts to the site's Worker
// (/api/studio-access), which hands the email to the desk; a person decides in Studio.

const STUDIO_URL = 'https://studio.kirkeai.org';
const ACCENT = 'var(--kirke)';
const MUTED = '#8E8678';
const SOFT = '#C9C0B0';
const LINE = '#2A2724';

const wrap: CSSProperties = { maxWidth: 1240, margin: '0 auto', padding: '0 24px' };
const shot: CSSProperties = { display: 'block', width: '100%', height: 'auto', borderRadius: 14, border: `1px solid ${LINE}` };
const h2: CSSProperties = { margin: 0, font: '300 40px/1.05 var(--display)', textTransform: 'uppercase', letterSpacing: '.01em' };

type State = 'idle' | 'sending' | 'joined' | 'member' | 'email' | 'full' | 'busy' | 'failed';

async function outcome(answer: Response): Promise<State> {
  if (answer.ok) {
    const body = (await answer.json().catch(() => null)) as { status?: string } | null;
    return body?.status === 'member' ? 'member' : 'joined';
  }
  if (answer.status === 400 || answer.status === 422) return 'email';
  if (answer.status === 429) {
    const body = (await answer.json().catch(() => null)) as { detail?: unknown } | null;
    return body?.detail === 'full_today' ? 'full' : 'busy';
  }
  return 'failed';
}

/** One waitlist form; the page has two, and one sent request answers for both. */
function Waitlist({ t, state, onSend }: { t: Copy; state: State; onSend: (email: string) => void }) {
  const [email, setEmail] = useState('');
  const id = useId();
  if (state === 'joined' || state === 'member') {
    return (
      <p role="status" style={{ margin: 0, font: '17px/1.6 var(--sans)', color: '#E7DFCF', maxWidth: 620 }}>
        <span style={{ color: ACCENT }}>{t.studioJoinedWho}</span>{' '}
        {state === 'member' ? <>{t.studioAlreadyMember} <a href={STUDIO_URL}>{t.openStudio}</a></> : t.studioJoined}
      </p>
    );
  }
  const refusal = { email: t.studioBadEmail, full: t.studioFull, busy: t.studioBusy, failed: t.studioFailed }[state as 'email'];
  const send = (event: FormEvent) => {
    event.preventDefault();
    if (state !== 'sending') onSend(email.trim());
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, width: '100%', maxWidth: 620 }}>
      <form onSubmit={send} className="k-composer">
        <label htmlFor={id} className="k-sr">{t.studioEmail}</label>
        <input id={id} type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)}
          placeholder={t.studioEmail} />
        <button type="submit" disabled={state === 'sending'}>{state === 'sending' ? t.studioJoining : t.studioJoin}</button>
      </form>
      {refusal && <p role="alert" style={{ margin: 0, fontSize: 14, color: ACCENT }}>{refusal}</p>}
    </div>
  );
}

export function Studio({ t }: { t: Copy }) {
  const [state, setState] = useState<State>('idle');

  const join = async (email: string) => {
    setState('sending');
    try {
      const answer = await fetch('/api/studio-access', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ email }),
      });
      setState(await outcome(answer));
    } catch {
      setState('failed');
    }
  };

  return (
    <main className="k-studio" style={{ background: '#0C0B0A', color: 'var(--bone)' }}>
      <section style={{ maxWidth: 900, margin: '0 auto', padding: '56px 24px 40px', textAlign: 'center', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 20 }}>
        <p style={{ margin: 0, font: '500 14px var(--mono)', color: ACCENT }}>{t.studioEyebrow}</p>
        <h1 className="k-studio-h1">{t.studioH1}</h1>
        <p style={{ margin: 0, maxWidth: '36em', fontSize: 18, lineHeight: 1.55, color: SOFT }}>{t.studioLede}</p>
        <Waitlist t={t} state={state} onSend={join} />
        <p style={{ margin: 0, fontSize: 13, color: MUTED }}>{t.studioInvited} <a href={STUDIO_URL}>{t.openStudio}</a></p>
      </section>

      <section style={{ ...wrap, paddingBottom: 64, paddingTop: 8 }}>
        <div style={{ borderRadius: 18, padding: 10, background: '#141210', border: `1px solid ${LINE}`, boxShadow: '0 30px 80px rgba(226,98,58,0.10)' }}>
          <img src="/studio/studio-desktop-crowd.webp" alt={t.studioShotAlt} width={2400} height={1500}
            style={{ ...shot, border: 0, borderRadius: 10 }} />
        </div>
        <p style={{ margin: '12px 0 0', textAlign: 'center', fontSize: 13, color: MUTED }}>{t.studioShotCaption}</p>
      </section>

      <section style={{ ...wrap, paddingTop: 24, paddingBottom: 64 }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 240px), 1fr))', gap: 32 }}>
          {t.studioFeatures.map(([title, text]) => (
            <div key={title} style={{ borderTop: `1px solid ${LINE}`, paddingTop: 16 }}>
              <h3 style={{ margin: '0 0 8px', font: '600 17px var(--sans)' }}>{title}</h3>
              <p style={{ margin: 0, color: '#B8AFA0', fontSize: 15, lineHeight: 1.55 }}>{text}</p>
            </div>
          ))}
        </div>
      </section>

      <section style={{ ...wrap, paddingTop: 24, paddingBottom: 72, display: 'flex', flexWrap: 'wrap', gap: 48, alignItems: 'center' }}>
        <div style={{ flex: '1 1 360px', display: 'flex', flexDirection: 'column', gap: 16 }}>
          <h2 style={h2}>{t.studioPlayTitle}</h2>
          <p style={{ margin: 0, font: '18px/1.65 var(--sans)', color: '#E7DFCF' }}>{t.studioPlay}</p>
          <p style={{ margin: 0, fontSize: 14, color: MUTED }}>{t.studioPlayNote}</p>
        </div>
        <div style={{ flex: '1.2 1 440px' }}>
          <img src="/studio/card-cascade.webp" alt={t.studioCascadeAlt} width={1070} height={1010} loading="lazy" style={shot} />
        </div>
      </section>

      <section style={{ background: '#141210', borderTop: '1px solid #1F1D1B' }}>
        <div style={{ ...wrap, paddingTop: 64, paddingBottom: 64, display: 'flex', flexWrap: 'wrap', gap: 48, alignItems: 'center' }}>
          <div style={{ flex: '1 1 300px', display: 'flex', gap: 16, justifyContent: 'center' }}>
            <div style={{ flex: '0 1 240px' }}>
              <img src="/studio/studio-phone-chat.webp" alt={t.studioPhoneChatAlt} width={720} height={1558} loading="lazy" style={{ ...shot, borderRadius: 22 }} />
            </div>
            <div style={{ flex: '0 1 240px', marginTop: 48 }}>
              <img src="/studio/studio-phone-charts.webp" alt={t.studioPhoneChartsAlt} width={720} height={1558} loading="lazy" style={{ ...shot, borderRadius: 22 }} />
            </div>
          </div>
          <div id="waitlist" style={{ flex: '1 1 420px', display: 'flex', flexDirection: 'column', gap: 18 }}>
            <h2 style={h2}>{t.studioSeatTitle}</h2>
            <p style={{ margin: 0, color: SOFT, maxWidth: '32em', lineHeight: 1.55 }}>{t.studioSeat}</p>
            <Waitlist t={t} state={state} onSend={join} />
            <p style={{ margin: 0, fontSize: 13, color: MUTED }}>{t.studioPrivacy} <a href="/privacy">{t.privacyLink}</a></p>
          </div>
        </div>
      </section>
    </main>
  );
}
