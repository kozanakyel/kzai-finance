import type { Copy } from '../copy';

export function HowItWorks({ t }: { t: Copy }) {
  return (
    <section id="how" style={{ background: '#f7f0e2', borderTop: '1px solid #d8cdb8', borderBottom: '1px solid #d8cdb8' }}>
      <div style={{ maxWidth: 1200, margin: '0 auto', padding: '84px 28px' }}>
        <div style={{ fontFamily: 'var(--mono)', fontSize: 13, letterSpacing: '0.14em', color: '#a8441f' }}>{t.howEyebrow}</div>
        <h2 style={{ font: '600 clamp(30px, 3.6vw, 46px)/1.08 var(--serif)', letterSpacing: '-0.01em', margin: '14px 0 36px', maxWidth: '16em', textWrap: 'balance' }}>{t.howTitle}</h2>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(240px, 100%), 1fr))', gap: '20px 0' }}>
          {t.steps.map((step) => (
            <div key={step.n} style={{ borderTop: '2px solid #17120e', padding: '20px 28px 8px 0' }}>
              <div style={{ font: '600 44px/1 var(--mono)', color: '#c2552b' }}>{step.n}</div>
              <div style={{ font: '600 21px/1.2 var(--serif)', marginTop: 14 }}>{step.title}</div>
              <p style={{ margin: '8px 0 0', color: '#4a4038', fontSize: 15.5 }}>{step.text}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
