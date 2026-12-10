import type { CSSProperties, ReactNode } from 'react';
import type { Copy } from '../copy';
import { boardStyle } from './hiw';

// /how-it-works, ported from the design canvas (direction A, "How it works" board):
// #1 one run as a hairline graph on a 1184 × 1040 board, #2 the three daily KZAI steps, Α Β Γ.
// Wide screens scale the board to fit; narrow screens stack the same boxes.

const W = 1184;
const H = 1040;
const LINE = 'rgba(242,233,216,0.55)';
const BOX_LINE = 'rgba(242,233,216,0.45)';
const DIM = 'var(--bone-dim)';
const DESK_X = [112, 272, 432, 592, 752, 912, 1072];

const label: CSSProperties = {
  fontFamily: 'var(--sans)',
  fontStretch: '75%',
  fontWeight: 500,
  fontSize: 14,
  letterSpacing: 1.4,
  textTransform: 'uppercase',
};
const tag: CSSProperties = { ...label, fontSize: 11, color: DIM };
const title: CSSProperties = { fontFamily: 'var(--display)', fontWeight: 300, fontSize: 24, lineHeight: '28px' };

// [x1, y1, x2, y2, arrow]
const LINES: [number, number, number, number, boolean][] = [
  [592, 128, 592, 226, true],
  [198, 128, 198, 292, false],
  [198, 292, 386, 292, true],
  [986, 128, 986, 292, false],
  [986, 292, 798, 292, true],
  [592, 352, 592, 400, false],
  [112, 400, 1072, 400, false],
  ...DESK_X.map((x): [number, number, number, number, boolean] => [x, 400, x, 442, true]),
  ...DESK_X.map((x): [number, number, number, number, boolean] => [x, 520, x, 568, false]),
  [112, 568, 1072, 568, false],
  [592, 568, 592, 610, true],
  [592, 704, 592, 762, true],
  [592, 856, 592, 914, true],
];

function Box({ at, tagText, name, accent }: { at: CSSProperties; tagText: string; name: string; accent?: boolean }) {
  return (
    <div
      style={{
        position: 'absolute',
        ...at,
        boxSizing: 'border-box',
        padding: '12px 16px',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'center',
        gap: 4,
        border: `1px solid ${accent ? 'var(--kirke)' : BOX_LINE}`,
        background: 'var(--ground)',
      }}
    >
      <span style={tag}>{tagText}</span>
      <span style={title}>{name}</span>
    </div>
  );
}

function Stats({ t }: { t: Copy }) {
  return (
    <div style={{ display: 'flex', gap: 24 }}>
      {t.hiwStats.map((s) => (
        <span key={s.label}>
          <span style={{ fontFamily: 'var(--display)', fontWeight: 200, fontSize: 44, lineHeight: '48px' }}>{s.n}</span>
          <br />
          <span style={{ fontSize: 12, color: DIM }}>{s.label}</span>
        </span>
      ))}
    </div>
  );
}

function Board({ t }: { t: Copy }) {
  const top = t.hiwInputs;
  return (
    <div className="k-board-fit">
      <div className="k-board-slot" style={boardStyle(W, H)}>
        <div className="k-board k-board-plain">
          <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} aria-hidden="true" style={{ position: 'absolute', inset: 0, overflow: 'visible' }}>
            <defs>
              <marker id="hiw-a" orient="auto" markerWidth="5" markerHeight="5" refX="2" refY="2" overflow="visible">
                <path d="M0 0 L4 2 L0 4 Z" fill={LINE} />
              </marker>
            </defs>
            {LINES.map(([x1, y1, x2, y2, arrow], i) => (
              <line
                key={i}
                x1={x1}
                y1={y1}
                x2={x2}
                y2={y2}
                stroke={LINE}
                strokeWidth={1.25}
                strokeLinecap="round"
                markerEnd={arrow ? 'url(#hiw-a)' : undefined}
              />
            ))}
          </svg>

          {top.map((box, i) => (
            <Box key={box.name} at={{ left: [48, 442, 836][i], top: 40, width: 300, height: 88 }} tagText={box.tag} name={box.name} />
          ))}

          <div
            style={{
              position: 'absolute',
              left: 392,
              top: 232,
              width: 400,
              height: 120,
              boxSizing: 'border-box',
              padding: 16,
              display: 'flex',
              alignItems: 'center',
              gap: 16,
              border: '1px solid var(--bone)',
              background: 'var(--ground)',
            }}
          >
            <img src="/brand/kirke-medallion.svg" alt="" width={80} height={80} style={{ width: 80, height: 80, borderRadius: '50%', border: '1px solid var(--bone)' }} />
            <span>
              <span style={tag}>{t.hiwEditorTag}</span>
              <br />
              <span style={{ fontFamily: 'var(--display)', fontWeight: 300, fontSize: 40, lineHeight: '48px' }}>{t.editorName}</span>
            </span>
          </div>

          <ul style={{ listStyle: 'none', margin: 0, padding: 0 }}>
            {t.hiwDesks.map((desk, i) => (
              <li
                key={desk}
                style={{
                  position: 'absolute',
                  left: 40 + i * 160,
                  top: 448,
                  width: 144,
                  height: 72,
                  boxSizing: 'border-box',
                  padding: 8,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  textAlign: 'center',
                  border: `1px solid ${BOX_LINE}`,
                  background: 'var(--ground)',
                  ...label,
                  fontSize: 13,
                  lineHeight: '17px',
                }}
              >
                {desk}
              </li>
            ))}
          </ul>

          <Box at={{ left: 392, top: 616, width: 400, height: 88 }} tagText={t.hiwWritersTag} name={t.hiwWritersName} />
          <Box at={{ left: 392, top: 768, width: 400, height: 88 }} tagText={t.hiwGateTag} name={t.yesTitle} accent />
          <div
            style={{
              position: 'absolute',
              left: 392,
              top: 920,
              width: 400,
              height: 72,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              background: 'var(--bone)',
              color: 'var(--ground)',
              fontFamily: 'var(--display)',
              fontWeight: 300,
              fontSize: 26,
            }}
          >
            {t.hiwPublished}
          </div>

          <div style={{ position: 'absolute', left: 846, top: 616, width: 290, ...tag }}>{t.statKicker}</div>
          <div style={{ position: 'absolute', left: 846, top: 640, width: 290 }}><Stats t={t} /></div>
          <p style={{ position: 'absolute', left: 48, top: 784, width: 300, margin: 0, fontSize: 14, lineHeight: '20px', color: DIM }}>{t.hiwGateNote}</p>
        </div>
      </div>
    </div>
  );
}

function Down() {
  return <div aria-hidden="true" style={{ width: 1, height: 28, background: LINE, margin: '0 auto' }} />;
}

function MobileBox({ children, border = BOX_LINE, fill }: { children: ReactNode; border?: string; fill?: boolean }) {
  return (
    <div
      style={{
        border: `1px solid ${border}`,
        padding: '12px 16px',
        display: 'flex',
        flexDirection: 'column',
        gap: 4,
        background: fill ? 'var(--bone)' : 'var(--ground)',
        color: fill ? 'var(--ground)' : undefined,
      }}
    >
      {children}
    </div>
  );
}

function Stack({ t }: { t: Copy }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column' }}>
      <div style={{ display: 'grid', gap: 12 }}>
        {t.hiwInputs.map((box) => (
          <MobileBox key={box.name}><span style={tag}>{box.tag}</span><span style={title}>{box.name}</span></MobileBox>
        ))}
      </div>
      <Down />
      <div style={{ border: '1px solid var(--bone)', padding: 14, display: 'flex', alignItems: 'center', gap: 14 }}>
        <img src="/brand/kirke-medallion.svg" alt="" width={60} height={60} style={{ width: 60, height: 60, borderRadius: '50%', border: '1px solid var(--bone)' }} />
        <span><span style={tag}>{t.hiwEditorTag}</span><br /><span style={{ fontFamily: 'var(--display)', fontWeight: 300, fontSize: 34, lineHeight: '40px' }}>{t.editorName}</span></span>
      </div>
      <Down />
      <ul style={{ listStyle: 'none', margin: 0, padding: 0, display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
        {t.hiwDesks.map((desk) => (
          <li key={desk} style={{ border: `1px solid ${BOX_LINE}`, minHeight: 56, padding: 8, display: 'flex', alignItems: 'center', justifyContent: 'center', textAlign: 'center', ...label, fontSize: 12, lineHeight: '16px' }}>{desk}</li>
        ))}
      </ul>
      <Down />
      <MobileBox><span style={tag}>{t.hiwWritersTag}</span><span style={title}>{t.hiwWritersName}</span></MobileBox>
      <Down />
      <MobileBox border="var(--kirke)"><span style={tag}>{t.hiwGateTag}</span><span style={title}>{t.yesTitle}</span></MobileBox>
      <Down />
      <MobileBox fill><span style={{ ...title, fontSize: 26, textAlign: 'center' }}>{t.hiwPublished}</span></MobileBox>
      <p style={{ margin: '24px 0 0', fontSize: 14, lineHeight: '20px', color: DIM }}>{t.hiwGateNote}</p>
      <div style={{ marginTop: 24, display: 'flex', flexDirection: 'column', gap: 8 }}>
        <span style={tag}>{t.statKicker}</span>
        <Stats t={t} />
      </div>
    </div>
  );
}

export function HowKirkeWorks({ t }: { t: Copy }) {
  return (
    <main>
      <section className="k-hiwa-pad" style={{ maxWidth: 1280, margin: '0 auto', padding: '96px 48px 48px', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(360px, 100%), 1fr))', gap: 48, alignItems: 'end' }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
          <div style={{ ...label, color: 'var(--kirke)' }}>{t.flowEyebrow}</div>
          <h1 style={{ margin: 0, fontFamily: 'var(--display)', fontWeight: 200, fontSize: 'clamp(48px, 6.5vw, 96px)', lineHeight: 0.98, letterSpacing: -3 }}>{t.hiwTitle}</h1>
        </div>
        <p style={{ margin: 0, fontSize: 18, lineHeight: '28px', color: DIM }}>{t.flowLede}</p>
      </section>

      <section className="k-hiwa-pad" style={{ maxWidth: 1280, margin: '0 auto', padding: '0 48px' }}>
        <h2 style={{ ...label, margin: 0, color: DIM, padding: '24px 0', borderTop: '1px solid var(--hair)' }}>{t.hiwRunLabel}</h2>
        <div style={{ paddingBottom: 24 }}>
          <div className="k-hiwa-board"><Board t={t} /></div>
          <div className="k-hiwa-stack"><Stack t={t} /></div>
        </div>
      </section>

      <section className="k-hiwa-pad" style={{ maxWidth: 1280, margin: '0 auto', padding: '48px 48px 96px' }}>
        <h2 style={{ ...label, margin: 0, color: DIM, padding: '24px 0' }}>{t.hiwDailyLabel}</h2>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(280px, 100%), 1fr))', gap: '0 40px' }}>
          {t.cupSteps.slice(0, 3).map((step) => (
            <div key={step.mark} style={{ padding: '32px 0', borderTop: '1px solid var(--hair)', display: 'flex', flexDirection: 'column', gap: 8 }}>
              <span aria-hidden="true" style={{ fontFamily: 'var(--display)', fontWeight: 200, fontSize: 56, lineHeight: '56px' }}>{step.mark}</span>
              <h3 style={{ ...label, margin: 0 }}>{step.title}</h3>
              <p style={{ margin: 0, fontSize: 15, lineHeight: '22px', color: DIM }}>{step.note}</p>
            </div>
          ))}
        </div>
      </section>
    </main>
  );
}
