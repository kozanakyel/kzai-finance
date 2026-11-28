import type { CSSProperties } from 'react';
import type { Copy } from '../copy';

const eyebrow: CSSProperties = { fontFamily: 'var(--mono)', fontSize: 13, letterSpacing: '0.14em', color: '#e8a93b' };
const title: CSSProperties = { font: '600 28px/1.15 var(--serif)', margin: '12px 0 18px' };

export function DoesAndNot({ t }: { t: Copy }) {
  return (
    <section style={{ background: '#f2e9d8' }}>
      <div style={{ maxWidth: 1200, margin: '0 auto', padding: '84px 28px', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(300px, 100%), 1fr))', gap: 28 }}>
        <div style={{ background: '#23465a', color: '#f2e9d8', borderRadius: 22, padding: 34 }}>
          <div style={eyebrow}>{t.isEyebrow}</div>
          <h3 style={title}>{t.isTitle}</h3>
          {t.does.map((line) => (
            <p key={line} style={{ margin: 0, padding: '12px 0', borderTop: '1px solid #3f6276', color: '#e7dfd0' }}>{line}</p>
          ))}
        </div>
        <div style={{ background: '#17120e', color: '#f2e9d8', borderRadius: 22, padding: 34 }}>
          <div style={eyebrow}>{t.notEyebrow}</div>
          <h3 style={title}>{t.notTitle}</h3>
          {t.doesNot.map((line) => (
            <p key={line} style={{ margin: 0, padding: '12px 0', borderTop: '1px solid #3a3027', color: '#d5cbb9' }}>{line}</p>
          ))}
        </div>
      </div>
    </section>
  );
}
