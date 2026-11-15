import type { Copy, Lang } from '../copy';
import { ISSUES } from '../issues';

// /haftalik: every issue of the weekly, newest first. An issue itself is a static page.
export function Weekly({ t, lang }: { t: Copy; lang: Lang }) {
  return (
    <main style={{ background: '#f2e9d8' }}>
      <div style={{ maxWidth: 860, margin: '0 auto', padding: '72px 28px 96px' }}>
        <div style={{ fontFamily: 'var(--mono)', fontSize: 13, letterSpacing: '0.14em', color: '#a8441f' }}>{t.weeklyName} · BITCOIN</div>
        <h1 style={{ font: '600 clamp(36px, 5vw, 60px)/1.04 var(--serif)', letterSpacing: '-0.015em', margin: '16px 0 0', textWrap: 'balance' }}>{t.indexTitle}</h1>
        <p style={{ fontSize: 18, color: '#4a4038', maxWidth: '34em', margin: '20px 0 0' }}>{t.indexLede}</p>
        <ol style={{ listStyle: 'none', margin: '44px 0 0', padding: 0, borderBottom: '1px solid #d8cdb8' }}>
          {ISSUES.map((issue) => (
            <li key={issue.n} style={{ borderTop: '2px solid #17120e' }}>
              <a href={issue.href} className="k-issue" style={{ display: 'block', padding: '22px 0 24px', textDecoration: 'none', color: '#17120e' }}>
                <span style={{ font: '500 13.5px var(--mono)', color: '#a8441f' }}>{t.issueWord} {issue.n} · {issue.dates[lang]}</span>
                <span className="k-issue-title" lang="tr" style={{ display: 'block', font: '600 clamp(24px, 3vw, 32px)/1.15 var(--serif)', marginTop: 6, textWrap: 'balance' }}>{issue.title}</span>
                {lang === 'en' && (
                  <span style={{ display: 'block', font: 'italic 500 17px/1.4 var(--serif)', color: '#4a4038', marginTop: 6 }}>“{issue.titleEn}.” {t.issueLanguage}</span>
                )}
              </a>
            </li>
          ))}
        </ol>
        <p style={{ margin: '30px 0 0' }}><a href="/#ask" style={{ fontWeight: 600 }}>{t.navAsk}</a></p>
      </div>
    </main>
  );
}
