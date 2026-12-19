import type { CSSProperties } from 'react';
import type { Copy } from '../copy';

const mark: CSSProperties = { display: 'flex', alignItems: 'center', gap: 10 };
const seal: CSSProperties = { width: 32, height: 32 };

export function Footer({ t }: { t: Copy }) {
  return (
    <footer style={{ background: 'var(--ground)', borderTop: '1px solid var(--hair)' }}>
      <div style={{ maxWidth: 1280, margin: '0 auto', padding: '34px 28px 44px', display: 'flex', flexWrap: 'wrap', gap: '20px 40px', alignItems: 'center', justifyContent: 'space-between', fontSize: 14, color: 'var(--bone-dim)' }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 24, alignItems: 'center' }}>
          <span style={mark}>
            <img src="/brand/kzai.svg" alt="" width={32} height={32} style={seal} />
            <a href="https://kzai.org">{t.footKzai}</a>
          </span>
          <span style={mark}>
            <img src="/brand/kirke.svg" alt="" width={32} height={32} style={seal} />
            {t.footKirke}
          </span>
          <a href="/weekly">{t.allIssues}</a>
          <a href="/how-it-works">{t.navHowPage}</a>
          <a href="/studio">{t.studioTitle}</a>
          <a href="/privacy">{t.privacyLink}</a>
        </div>
        <div style={{ maxWidth: '36em' }}>{t.disclaimer}</div>
      </div>
    </footer>
  );
}
