import { useEffect, useState, type CSSProperties } from 'react';
import type { Copy, Lang } from '../copy';

const label: CSSProperties = { fontFamily: 'var(--mono)', fontSize: 12, letterSpacing: '0.1em', color: '#6b5f53' };

const check: CSSProperties = { display: 'flex', gap: 10, alignItems: 'flex-start', fontSize: 14, color: '#4a4038' };
const checkBox: CSSProperties = { width: 18, height: 18, marginTop: 2, accentColor: '#17120e', flex: 'none' };

const reportChoice = (active: boolean): CSSProperties => ({
  border: '1px solid #17120e',
  borderRadius: 999,
  padding: '8px 16px',
  cursor: 'pointer',
  minHeight: 40,
  font: '14px var(--sans)',
  background: active ? '#17120e' : 'transparent',
  color: active ? '#f2e9d8' : '#17120e',
});

// Report requests are not open yet: the card shows the form as it will be,
// the button is disabled and nothing is sent anywhere.
export function AskForm({ t, lang }: { t: Copy; lang: Lang }) {
  const [question, setQuestion] = useState('');
  const [open, setOpen] = useState(false);
  const [report, setReport] = useState<Lang>(lang);

  // The report language follows the site language until it is picked by hand.
  useEffect(() => setReport(lang), [lang]);

  return (
    <form
      onSubmit={(event) => event.preventDefault()}
      className="k-rise"
      style={{ flex: '1 1 420px', minWidth: 0, maxWidth: 520, background: '#f7f0e2', color: '#17120e', border: '2px solid #17120e', borderRadius: 18, boxShadow: '8px 8px 0 #17120e', padding: 24, display: 'flex', flexDirection: 'column', gap: 14, position: 'relative', zIndex: 2, animationDelay: '.12s' }}
    >
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: '6px 12px' }}>
        <label htmlFor="ask-question" style={label}>{t.labelQuestion}</label>
        <span style={{ background: '#e8a93b', color: '#17120e', borderRadius: 999, padding: '4px 10px', font: '600 11px/1.3 var(--mono)', letterSpacing: '0.1em', whiteSpace: 'nowrap' }}>{t.soonTag}</span>
      </div>
      <textarea
        id="ask-question"
        className="k-field"
        rows={3}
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
              autoComplete="email"
              placeholder="name@example.com"
              style={{ width: '100%', border: '1.5px solid #b9ad98', borderRadius: 12, background: '#fffaf0', padding: '12px 14px', font: '16px var(--sans)', color: '#17120e', minHeight: 46 }}
            />
          </div>
          <div role="group" aria-labelledby="ask-report-language" style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
            <span id="ask-report-language" style={label}>{t.labelLang}</span>
            <button type="button" onClick={() => setReport('en')} aria-pressed={report === 'en'} style={reportChoice(report === 'en')}>English</button>
            <button type="button" onClick={() => setReport('tr')} aria-pressed={report === 'tr'} style={reportChoice(report === 'tr')}>Türkçe</button>
          </div>
          <label style={check}><input type="checkbox" style={checkBox} /><span>{t.weekly}</span></label>
          <label style={check}><input type="checkbox" style={checkBox} /><span>{t.consent}</span></label>
        </div>
      )}
      <button
        type="submit"
        disabled
        className="k-btn"
        style={{ background: '#6b5f53', color: '#f7f0e2', border: 0, borderRadius: 999, padding: '15px 22px', font: '600 16.5px var(--sans)', minHeight: 52, transition: 'background .2s' }}
      >
        {t.submit}
      </button>
      <div style={{ fontFamily: 'var(--mono)', fontSize: 12.5, color: '#a8441f', textAlign: 'center', textWrap: 'balance' }}>
        <span className="k-live" aria-hidden="true" style={{ display: 'inline-block', width: 9, height: 9, borderRadius: '50%', background: '#e8a93b', marginRight: 9 }} />
        {t.queue}
      </div>
    </form>
  );
}
