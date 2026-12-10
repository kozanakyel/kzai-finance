import type { Copy } from '../copy';
import { LATEST_HREF, useIssues, weekOf } from '../issues';
import { AskForm } from './AskForm';

// Rays drawn once, from the point of Circe's cup, under the halftone.
const RAYS = Array.from({ length: 36 }, (_, i) => {
  const a = (i / 36) * Math.PI * 2;
  return `M720 470 L${(720 + Math.cos(a) * 1400).toFixed(0)} ${(470 + Math.sin(a) * 1400).toFixed(0)}`;
}).join(' ');

export function Hero({ t }: { t: Copy }) {
  const list = useIssues();
  const newest = list.state === 'ready' ? list.issues[0] : undefined;
  return (
    <section id="top" style={{ position: 'relative', overflow: 'hidden', textAlign: 'center' }}>
      <svg aria-hidden="true" viewBox="0 0 1440 1300" preserveAspectRatio="xMidYMin slice" style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', pointerEvents: 'none' }}>
        <path d={RAYS} stroke="rgba(242,233,216,.07)" strokeWidth="1" fill="none" />
      </svg>
      <div style={{ position: 'relative', maxWidth: 1100, margin: '0 auto', padding: '72px 24px 0' }}>
        <div className="k-eyebrow-v2 k-rise">
          {t.eyebrow}
          {newest && <> · {t.issueWord} {newest.number} {t.outNow}</>}
        </div>
        <h1 className="k-h1 k-rise" style={{ marginTop: 22 }}>{t.h1}</h1>
        <p style={{ fontSize: 18, lineHeight: 1.55, color: 'var(--bone-dim)', maxWidth: '36em', margin: '26px auto 0' }}>{t.lede}</p>
        <div style={{ display: 'flex', justifyContent: 'center', margin: '36px auto 0' }}>
          <AskForm t={t} />
        </div>
        <div style={{ marginTop: 18, fontFamily: 'var(--mono)', fontSize: 13, color: 'var(--bone-dim)' }}>
          {newest && <>{t.issueWord} {newest.number} · {weekOf(newest)} · </>}
          <a href={LATEST_HREF}>{t.readLatest}</a> · <a href="/weekly">{t.allIssues}</a>
        </div>
      </div>
      <img
        src="/brand/kirke-halftone.svg"
        alt=""
        width={720}
        height={720}
        style={{ position: 'relative', display: 'block', width: 'min(720px, 92vw)', height: 'auto', margin: '24px auto -8px' }}
      />
      <div className="k-stats-v2" style={{ position: 'relative', background: 'var(--ground)', textAlign: 'left' }}>
        <div><b>38</b><span className="k-label" style={{ color: 'var(--bone-dim)' }}>{t.statPeople}</span></div>
        <div><b>1</b><span className="k-label" style={{ color: 'var(--bone-dim)' }}>{t.statWeek}</span></div>
        <div><b>5</b><span className="k-label" style={{ color: 'var(--bone-dim)' }}>{t.statDay}</span></div>
      </div>
    </section>
  );
}
