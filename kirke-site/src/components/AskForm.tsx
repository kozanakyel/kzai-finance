import { useState, type CSSProperties, type FormEvent } from 'react';
import type { Copy } from '../copy';
import { LATEST_HREF } from '../issues';

const MIN_QUESTION = 10;
const MAX_QUESTION = 600;

const label: CSSProperties = { fontFamily: 'var(--mono)', fontSize: 12, letterSpacing: '0.1em', color: '#6b5f53' };

const check: CSSProperties = { display: 'flex', gap: 10, alignItems: 'flex-start', fontSize: 14, color: '#4a4038' };
const checkBox: CSSProperties = { width: 18, height: 18, marginTop: 2, accentColor: '#17120e', flex: 'none' };

const langChoice = (active: boolean): CSSProperties => ({
  border: '1px solid #17120e',
  borderRadius: 999,
  padding: '8px 16px',
  cursor: 'pointer',
  minHeight: 40,
  font: '14px var(--sans)',
  background: active ? '#17120e' : 'transparent',
  color: active ? '#f2e9d8' : '#17120e',
});

// What the desk said about the question, or why it never got there.
type Refusal = 'open' | 'full' | 'busy' | 'closed' | 'invalid' | 'failed' | 'network';
type State = 'idle' | 'sending' | 'ok' | Refusal;

// The site is in English, but a question may be written in English or Turkish: the form says which.
type QuestionLang = 'en' | 'tr';

const SENTENCE = {
  open: 'askOpen',
  full: 'askFull',
  busy: 'askBusy',
  closed: 'askClosed',
  invalid: 'askInvalid',
  failed: 'askFailed',
  network: 'askNetwork',
} as const satisfies Record<Refusal, keyof Copy>;

async function outcome(answer: Response): Promise<State> {
  if (answer.status === 201) return 'ok';
  if (answer.status === 409) return 'open';
  if (answer.status === 503) return 'closed';
  if (answer.status === 400 || answer.status === 422) return 'invalid';
  if (answer.status === 429) {
    // The desk's daily five, or the site's own limit on tries per minute.
    const body = (await answer.json().catch(() => null)) as { detail?: unknown } | null;
    return body?.detail === 'full_today' ? 'full' : 'busy';
  }
  return 'failed';
}

// The question card. It posts to the site's own Worker (/api/requests), which checks the fields
// and hands the question to the desk. Nothing is answered automatically: a person reads it.
export function AskForm({ t }: { t: Copy }) {
  const [question, setQuestion] = useState('');
  const [email, setEmail] = useState('');
  const [asked, setAsked] = useState<QuestionLang>('en');
  const [weekly, setWeekly] = useState(false);
  const [consent, setConsent] = useState(false);
  const [open, setOpen] = useState(false);
  const [state, setState] = useState<State>('idle');

  const send = async (event: FormEvent) => {
    event.preventDefault();
    // The email and consent fields appear once the question is touched; show them before sending.
    if (!open) {
      setOpen(true);
      return;
    }
    setState('sending');
    try {
      const answer = await fetch('/api/requests', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ question: question.trim(), email: email.trim(), lang: asked, weekly_opt_in: weekly, consent }),
      });
      setState(await outcome(answer));
    } catch {
      setState('network');
    }
  };

  const sending = state === 'sending';
  const refusal = state !== 'idle' && state !== 'sending' && state !== 'ok' ? t[SENTENCE[state]] : null;

  return (
    <form
      id="ask"
      onSubmit={send}
      className="k-rise"
      style={{ flex: '1 1 420px', minWidth: 0, maxWidth: 520, background: '#f7f0e2', color: '#17120e', border: '2px solid #17120e', borderRadius: 18, boxShadow: '8px 8px 0 #17120e', padding: 24, display: 'flex', flexDirection: 'column', gap: 14, position: 'relative', zIndex: 2, animationDelay: '.12s', scrollMarginTop: 20 }}
    >
      {state === 'ok' ? (
        <div role="status" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div style={label}>{t.labelQuestion}</div>
          <p style={{ margin: 0, font: 'italic 500 18px/1.4 var(--serif)', color: '#4a4038', overflowWrap: 'anywhere' }}>“{question.trim()}”</p>
          <p style={{ margin: 0, background: '#23465a', color: '#f2e9d8', borderRadius: 12, padding: '14px 16px', fontSize: 16, lineHeight: 1.5 }}>{t.askOk}</p>
          <a href={LATEST_HREF} style={{ fontWeight: 600 }}>{t.readLatest}</a>
        </div>
      ) : (
        <>
          <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: '6px 12px' }}>
            <label htmlFor="ask-question" style={label}>{t.labelQuestion}</label>
            <span aria-hidden="true" style={{ ...label, letterSpacing: 0 }}>{question.length}/{MAX_QUESTION}</span>
          </div>
          <textarea
            id="ask-question"
            className="k-field"
            rows={3}
            required
            minLength={MIN_QUESTION}
            maxLength={MAX_QUESTION}
            value={question}
            onChange={(event) => { setQuestion(event.target.value); setOpen(true); }}
            onFocus={() => setOpen(true)}
            placeholder={t.placeholder}
            style={{ width: '100%', resize: 'vertical', border: '1.5px solid #b9ad98', borderRadius: 12, background: '#fffaf0', padding: 14, font: '500 18px/1.4 var(--serif)', color: '#17120e' }}
          />
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
            {t.examples.map((example) => (
              <button
                key={example}
                type="button"
                className="k-chip"
                onClick={() => { setQuestion(example); setOpen(true); }}
                style={{ border: '1px solid #17120e', background: 'transparent', color: '#17120e', borderRadius: 999, padding: '7px 13px', font: '13px var(--sans)', cursor: 'pointer', minHeight: 34, textAlign: 'left' }}
              >
                {example}
              </button>
            ))}
          </div>
          {open && (
            <div className="k-open" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                <label htmlFor="ask-email" style={label}>{t.labelEmail}</label>
                <input
                  id="ask-email"
                  className="k-field"
                  type="email"
                  required
                  maxLength={320}
                  autoComplete="email"
                  placeholder="name@example.com"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  style={{ width: '100%', border: '1.5px solid #b9ad98', borderRadius: 12, background: '#fffaf0', padding: '12px 14px', font: '16px var(--sans)', color: '#17120e', minHeight: 46 }}
                />
              </div>
              <div role="group" aria-labelledby="ask-language" style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
                <span id="ask-language" style={label}>{t.labelLang}</span>
                <button type="button" onClick={() => setAsked('en')} aria-pressed={asked === 'en'} style={langChoice(asked === 'en')}>English</button>
                <button type="button" onClick={() => setAsked('tr')} aria-pressed={asked === 'tr'} style={langChoice(asked === 'tr')}>Turkish</button>
              </div>
              <label style={check}><input type="checkbox" checked={weekly} onChange={(event) => setWeekly(event.target.checked)} style={checkBox} /><span>{t.weekly}</span></label>
              <label style={check}><input type="checkbox" required checked={consent} onChange={(event) => setConsent(event.target.checked)} style={checkBox} /><span>{t.consent}</span></label>
              <a href="/privacy" style={{ fontSize: 13.5, paddingLeft: 28, marginTop: -6 }}>{t.privacyFormLink}</a>
            </div>
          )}
          {refusal && (
            <p role="alert" style={{ margin: 0, background: '#fbe9dc', border: '1.5px solid #a8441f', borderRadius: 12, padding: '12px 14px', fontSize: 15, lineHeight: 1.5 }}>{refusal}</p>
          )}
          <button
            type="submit"
            disabled={sending}
            className="k-btn"
            style={{ background: '#17120e', color: '#f7f0e2', border: 0, borderRadius: 999, padding: '15px 22px', font: '600 16.5px var(--sans)', minHeight: 52, transition: 'background .2s' }}
          >
            {sending ? t.sending : t.submit}
          </button>
          <div style={{ fontSize: 13.5, color: '#6b5f53', textAlign: 'center', textWrap: 'balance' }}>{t.deskNote}</div>
        </>
      )}
    </form>
  );
}
