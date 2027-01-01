import type { Copy } from '../copy';
import { issueHref, pdfHref, useIssues, weekOf } from '../issues';

// /weekly: every issue of the weekly, newest first, from the list in the bucket.
export function Weekly({ t }: { t: Copy }) {
  const list = useIssues();
  return (
    <main style={{ background: 'var(--ground)' }}>
      <div style={{ maxWidth: 860, margin: '0 auto', padding: '72px 28px 96px' }}>
        <div style={{ fontFamily: 'var(--sans)', fontStretch: '75%', fontWeight: 500, textTransform: 'uppercase', fontSize: 13, letterSpacing: '0.14em', color: '#E2623A' }}>{t.weeklyName} · {t.weeklyKind}</div>
        <h1 style={{ font: '300 clamp(36px, 5vw, 60px)/1.04 var(--display)', letterSpacing: '-0.015em', margin: '16px 0 0', textWrap: 'balance' }}>{t.indexTitle}</h1>
        <p style={{ fontSize: 18, color: 'rgba(242,233,216,.62)', maxWidth: '34em', margin: '20px 0 0' }}>{t.indexLede}</p>
        {list.state === 'ready' && list.issues.length > 0 && (
          <ol style={{ listStyle: 'none', margin: '44px 0 0', padding: 0, borderBottom: '1px solid rgba(242,233,216,.16)' }}>
            {list.issues.map((issue) => {
              const pdf = pdfHref(issue);
              return (
                <li key={issue.number} style={{ borderTop: '1px solid rgba(242,233,216,.4)' }}>
                  <a href={issueHref(issue)} className="k-issue" style={{ display: 'block', padding: pdf ? '22px 0 0' : '22px 0 24px', textDecoration: 'none', color: '#F2E9D8' }}>
                    <span style={{ font: '500 13.5px var(--mono)', color: '#E2623A' }}>{t.issueWord} {issue.number} · {weekOf(issue)}</span>
                    <span className="k-issue-title" style={{ display: 'block', font: '300 clamp(24px, 3vw, 32px)/1.15 var(--display)', marginTop: 6, textWrap: 'balance' }}>{issue.title}</span>
                    {issue.dek && <span style={{ display: 'block', fontSize: 16.5, color: 'rgba(242,233,216,.62)', maxWidth: '40em', marginTop: 8 }}>{issue.dek}</span>}
                  </a>
                  {pdf && (
                    <p style={{ margin: 0, padding: '10px 0 22px', font: '500 13px var(--mono)' }}>
                      <a href={pdf}>{t.issuePdf}</a>
                    </p>
                  )}
                </li>
              );
            })}
          </ol>
        )}
        {list.state === 'ready' && list.issues.length === 0 && <p style={{ margin: '44px 0 0', color: 'rgba(242,233,216,.62)' }}>{t.indexEmpty}</p>}
        {list.state === 'failed' && <p style={{ margin: '44px 0 0', color: '#E2623A' }}>{t.indexFailed}</p>}
        <p style={{ margin: '30px 0 0' }}><a href="/#ask" style={{ fontWeight: 600 }}>{t.navAsk}</a></p>
      </div>
    </main>
  );
}
