import type { Copy } from '../copy';
import { AskForm } from './AskForm';

// The question form, under the newest issue: the report comes first on the page.
export function AskSection({ t }: { t: Copy }) {
  return (
    <section className="k-rule" aria-labelledby="ask-h">
      <div style={{ maxWidth: 1280, margin: '0 auto', padding: '96px 28px', display: 'flex', flexWrap: 'wrap', gap: 56, alignItems: 'flex-start' }}>
        <div style={{ flex: '1 1 380px', minWidth: 0 }}>
          <div className="k-eyebrow-v2">{t.askEyebrow}</div>
          <h2 id="ask-h" className="k-h2" style={{ marginTop: 14 }}>{t.askTitle}</h2>
          <p style={{ margin: '18px 0 0', color: 'var(--bone-dim)', fontSize: 17, maxWidth: '30em' }}>{t.askBody}</p>
        </div>
        <div style={{ flex: '1 1 480px', minWidth: 0, display: 'flex' }}>
          <AskForm t={t} />
        </div>
      </div>
    </section>
  );
}
