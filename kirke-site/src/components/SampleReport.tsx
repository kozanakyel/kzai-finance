import type { CSSProperties } from 'react';
import type { Copy } from '../copy';

// The real sample report: public/sample/index.html.
const SAMPLE_URL = '/sample/';

const sheet: CSSProperties = { width: '36%', maxWidth: 250, height: 'auto', border: '1px solid #d8cdb8', boxShadow: '0 14px 34px rgba(23,18,14,.22)' };

const row: CSSProperties = { display: 'flex', gap: 14, alignItems: 'baseline' };
const number = (color: string): CSSProperties => ({ font: '600 13px var(--mono)', color, flex: 'none' });

export function SampleReport({ t }: { t: Copy }) {
  return (
    <section id="sample" style={{ background: '#f2e9d8' }}>
      <div style={{ maxWidth: 1200, margin: '0 auto', padding: '90px 28px', display: 'flex', flexWrap: 'wrap', gap: 56, alignItems: 'center' }}>
        <a href={SAMPLE_URL} target="_blank" rel="noopener" className="k-fan" aria-label={t.sampleOpen} style={{ flex: '1 1 520px', minWidth: 0, display: 'flex', justifyContent: 'center', padding: '20px 0', textDecoration: 'none' }}>
          <img className="k-sheet k-s1" src="/sample/page-1.jpg" alt={t.p1} width={596} height={842} loading="lazy" style={{ ...sheet, transform: 'rotate(-6deg) translate(30px, 12px)' }} />
          <img className="k-sheet k-s2" src="/sample/page-2.jpg" alt={t.p2} width={596} height={842} loading="lazy" style={{ ...sheet, transform: 'rotate(0deg) translate(0, -10px)', position: 'relative', zIndex: 1 }} />
          <img className="k-sheet k-s3" src="/sample/page-3.jpg" alt={t.p3} width={596} height={842} loading="lazy" style={{ ...sheet, transform: 'rotate(6deg) translate(-30px, 12px)' }} />
        </a>
        <div style={{ flex: '1 1 380px', minWidth: 0 }}>
          <div style={{ fontFamily: 'var(--mono)', fontSize: 13, letterSpacing: '0.14em', color: '#a8441f' }}>{t.sampleEyebrow}</div>
          <h2 style={{ font: '600 clamp(30px, 3.6vw, 46px)/1.08 var(--serif)', letterSpacing: '-0.01em', margin: '14px 0 0', textWrap: 'balance' }}>{t.sampleTitle}</h2>
          <p style={{ font: 'italic 500 19px/1.4 var(--serif)', color: '#4a4038', margin: '18px 0 0' }}>{t.sampleQuestion}</p>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12, marginTop: 24 }}>
            <div style={row}><span style={number('#a8441f')}>01</span><span><b>{t.pageA}</b> {t.pageAText}</span></div>
            <div style={row}><span style={number('#23465a')}>02</span><span><b>{t.pageB}</b> {t.pageBText}</span></div>
            <div style={row}><span style={number('#a8441f')}>03</span><span><b>{t.pageC}</b> {t.pageCText}</span></div>
          </div>
          <a href={SAMPLE_URL} target="_blank" rel="noopener" style={{ display: 'inline-block', marginTop: 28, background: '#a8441f', color: '#f2e9d8', textDecoration: 'none', fontWeight: 600, borderRadius: 999, padding: '13px 22px' }}>{t.sampleOpen}</a>
        </div>
      </div>
    </section>
  );
}
