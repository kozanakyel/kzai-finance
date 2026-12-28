import type { CSSProperties, ReactNode } from 'react';
import type { Copy } from '../copy';

const h2: CSSProperties = { font: '300 clamp(22px, 2.6vw, 26px)/1.2 var(--display)', margin: 0 };
const body: CSSProperties = { fontSize: 17, lineHeight: 1.6, color: 'rgba(242,233,216,.62)', margin: '8px 0 0', maxWidth: '38em' };

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section style={{ borderTop: '1px solid rgba(242,233,216,.16)', padding: '22px 0 24px' }}>
      <h2 style={h2}>{title}</h2>
      <p style={body}>{children}</p>
    </section>
  );
}

// /privacy: what we keep from the question form and from the Studio waitlist, and why. The sentences are in copy.ts.
export function Privacy({ t }: { t: Copy }) {
  const mail = <a href={`mailto:${t.privacyContact}`} style={{ fontWeight: 600 }}>{t.privacyContact}</a>;
  return (
    <main style={{ background: 'var(--ground)' }}>
      <div style={{ maxWidth: 760, margin: '0 auto', padding: '72px 28px 96px' }}>
        <div style={{ fontFamily: 'var(--sans)', fontStretch: '75%', fontWeight: 500, textTransform: 'uppercase', fontSize: 13, letterSpacing: '0.14em', color: '#E2623A' }}>{t.privacyEyebrow}</div>
        <h1 style={{ font: '300 clamp(36px, 5vw, 56px)/1.05 var(--display)', letterSpacing: '-0.015em', margin: '16px 0 0', textWrap: 'balance' }}>{t.privacyTitle}</h1>
        <p style={{ fontSize: 19, lineHeight: 1.5, color: 'rgba(242,233,216,.62)', maxWidth: '32em', margin: '20px 0 0' }}>{t.privacyLede}</p>
        <p style={{ fontFamily: 'var(--mono)', fontSize: 12, letterSpacing: '0.08em', color: 'rgba(242,233,216,.62)', margin: '16px 0 36px' }}>{t.privacyUpdated}</p>
        <Part title={t.privacyKeepTitle}>{t.privacyKeep}</Part>
        <Part title={t.privacyWhyTitle}>{t.privacyWhy}</Part>
        <Part title={t.privacyStudioTitle}>
          {t.privacyStudio.map((text, i) => <span key={text} style={{ display: 'block', marginTop: i ? 12 : 0 }}>{text}</span>)}
        </Part>
        <Part title={t.privacyCookiesTitle}>{t.privacyCookies}</Part>
        <Part title={t.privacyDeleteTitle}>{t.privacyDelete}{mail}{t.privacyDeleteAfter}</Part>
        <Part title={t.privacyWhoTitle}>{t.privacyWho}{mail}.</Part>
        <p style={{ margin: '18px 0 0' }}><a href="/#ask" style={{ fontWeight: 600 }}>{t.navAsk}</a></p>
      </div>
    </main>
  );
}
