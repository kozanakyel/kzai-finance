import type { Copy } from '../copy';

function Column({ eyebrow, title, lines, colour }: { eyebrow: string; title: string; lines: readonly string[]; colour: string }) {
  return (
    <div>
      <div className="k-eyebrow-v2" style={{ color: colour }}>{eyebrow}</div>
      <h3 style={{ font: '300 32px/1.1 var(--display)', margin: '12px 0 18px' }}>{title}</h3>
      {lines.map((line) => (
        <p key={line} style={{ margin: 0, padding: '12px 0', borderTop: '1px solid var(--hair)', color: 'var(--bone-dim)' }}>{line}</p>
      ))}
    </div>
  );
}

export function DoesAndNot({ t }: { t: Copy }) {
  return (
    <section className="k-rule">
      <div style={{ maxWidth: 1280, margin: '0 auto', padding: '96px 28px', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(300px, 100%), 1fr))', gap: 56 }}>
        <Column eyebrow={t.isEyebrow} title={t.isTitle} lines={t.does} colour="#7FB2CC" />
        <Column eyebrow={t.notEyebrow} title={t.notTitle} lines={t.doesNot} colour="var(--kirke)" />
      </div>
    </section>
  );
}
