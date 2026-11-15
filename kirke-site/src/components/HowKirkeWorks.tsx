import type { CSSProperties, ReactNode } from 'react';
import type { Copy } from '../copy';

// /how-it-works: how an issue (or an answer) is made, as a flow, and the three promises.
// The flow reads left to right on a wide screen and top to bottom on a phone (styles.css, .k-flow).

const mono: CSSProperties = { fontFamily: 'var(--mono)', fontSize: 12, fontWeight: 600, letterSpacing: '0.12em' };
const box: CSSProperties = { boxSizing: 'border-box', padding: 16, display: 'flex', alignItems: 'center', background: '#fbf6ec', border: '1px solid #d8cdb8', borderRadius: 12, fontSize: 16, lineHeight: 1.4 };
const chip = (crowd: boolean): CSSProperties => ({ minHeight: 48, padding: '6px 12px', display: 'flex', alignItems: 'center', borderRadius: 10, fontSize: 14, fontWeight: 600, lineHeight: 1.25, background: crowd ? '#dde9ef' : '#f4dfd3', color: crowd ? '#23465a' : '#7d3014' });

// An arrow drawn in CSS so that it stretches with the gap it crosses. `turn` points it down on a phone;
// `down` always points down.
function Arrow({ className = '', style }: { className?: string; style?: CSSProperties }) {
  return (
    <div className={`k-arrow ${className}`} aria-hidden="true" style={style}>
      <span className="k-arrow-line" />
      <svg className="k-arrow-head" viewBox="0 0 10 10" width="10" height="10"><path d="M0 0 L10 5 L0 10 Z" fill="#8a7a68" /></svg>
    </div>
  );
}

function Step({ title, text, style, textColor = '#4a4038', className }: { title: string; text: string; style?: CSSProperties; textColor?: string; className?: string }) {
  return (
    <div className={className} style={{ ...box, ...style }}>
      <span><b>{title}</b><br /><span style={{ color: textColor }}>{text}</span></span>
    </div>
  );
}

function Section({ children }: { children: ReactNode }) {
  return <main style={{ background: '#f2e9d8' }}><div style={{ maxWidth: 1200, margin: '0 auto', padding: '64px 28px 96px' }}>{children}</div></main>;
}

export function HowKirkeWorks({ t }: { t: Copy }) {
  return (
    <Section>
      <div style={{ fontFamily: 'var(--mono)', fontSize: 13, fontWeight: 600, letterSpacing: '0.14em', color: '#a8441f' }}>{t.flowEyebrow}</div>
      <h1 style={{ maxWidth: 900, margin: '12px 0 0', font: '700 clamp(34px, 4.4vw, 52px)/1.08 var(--serif)', letterSpacing: '-0.01em', textWrap: 'balance' }}>{t.flowTitle}</h1>
      <p style={{ maxWidth: 820, margin: '24px 0 0', fontSize: 19, lineHeight: 1.55, color: '#4a4038' }}>{t.flowLede}</p>

      <div className="k-flow">
        {/* Where a piece starts: the Sunday issue, or a reader's question */}
        <div className="k-flow-inputs">
          {t.flowInputs.map((input) => (
            <div key={input.title} className="k-flow-input">
              <Step title={input.title} text={input.text} />
              <Arrow className="k-wide" />
            </div>
          ))}
        </div>
        <Arrow className="k-arrow-down k-narrow" />

        <div className="k-flow-editor" style={{ boxSizing: 'border-box', padding: 24, display: 'flex', alignItems: 'center', background: '#a8441f', color: '#f7f0e2', borderRadius: 16, boxShadow: '0 14px 34px rgba(23,18,14,.18)', fontSize: 16, lineHeight: 1.45 }}>
          <span>
            <span style={{ fontFamily: 'var(--mono)', fontSize: 12, letterSpacing: '0.12em' }}>{t.flowEditorLabel}</span><br />
            <b style={{ font: '700 26px/1.2 var(--serif)' }}>{t.flowEditorName}</b><br />
            {t.flowEditorText}
          </span>
        </div>
        <Arrow className="k-arrow-turn k-flow-to-desks" />

        <div className="k-flow-desks" style={{ boxSizing: 'border-box', padding: '20px 24px 16px', background: '#fbf6ec', border: '1px solid #d8cdb8', borderRadius: 16 }}>
          <div style={{ ...mono, color: '#4a4038' }}>{t.flowDesksLabel}</div>
          <ul className="k-desks">
            <li style={chip(true)}>{t.flowCrowdDesk}</li>
            {t.flowDesks.map((desk) => <li key={desk} style={chip(false)}>{desk}</li>)}
            <li className="k-desks-note" style={{ display: 'flex', alignItems: 'center', fontSize: 14, lineHeight: 1.35, color: '#4a4038' }}>{t.flowDesksNote}</li>
          </ul>
        </div>

        {/* From the desks' findings down to the writers: an elbow on a wide screen, one arrow on a phone */}
        <div className="k-flow-elbow k-wide" aria-hidden="true">
          <span style={{ position: 'absolute', left: 'calc(76.39% - 1px)', top: 0, height: 70, width: 2, background: '#8a7a68' }} />
          <span style={{ position: 'absolute', left: '9.72%', right: 'calc(23.61% - 1px)', top: 69, height: 2, background: '#8a7a68' }} />
          <Arrow className="k-arrow-down" style={{ position: 'absolute', left: 'calc(9.72% - 5px)', top: 69, bottom: 0, height: 'auto', margin: 0 }} />
        </div>
        <Arrow className="k-arrow-down k-narrow" />

        <Step className="k-flow-writers" title={t.flowWriters.title} text={t.flowWriters.text} />
        <Arrow className="k-arrow-turn k-flow-a1" />
        <Step className="k-flow-check" title={t.flowCheck.title} text={t.flowCheck.text} />
        <Arrow className="k-arrow-turn k-flow-a2" />
        <Step className="k-flow-issue" title={t.flowIssue.title} text={t.flowIssue.text} textColor="#d8cdb8" style={{ background: '#17120e', color: '#f2e9d8', border: 0 }} />
        <Arrow className="k-arrow-turn k-flow-a3" />
        <Step className="k-flow-yes" title={t.flowYes.title} text={t.flowYes.text} style={{ border: '2px solid #a8441f' }} />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(280px, 100%), 1fr))', gap: '24px 48px', marginTop: 80 }}>
        {t.promises.map((promise, i) => (
          <div key={promise.title} style={{ padding: 24, borderTop: `2px solid ${i === t.promises.length - 1 ? '#a8441f' : '#17120e'}`, fontSize: 15, lineHeight: 1.5, color: '#4a4038' }}>
            <h2 style={{ margin: '0 0 8px', font: '700 22px/1.25 var(--serif)', color: '#17120e' }}>{promise.title}</h2>
            {promise.text}
          </div>
        ))}
      </div>
    </Section>
  );
}
