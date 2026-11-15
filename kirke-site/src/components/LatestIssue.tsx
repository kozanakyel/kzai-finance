import { useState, type CSSProperties } from 'react';
import type { Copy } from '../copy';
import { issueHref, LATEST_HREF, useIssues, weekOf } from '../issues';

const row: CSSProperties = { display: 'flex', gap: 14, alignItems: 'baseline' };
const number = (color: string): CSSProperties => ({ font: '600 13px var(--mono)', color, flex: 'none' });
const sheet: CSSProperties = { width: '36%', maxWidth: 250, height: 'auto', border: '1px solid #d8cdb8', boxShadow: '0 14px 34px rgba(23,18,14,.22)', background: '#f7f0e2' };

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
    <section id="weekly" style={{ background: '#f2e9d8' }}>
      <div style={{ maxWidth: 1200, margin: '0 auto', padding: '90px 28px', display: 'flex', flexWrap: 'wrap', gap: 56, alignItems: 'center' }}>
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
            <a href={href} className="k-cover" style={{ display: 'block', width: '100%', maxWidth: 460, background: '#f7f0e2', color: '#17120e', textDecoration: 'none', border: '1px solid #d8cdb8', boxShadow: '0 14px 34px rgba(23,18,14,.22)', transform: 'rotate(-2deg)' }}>
              <span style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: '8px 16px', background: '#a8441f', color: '#f2e9d8', padding: '14px 22px' }}>
                <span style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  <img src="/brand/kirke.svg" alt="" width={40} height={40} style={{ width: 40, height: 40, borderRadius: '50%' }} />
                  <span>
                    <b style={{ display: 'block', font: '600 19px/1.1 var(--serif)', letterSpacing: '0.18em' }}>KIRKE</b>
                    <span style={{ display: 'block', fontSize: 13 }}>weekly</span>
                  </span>
                </span>
                <span data-latest="heading" suppressHydrationWarning style={{ font: '12.5px/1.5 var(--mono)' }}>{heading}</span>
              </span>
              <span style={{ display: 'block', padding: '30px 22px 40px' }}>
                <span style={{ display: 'block', font: '500 12.5px var(--mono)', letterSpacing: '0.1em', color: '#a8441f' }}>BITCOIN · THIS WEEK</span>
                <span data-latest="title" suppressHydrationWarning style={{ display: 'block', font: '700 clamp(28px, 3.6vw, 40px)/1.1 var(--serif)', letterSpacing: '-0.012em', marginTop: 14, textWrap: 'balance' }}>{title}</span>
              </span>
            </a>
          )}
        </div>
        <div style={{ flex: '1 1 380px', minWidth: 0 }}>
          <div style={{ fontFamily: 'var(--mono)', fontSize: 13, letterSpacing: '0.14em', color: '#a8441f' }}>{t.weeklyName} · {t.latest}</div>
          <h2 data-latest="heading" suppressHydrationWarning style={{ font: '600 clamp(30px, 3.6vw, 46px)/1.08 var(--serif)', letterSpacing: '-0.01em', margin: '14px 0 0', textWrap: 'balance' }}>{heading}</h2>
          <p style={{ margin: '18px 0 0', color: '#4a4038', fontSize: 17, maxWidth: '32em' }}>{t.weeklyBody}</p>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12, marginTop: 24 }}>
            <div style={row}><span style={number('#23465a')}>I</span><span><b>{t.partA}</b> {t.partAText}</span></div>
            <div style={row}><span style={number('#a8441f')}>II</span><span><b>{t.partB}</b> {t.partBText}</span></div>
            <div style={row}><span style={number('#23465a')}>III</span><span><b>{t.partC}</b> {t.partCText}</span></div>
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '12px 22px', marginTop: 28 }}>
            <a href={href} style={{ display: 'inline-block', background: '#a8441f', color: '#f2e9d8', textDecoration: 'none', fontWeight: 600, borderRadius: 999, padding: '13px 22px' }}>{t.readIssue}</a>
            <a href="/weekly">{t.allIssues}</a>
          </div>
        </div>
      </div>
    </section>
  );
}
