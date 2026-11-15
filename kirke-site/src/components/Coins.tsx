import type { Copy } from '../copy';
import { TONES } from '../crowd';

const ORBIT = TONES.map((color, i) => ({
  color: color === '#17120e' ? '#c2552b' : color,
  angle: `${((i * 360) / 38).toFixed(1)}deg`,
  radius: `${i % 3 === 0 ? 118 : i % 3 === 1 ? 104 : 90}px`,
}));

const COMING = [
  { ticker: 'ETH', name: 'Ethereum', speed: '40s' },
  { ticker: 'STRK', name: 'Starknet', speed: '52s' },
  { ticker: 'TIA', name: 'Celestia', speed: '46s' },
  { ticker: 'SOL', name: 'Solana', speed: '58s' },
];

export function Coins({ t }: { t: Copy }) {
  return (
    <section id="coins" style={{ background: '#17120e', color: '#f2e9d8' }}>
      <div style={{ maxWidth: 1200, margin: '0 auto', padding: '84px 28px', display: 'flex', flexWrap: 'wrap', gap: 56, alignItems: 'center' }}>
        <div style={{ flex: '1 1 380px', minWidth: 0 }}>
          <div style={{ fontFamily: 'var(--mono)', fontSize: 13, letterSpacing: '0.14em', color: '#e8a93b' }}>{t.coinsEyebrow}</div>
          <h2 style={{ font: '600 clamp(32px, 4vw, 52px)/1.05 var(--serif)', letterSpacing: '-0.01em', margin: '14px 0 0', textWrap: 'balance' }}>{t.coinsTitle}</h2>
          <p style={{ color: '#d5cbb9', fontSize: 17, maxWidth: '30em', margin: '18px 0 0' }}>{t.coinsBody}</p>
        </div>
        <div style={{ flex: '1 1 520px', minWidth: 0, display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'center', gap: 30 }}>
          <div style={{ position: 'relative', width: 250, height: 250, flex: 'none' }}>
            <div className="k-ring" aria-hidden="true" style={{ position: 'absolute', inset: 0, borderRadius: '50%', border: '1px dashed #6e6457' }} />
            <div className="k-orbit" aria-hidden="true" style={{ position: 'absolute', inset: 0 }}>
              {ORBIT.map((dot, i) => (
                <span key={i} style={{ position: 'absolute', left: '50%', top: '50%', width: 9, height: 9, margin: -4.5, borderRadius: '50%', background: dot.color, transform: `rotate(${dot.angle}) translateX(${dot.radius})` }} />
              ))}
            </div>
            <div style={{ position: 'absolute', inset: 62, borderRadius: '50%', background: '#c2552b', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 2, color: '#17120e' }}>
              <span style={{ font: '600 34px/1 var(--mono)' }}>BTC</span>
              <span style={{ font: '500 11px var(--mono)', letterSpacing: '0.12em' }}>{t.live}</span>
            </div>
          </div>
          <div className="k-coin-grid">
            {COMING.map((coin) => (
              <div key={coin.ticker} style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                <div style={{ position: 'relative', width: 72, height: 72, flex: 'none' }}>
                  <div className="k-soon" aria-hidden="true" style={{ position: 'absolute', inset: 0, borderRadius: '50%', border: '1.5px dashed #6e6457', animationDuration: coin.speed }} />
                  <div style={{ position: 'absolute', inset: 9, borderRadius: '50%', background: '#2a221a', display: 'flex', alignItems: 'center', justifyContent: 'center', font: '600 14px var(--mono)', color: '#d5cbb9' }}>{coin.ticker}</div>
                </div>
                <div style={{ minWidth: 0 }}>
                  <div style={{ font: '600 17px var(--serif)' }}>{coin.name}</div>
                  <div style={{ font: '12px var(--mono)', color: '#a69b8a' }}>{t.soon}</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
