import type { CSSProperties } from 'react';
import type { Copy } from '../copy';

const mark: CSSProperties = { display: 'flex', alignItems: 'center', gap: 9 };
const seal: CSSProperties = { width: 32, height: 32, borderRadius: '50%' };

export function Footer({ t }: { t: Copy }) {
  return (
    <footer style={{ background: '#f7f0e2', borderTop: '1px solid #d8cdb8' }}>
      <div style={{ maxWidth: 1200, margin: '0 auto', padding: '34px 28px 44px', display: 'flex', flexWrap: 'wrap', gap: '20px 40px', alignItems: 'center', justifyContent: 'space-between', fontSize: 14, color: '#4a4038' }}>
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
          <a href="/privacy">{t.privacyLink}</a>
        </div>
        <div style={{ maxWidth: '36em' }}>{t.disclaimer}</div>
      </div>
    </footer>
  );
}
