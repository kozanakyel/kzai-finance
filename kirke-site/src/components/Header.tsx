import type { CSSProperties } from 'react';
import type { Copy, Lang } from '../copy';

const navLink: CSSProperties = { textDecoration: 'none', color: '#f2e9d8' };

const toggle = (active: boolean): CSSProperties => ({
  border: 0,
  padding: '7px 13px',
  cursor: 'pointer',
  minHeight: 34,
  font: 'inherit',
  background: active ? '#f2e9d8' : 'transparent',
  color: active ? '#a8441f' : '#f2e9d8',
});

interface Props {
  t: Copy;
  lang: Lang;
  onLang: (lang: Lang) => void;
  home: boolean;
}

export function Header({ t, lang, onLang, home }: Props) {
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
          <a href="/haftalik" style={navLink}>{t.navWeekly}</a>
          <a href={at('ask')} style={navLink}>{t.navAsk}</a>
          <a href={at('how')} style={navLink}>{t.navHow}</a>
          <a href={at('coins')} style={navLink}>{t.navCoins}</a>
        </nav>
        <div role="group" aria-label={t.langLabel} style={{ display: 'flex', border: '1px solid #f2e9d8', borderRadius: 999, overflow: 'hidden', fontFamily: 'var(--mono)', fontSize: 12.5 }}>
          <button type="button" onClick={() => onLang('en')} aria-pressed={lang === 'en'} style={toggle(lang === 'en')}>EN</button>
          <button type="button" onClick={() => onLang('tr')} aria-pressed={lang === 'tr'} style={toggle(lang === 'tr')}>TR</button>
        </div>
      </div>
    </header>
  );
}
