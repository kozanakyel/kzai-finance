import { Fragment } from 'react';
import type { Copy } from '../copy';
import { LATEST_HREF, issueHref, pdfHref, useIssues, weekOf } from '../issues';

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
        {/* Each sentence of the line stays whole where the screen has room for it. */}
        <h1 className="k-h1 k-rise" style={{ marginTop: 22 }}>
          {t.h1.split('. ').map((part, i, all) => (i < all.length - 1 ? `${part}.` : part)).map((part, i) => <Fragment key={part}>{i > 0 && ' '}<span style={{ display: 'inline-block' }}>{part}</span></Fragment>)}
        </h1>
        <p style={{ fontSize: 18, lineHeight: 1.55, color: 'var(--bone-dim)', maxWidth: '36em', margin: '26px auto 0' }}>{t.lede}</p>
        {/* The newest issue comes first: read it, or take the PDF. The question form is further down. */}
        <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'center', gap: 12, margin: '36px auto 0' }}>
          <a href={newest ? issueHref(newest) : LATEST_HREF} className="k-btn-bone k-label" style={{ minHeight: 48, padding: '0 22px' }}>
            {newest ? `${t.readIssue} · ${t.issueWord} ${newest.number}` : t.readLatest}
          </a>
          {newest && pdfHref(newest) && (
            <a href={pdfHref(newest) as string} className="k-btn-line k-label" style={{ minHeight: 48, padding: '0 22px' }}>
              {t.downloadPdf}
            </a>
          )}
        </div>
        <div style={{ marginTop: 18, fontFamily: 'var(--mono)', fontSize: 13, color: 'var(--bone-dim)' }}>
          {newest && <>{weekOf(newest)} · </>}
          <a href="/weekly">{t.allIssues}</a> · <a href="#ask">{t.navAsk}</a>
        </div>
      </div>
      <img
        src="/brand/kirke-halftone.svg"
        alt=""
        width={720}
        height={720}
        style={{ position: 'relative', display: 'block', width: 'min(820px, 100vw)', height: 'auto', margin: '24px auto -8px', opacity: 0.5 }}
      />
      <div className="k-stats-v2" style={{ position: 'relative', background: 'var(--ground)', textAlign: 'left' }}>
        <div><b>38</b><span className="k-label" style={{ color: 'var(--bone-dim)' }}>{t.statPeople}</span></div>
        <div><b>1</b><span className="k-label" style={{ color: 'var(--bone-dim)' }}>{t.statWeek}</span></div>
        <div><b>5</b><span className="k-label" style={{ color: 'var(--bone-dim)' }}>{t.statDay}</span></div>
      </div>
    </section>
  );
}
