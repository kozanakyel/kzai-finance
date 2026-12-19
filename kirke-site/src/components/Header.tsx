import type { Copy } from '../copy';
import { LATEST_HREF } from '../issues';

// Black header, a hairline under it: links split around Circe's mark, the newest issue on the right.
export function Header({ t, home }: { t: Copy; home: boolean }) {
  // On the home page the links scroll; from any other page they go to the home page first.
  const at = (id: string) => (home ? `#${id}` : `/#${id}`);
  return (
    <header style={{ background: 'var(--ground)', color: 'var(--bone)', borderBottom: '1px solid var(--hair)' }}>
      <div className="k-head">
        <nav className="k-nav k-nav-l" aria-label="Kirke">
          <a href="/weekly">{t.navWeekly}</a>
          <a href={at('ask')}>{t.navAsk}</a>
          <a href="/how-it-works">{t.navHow}</a>
          <a href="/studio">{t.navStudio}</a>
        </nav>
        <a href={home ? '#top' : '/'} className="k-brand" aria-label="Kirke, home">
          <img src="/brand/kirke-medallion.svg" alt="" width={44} height={44} style={{ width: 44, height: 44 }} />
          <b>KIRKE</b>
        </a>
        <nav className="k-nav k-nav-r" aria-label="Latest">
          <a className="k-hide-sm" href={at('coins')}>{t.navCoins}</a>
          <a className="k-btn-bone" href={LATEST_HREF}>{t.readLatestShort}</a>
        </nav>
      </div>
    </header>
  );
}
