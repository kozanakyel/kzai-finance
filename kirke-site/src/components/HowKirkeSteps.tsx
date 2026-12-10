import type { CSSProperties } from 'react';
import type { Copy } from '../copy';

// Three steps, as drawn on the design canvas (direction A): one terracotta scan of Circe, cropped
// three ways, under each step. The full diagram lives on /how-it-works.
const CROPS: CSSProperties[] = [
  { left: '4%', top: '4%', width: '92%', height: '92%', objectFit: 'contain' },
  { left: '-197%', top: '-103%', width: '300%', height: '300%', maxWidth: 'none' },
  { left: '-67%', top: '-5%', width: '220%', height: '220%', maxWidth: 'none' },
];

export function HowKirkeSteps({ t }: { t: Copy }) {
  return (
    <section className="k-rule" aria-labelledby="how-h" style={{ borderBottom: '1px solid var(--hair)' }}>
      <div style={{ maxWidth: 1280, margin: '0 auto', padding: '96px 28px', display: 'flex', flexDirection: 'column', gap: 56 }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'end', gap: 24 }}>
          <h2 id="how-h" className="k-h2" style={{ margin: 0 }}>{t.howTitle}</h2>
          <a href="/how-it-works" className="k-label" style={{ color: 'var(--bone)' }}>{t.howAll} →</a>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: 40 }}>
          {t.howSteps.map(([when, title, body], i) => (
            <div key={title} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
              <div className="k-label" style={{ color: 'var(--bone-dim)' }}>{when}</div>
              <h3 style={{ margin: 0, font: '200 48px/52px var(--display)', letterSpacing: '-1.5px' }}>{title}</h3>
              <p style={{ margin: 0, fontSize: 16, lineHeight: '24px', color: 'var(--bone-dim)' }}>{body}</p>
              <div style={{ position: 'relative', aspectRatio: '1 / 1', border: '1px solid var(--hair)', overflow: 'hidden', background: 'var(--ground)' }}>
                <img src="/brand/kirke-scan.png" alt="" loading="lazy" style={{ position: 'absolute', ...CROPS[i] }} />
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
