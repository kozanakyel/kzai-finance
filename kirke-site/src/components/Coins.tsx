import type { Copy } from '../copy';

const COINS = [
  { ticker: 'BTC', live: true },
  { ticker: 'ETH', live: true },
  { ticker: 'STRK', live: true },
  { ticker: 'SOL', live: false }, // pragma: allowlist secret
];

export function Coins({ t }: { t: Copy }) {
  return (
    <section id="coins" className="k-rule">
      <div style={{ maxWidth: 1280, margin: '0 auto', padding: '96px 28px' }}>
        <div className="k-eyebrow-v2">{t.coinsEyebrow}</div>
        <h2 className="k-h2" style={{ marginTop: 16 }}>{t.coinsTitle}</h2>
        <p style={{ color: 'var(--bone-dim)', fontSize: 17, maxWidth: '36em', margin: '18px 0 12px' }}>{t.coinsBody}</p>
        <p style={{ color: 'var(--bone-dim)', fontSize: 15, maxWidth: '40em', margin: '0 0 32px', lineHeight: 1.55 }}>{t.coinsSeal}</p>
        <div className="k-coins-v2">
          {COINS.map((coin) => (
            <div key={coin.ticker}>
              <div style={{ font: '200 44px/1 var(--display)' }}>{coin.ticker}</div>
              <div className="k-label" style={{ marginTop: 10, fontSize: 11, color: coin.live ? 'var(--kirke)' : 'var(--bone-dim)' }}>{coin.live ? t.live : t.soon}</div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
