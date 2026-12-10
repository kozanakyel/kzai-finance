import { useState } from 'react';
import type { Copy } from '../copy';

type State = 'idle' | 'sending' | 'done' | 'unknown' | 'failed';

const TOKEN = /^[A-Za-z0-9_-]{16,128}$/;

// /unsubscribe?token=...: the link under every mail. Opening the page changes nothing (mail
// scanners open links too); the button posts the token to the Worker, which hands it to the desk.
export function Unsubscribe({ t }: { t: Copy }) {
  const [token] = useState(() => new URLSearchParams(window.location.search).get('token') ?? '');
  const [state, setState] = useState<State>(TOKEN.test(token) ? 'idle' : 'unknown');

  const stop = async () => {
    setState('sending');
    try {
      const answer = await fetch('/api/unsubscribe', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ token }),
      });
      if (answer.ok) {
        setState('done');
        return;
      }
      const body = (await answer.json().catch(() => null)) as { detail?: unknown } | null;
      setState(answer.status === 422 || body?.detail === 'unknown_token' ? 'unknown' : 'failed');
    } catch {
      setState('failed');
    }
  };

  const said = state === 'done' ? t.stopDone : state === 'unknown' ? t.stopUnknown : state === 'failed' ? t.stopFailed : null;

  return (
    <main style={{ background: 'var(--ground)' }}>
      <div style={{ maxWidth: 640, margin: '0 auto', padding: '72px 28px 110px' }}>
        <h1 style={{ font: '300 clamp(32px, 4.4vw, 48px)/1.06 var(--display)', letterSpacing: '-0.012em', margin: 0, textWrap: 'balance' }}>{t.stopTitle}</h1>
        {state !== 'done' && state !== 'unknown' && (
          <>
            <p style={{ fontSize: 18, color: 'rgba(242,233,216,.62)', margin: '18px 0 0' }}>{t.stopBody}</p>
            <button
              type="button"
              onClick={stop}
              disabled={state === 'sending'}
              className="k-btn"
              style={{ marginTop: 26, background: '#F2E9D8', color: '#0A0A0A', border: 0, borderRadius: 0, padding: '15px 26px', font: '600 16.5px var(--sans)', minHeight: 52, transition: 'background .2s' }}
            >
              {state === 'sending' ? t.sending : t.stopButton}
            </button>
          </>
        )}
        {said && (
          <p role="status" style={{ margin: '24px 0 0', background: state === 'done' ? '#23465a' : 'rgba(226,98,58,.12)', color: '#F2E9D8', border: state === 'done' ? 0 : '1px solid #E2623A', borderRadius: 0, padding: '14px 16px', fontSize: 16 }}>{said}</p>
        )}
        <p style={{ margin: '30px 0 0' }}><a href="/">{t.backHome}</a></p>
      </div>
    </main>
  );
}
