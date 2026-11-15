import type { CSSProperties } from 'react';
import type { Copy, Lang } from '../copy';
import { AskForm } from './AskForm';
import { PriceLine } from './PriceLine';

const statNumber: CSSProperties = { display: 'block', fontSize: 30, fontWeight: 600, color: '#f2e9d8', lineHeight: 1.1 };

export function Hero({ t, lang }: { t: Copy; lang: Lang }) {
  return (
    <section id="top" style={{ background: '#a8441f', color: '#f2e9d8', position: 'relative', overflow: 'hidden' }}>
      <div style={{ maxWidth: 1200, margin: '0 auto', padding: '44px 28px 0', display: 'flex', flexWrap: 'wrap', gap: 48, alignItems: 'flex-start' }}>
        <div className="k-rise" style={{ flex: '1 1 440px', minWidth: 0, paddingTop: 14 }}>
          <div style={{ fontFamily: 'var(--mono)', fontSize: 13, letterSpacing: '0.14em', color: '#f6d9a4' }}>{t.eyebrow}</div>
          <h1 style={{ fontFamily: 'var(--serif)', fontWeight: 600, fontSize: 'clamp(44px, 6.4vw, 88px)', lineHeight: 0.98, letterSpacing: '-0.02em', margin: '18px 0 0', textWrap: 'balance' }}>{t.h1}</h1>
          <p style={{ fontSize: 19, lineHeight: 1.5, color: '#fbe9dc', maxWidth: '30em', margin: '24px 0 0' }}>{t.lede}</p>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 26, marginTop: 30, fontFamily: 'var(--mono)', fontSize: 13, color: '#fbe9dc' }}>
            <span><b style={statNumber}>38</b>{t.statPeople}</span>
            <span><b style={statNumber}>3</b>{t.statPages}</span>
            <span><b style={statNumber}>5</b>{t.statDay}</span>
          </div>
        </div>
        <AskForm t={t} lang={lang} />
      </div>
      <PriceLine t={t} />
    </section>
  );
}
