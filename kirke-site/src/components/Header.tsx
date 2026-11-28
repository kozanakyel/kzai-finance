import type { CSSProperties } from 'react';
import type { Copy } from '../copy';

const navLink: CSSProperties = { textDecoration: 'none', color: '#f2e9d8' };

export function Header({ t, home }: { t: Copy; home: boolean }) {
  // On the home page the links scroll; from any other page they go to the home page first.
  const at = (id: string) => (home ? `#${id}` : `/#${id}`);
  return (
    <header style={{ background: '#a8441f', color: '#f2e9d8' }}>
      <div className="k-head">
        <a href={home ? '#top' : '/'} className="k-brand" style={{ display: 'flex', alignItems: 'center', gap: 10, textDecoration: 'none', color: '#f2e9d8' }}>
          <img src="/brand/kirke.svg" alt="" width={40} height={40} style={{ width: 40, height: 40, borderRadius: '50%' }} />
          <span style={{ fontFamily: 'var(--serif)', fontWeight: 600, fontSize: 22, letterSpacing: '0.16em' }}>KIRKE</span>
        </a>
        <nav className="k-nav">
          <a href="/weekly" style={navLink}>{t.navWeekly}</a>
          <a href={at('ask')} style={navLink}>{t.navAsk}</a>
          <a href="/how-it-works" style={navLink}>{t.navHow}</a>
          <a href={at('coins')} style={navLink}>{t.navCoins}</a>
        </nav>
      </div>
    </header>
  );
}
