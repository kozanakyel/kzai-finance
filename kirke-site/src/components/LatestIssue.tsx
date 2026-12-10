import { useState, type CSSProperties } from 'react';
import type { Copy } from '../copy';
import { issueHref, LATEST_HREF, pdfHref, useIssues, weekOf } from '../issues';

const sheet: CSSProperties = { width: '36%', maxWidth: 250, height: 'auto', border: '1px solid rgba(242,233,216,.2)', boxShadow: '0 24px 48px rgba(0,0,0,.6)', background: '#F7F5F0' };

// The three pages fanned out, as on the first version of the site.
const SHEETS = [
  { className: 'k-sheet k-s1', transform: 'rotate(-6deg) translate(30px, 12px)', extra: {} },
  { className: 'k-sheet k-s2', transform: 'rotate(0deg) translate(0, -10px)', extra: { position: 'relative', zIndex: 1 } as CSSProperties },
  { className: 'k-sheet k-s3', transform: 'rotate(6deg) translate(-30px, 12px)', extra: {} },
];

// The newest issue of the weekly: its first three pages (weekly/{n}/page-1..3.jpg in the bucket), or
// its title card when the pages are not there, and what an issue holds.
//
// The home page is pre-rendered at build time, before any issue is known, so until the list has come
// the section shows a generic heading and title; the Worker writes the newest issue's over them in
// the HTML (the elements marked data-latest), which is why those three take a different text without
// a hydration warning. Once the list has come React writes the same values itself.
export function LatestIssue({ t }: { t: Copy }) {
  const list = useIssues();
  const [pagesMissing, setPagesMissing] = useState(false);
  if (list.state === 'failed' || (list.state === 'ready' && list.issues.length === 0)) return null;
  const newest = list.state === 'ready' ? list.issues[0] : undefined;
  const href = newest ? issueHref(newest) : LATEST_HREF;
  const heading = newest ? `${t.issueWord} ${newest.number} · ${weekOf(newest)}` : t.latestHeading;
  const title = newest ? newest.title : t.latestTitle;
  // The issue whose pages are shown, or null for the title card.
  const pages = newest && !pagesMissing ? newest.number : null;
  const fan = pages !== null;
  return (
    <section id="weekly" className="k-rule">
      <div style={{ maxWidth: 1280, margin: '0 auto', padding: '96px 28px', display: 'flex', flexWrap: 'wrap', gap: 56, alignItems: 'center' }}>
        <div style={{ flex: fan ? '1 1 520px' : '1 1 440px', minWidth: 0, display: 'flex', justifyContent: 'center', padding: fan ? 0 : '10px 0' }}>
          {pages !== null ? (
            <a href={href} className="k-fan" aria-label={`${t.readIssue}: ${title}`} style={{ flex: '1 1 auto', minWidth: 0, display: 'flex', justifyContent: 'center', padding: '20px 0', textDecoration: 'none' }}>
              {SHEETS.map((s, i) => (
                <img
                  key={i}
                  className={s.className}
                  src={`/weekly/${pages}/page-${i + 1}.jpg`}
                  alt={`${t.issueWord} ${pages}, ${t.pageAlt} ${i + 1}`}
                  width={596}
                  height={842}
                  loading="lazy"
                  onError={() => setPagesMissing(true)}
                  style={{ ...sheet, ...s.extra, transform: s.transform }}
                />
              ))}
            </a>
          ) : (
            <a href={href} className="k-cover" style={{ display: 'block', width: '100%', maxWidth: 460, background: '#F7F5F0', color: '#111111', textDecoration: 'none', border: '1px solid rgba(242,233,216,.2)', boxShadow: '0 24px 48px rgba(0,0,0,.6)', transform: 'rotate(-2deg)' }}>
              <span style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: '8px 16px', background: '#0A0A0A', color: '#F2E9D8', borderBottom: '3px solid #E2623A', padding: '14px 22px' }}>
                <span style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  <img src="/brand/kirke-medallion.svg" alt="" width={40} height={40} style={{ width: 40, height: 40 }} />
                  <span>
                    <b style={{ display: 'block', font: '300 20px/1.1 var(--display)', letterSpacing: '0.22em' }}>KIRKE</b>
                    <span style={{ display: 'block', fontSize: 11, letterSpacing: '0.14em', textTransform: 'uppercase', color: '#E2623A' }}>weekly</span>
                  </span>
                </span>
                <span data-latest="heading" suppressHydrationWarning style={{ font: '12.5px/1.5 var(--mono)' }}>{heading}</span>
              </span>
              <span style={{ display: 'block', padding: '30px 22px 40px' }}>
                <span style={{ display: 'block', font: '500 12.5px var(--mono)', letterSpacing: '0.1em', color: '#B8471F' }}>BITCOIN · THIS WEEK</span>
                <span data-latest="title" suppressHydrationWarning style={{ display: 'block', font: '300 clamp(28px, 3.6vw, 40px)/1.08 var(--display)', letterSpacing: '-0.01em', marginTop: 14, textWrap: 'balance' }}>{title}</span>
              </span>
            </a>
          )}
        </div>
        <div style={{ flex: '1 1 380px', minWidth: 0 }}>
          <div className="k-eyebrow-v2">{t.weeklyName} · {t.latest}</div>
          <h2 data-latest="heading" suppressHydrationWarning className="k-h2" style={{ marginTop: 14 }}>{heading}</h2>
          <p style={{ margin: '18px 0 0', color: 'var(--bone-dim)', fontSize: 17, maxWidth: '32em' }}>{t.weeklyBody}</p>
          <div className="k-parts" style={{ marginTop: 28 }}>
            <div><i>I</i><span><b className="k-label">{t.partA}</b><br /><span style={{ color: 'var(--bone-dim)' }}>{t.partAText}</span></span></div>
            <div><i>II</i><span><b className="k-label">{t.partB}</b><br /><span style={{ color: 'var(--bone-dim)' }}>{t.partBText}</span></span></div>
            <div><i>III</i><span><b className="k-label">{t.partC}</b><br /><span style={{ color: 'var(--bone-dim)' }}>{t.partCText}</span></span></div>
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '12px 22px', marginTop: 28 }}>
            <a href={href} className="k-btn-bone k-label" style={{ minHeight: 44 }}>{t.readIssue}</a>
            {newest && pdfHref(newest) && <a href={pdfHref(newest) as string} className="k-btn-line k-label">{t.downloadPdf}</a>}
            <a href="/weekly" className="k-btn-line k-label">{t.allIssues}</a>
          </div>
        </div>
      </div>
    </section>
  );
}
