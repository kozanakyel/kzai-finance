import type { CSSProperties } from 'react';
import type { Copy } from '../copy';

// Each step's card: the editor in terracotta, the desks and writers on dark, the reader on cream.
const CARDS: { card: CSSProperties; number: string; text: string }[] = [
  { card: { background: '#a8441f' }, number: '#f2e9d8', text: '#f2e9d8' },
  { card: { background: '#2a221a', border: '1px solid #3a3027' }, number: '#8fbdd4', text: '#d8cdb8' },
  { card: { background: '#2a221a', border: '1px solid #3a3027' }, number: '#e58a62', text: '#d8cdb8' },
  { card: { background: '#f2e9d8', color: '#17120e' }, number: '#a8441f', text: '#4a4038' },
];

const mono: CSSProperties = { fontFamily: 'var(--mono)', fontSize: 12, letterSpacing: '0.12em' };

// The band on the home page: the newsroom in four steps, and the way to /how-it-works.
export function HomeBand({ t }: { t: Copy }) {
  return (
    <section aria-labelledby="band-title" style={{ background: '#17120e', color: '#f2e9d8' }}>
      <div className="k-band">
        <div style={{ flex: '1 1 360px', maxWidth: 440, display: 'flex', flexDirection: 'column', gap: 18 }}>
          <div style={{ fontFamily: 'var(--mono)', fontSize: 13, fontWeight: 600, letterSpacing: '0.14em', color: '#e58a62' }}>{t.bandEyebrow}</div>
          <h2 id="band-title" style={{ margin: 0, font: '700 clamp(30px, 3.4vw, 42px)/1.1 var(--serif)', textWrap: 'balance' }}>{t.bandTitle}</h2>
          <p style={{ margin: 0, fontSize: 17, lineHeight: 1.55, color: '#d8cdb8' }}>{t.bandBody}</p>
          <a href="/how-it-works" className="k-band-cta" style={{ alignSelf: 'flex-start', marginTop: 8, background: '#a8441f', color: '#f7f0e2', textDecoration: 'none', fontWeight: 600, borderRadius: 999, padding: '13px 22px' }}>{t.bandButton}</a>
        </div>
        <ol className="k-band-steps">
          {t.bandSteps.map((step, i) => (
            <li key={step.n} className="k-band-step">
              {i > 0 && (
                <svg className="k-band-arrow" aria-hidden="true" width="18" height="18" viewBox="0 0 18 18" style={{ flex: 'none', fill: 'none', stroke: '#8a7a68', strokeWidth: 2, strokeLinecap: 'round', strokeLinejoin: 'round' }}>
                  <path d="M 6 3 L 12 9 L 6 15" />
                </svg>
              )}
              <div className="k-band-card" style={{ ...CARDS[i].card, borderRadius: 14, padding: 18, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 12 }}>
                <span style={{ ...mono, color: CARDS[i].number }}>{step.n}</span>
                <span>
                  <b style={{ display: 'block', font: '700 22px/1.2 var(--serif)' }}>{step.title}</b>
                  <span style={{ fontSize: 14, color: CARDS[i].text }}>{step.text}</span>
                </span>
              </div>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
