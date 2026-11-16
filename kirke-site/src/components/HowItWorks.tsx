import type { CSSProperties, ReactNode } from 'react';
import type { Copy } from '../copy';
import { Dot, Key, Wires, boardStyle, pos, type Kind, type Wire } from './hiw';

// The home page's one "how it works": KZAI's day on the left, Kirke's Sunday on the right.
// Wide screens draw the approved diagram (it scales to the column). Narrow screens stack the same words.
// The marks are the site's own seals, not redrawn.

const ISSUE_HREF = '/weekly/1';
const SAFFRON = '#E8A93B';
const RULE = '#7FA6BA';
const TERRA = '#C2552B';
const XS = [59, 89, 119, 149, 179, 209, 239];
const DESK_Y = [132, 190, 248, 306, 364, 422, 480];

const ROWS: { y: number; n: number; hot?: number; op: number[] }[] = [
  { y: 206, n: 7, op: [1, 0.75, 0.9, 0.6, 0.85, 1, 0.75] },
  { y: 234, n: 7, hot: 6, op: [0.9, 0.6, 0.85, 1, 0.75, 0.9, 1] },
  { y: 262, n: 7, op: [0.85, 1, 0.75, 0.9, 0.6, 0.85, 1] },
  { y: 290, n: 7, op: [0.75, 0.9, 0.6, 0.85, 1, 0.75, 0.9] },
  { y: 318, n: 7, op: [0.6, 0.85, 1, 0.75, 0.9, 0.6, 0.85] },
  { y: 346, n: 3, op: [1, 0.75, 0.9] },
];

function homeWires(): Wire[] {
  const fans = XS.map((x): Wire => ({ d: `M149,166 C149,184 ${x},178 ${x},196`, stroke: RULE, w: 1, ghost: 0.17, flow: 0.57 }));
  const merges = XS.map((x, i): Wire => ({
    d: `M${x},350 C${x},387.4 149,380.6 149,418`,
    stroke: SAFFRON,
    w: 1,
    ghost: 0.2,
    flow: 0.66,
    dots: i === 0 ? [{ dur: '2.2s', begin: '-0.3s' }] : i === XS.length - 1 ? [{ dur: '2.2s', begin: '-1.1s' }] : undefined,
  }));
  const toDesks = DESK_Y.map((y, i): Wire => ({
    d: `M680,302 C705,302 705,${y} 730,${y}`,
    stroke: SAFFRON,
    w: 1.2,
    ghost: 0.24,
    flow: 0.81,
    marker: 'a',
    dots: i === 0 ? [{ dur: '2s' }] : i === 3 ? [{ dur: '2s', begin: '-0.9s' }] : i === 6 ? [{ dur: '2s', begin: '-1.8s' }] : undefined,
  }));
  const toWriters = DESK_Y.map((y): Wire => ({ d: `M920,${y} C949,${y} 949,146 978,146`, stroke: SAFFRON, w: 1, ghost: 0.17, flow: 0.57 }));
  return [
    ...fans,
    { d: 'M246,234 L284,234', stroke: SAFFRON, w: 1, ghost: 0.7, staticDash: '2 4' },
    ...merges,
    { d: 'M590,170 L590,212', stroke: RULE, w: 1.5, ghost: 0.28, flow: 0.95, marker: 'r' },
    ...toDesks,
    { d: 'M254,446 C330,446 330,488 420,488 L730,488', stroke: RULE, w: 1.5, ghost: 0.28, flow: 0.95, marker: 'r', dots: [{ dur: '3.2s', r: 3 }] },
    ...toWriters,
    { d: 'M968,146 L978,146', stroke: SAFFRON, w: 1.5, ghost: 1, marker: 'a' },
    { d: 'M1063,170 L1063,220', stroke: SAFFRON, w: 1.5, ghost: 0.28, flow: 0.95, marker: 'a' },
    { d: 'M1148,246 C1176,246 1176,146 1150,146', stroke: RULE, w: 1.5, ghost: 1, staticDash: '4 4', marker: 'r', dots: [{ dur: '1.8s' }] },
    { d: 'M1063,270 L1063,320', stroke: RULE, w: 1.5, ghost: 0.28, flow: 0.95, marker: 'r' },
    { d: 'M1063,370 L1063,410', stroke: TERRA, w: 1.5, ghost: 0.28, flow: 0.95, marker: 'h' },
  ];
}

function AgentDots() {
  return (
    <>
      {ROWS.flatMap((row) => XS.slice(0, row.n).map((x, i) => {
        if (row.hot === i) {
          return (
            <g key={`${x}-${row.y}`}>
              <circle className="k-pulse-ring" cx={x} cy={row.y} r="7" fill="none" stroke={SAFFRON} strokeWidth="1.5" />
              <circle cx={x} cy={row.y} r="6" fill={SAFFRON} filter="url(#home-glow)" />
            </g>
          );
        }
        const opacity = row.op[i] ?? 1;
        return (
          <g key={`${x}-${row.y}`}>
            <circle cx={x} cy={row.y} r="5.5" fill="#17120E" stroke={SAFFRON} strokeOpacity={opacity} strokeWidth="1.5" />
            <circle cx={x} cy={row.y} r="2.2" fill={SAFFRON} fillOpacity={opacity} />
          </g>
        );
      }))}
    </>
  );
}

function Pill({ kind, style, title, note }: { kind: Kind; style: CSSProperties; title: string; note: string }) {
  return (
    <div className={`k-node k-n-${kind} k-pill`} style={style}>
      <Dot kind={kind} />
      <span><b>{title}</b><small>{note}</small></span>
    </div>
  );
}

function VLine({ kind, tall }: { kind: Kind; tall?: boolean }) {
  return <div className={`k-vline k-vline-${kind}${tall ? ' k-vline-tall' : ''}`} aria-hidden="true" />;
}

function MNode({ kind, title, note, children, editor }: { kind: Kind; title: string; note?: string; children?: ReactNode; editor?: boolean }) {
  const words = editor
    ? <span><b>{title}</b>{note && <small>{note}</small>}</span>
    : <><b>{title}</b>{note && <small>{note}</small>}</>;
  return (
    <div className={`k-mnode k-mnode-${kind}${editor ? ' k-mnode-ed' : ''}`}>
      {children ?? <Dot kind={kind} />}
      {words}
    </div>
  );
}

export function HowItWorks({ t }: { t: Copy }) {
  const key = [
    { kind: 'a' as const, label: t.legendAgent },
    { kind: 'r' as const, label: t.legendRule },
    { kind: 'h' as const, label: t.legendPerson },
  ];
  const crowdFirst = [t.homeDesks[t.homeDesks.length - 1], ...t.homeDesks.slice(0, -1)];
  return (
    <section id="how" className="k-hiw" aria-labelledby="how-title">
      <div className="k-hiw-wrap">
        <div className="k-hiw-head">
          <div>
            <p className="k-eyebrow">{t.homeHowEyebrow}</p>
            <h2 id="how-title">{t.homeHowBefore}<em>{t.homeHowEm}</em>{t.homeHowAfter}</h2>
          </div>
          <div>
            <p className="k-hiw-sub">{t.homeHowBody}</p>
            <div className="k-hiw-ctas">
              <a className="k-hiw-btn" href="/how-it-works">{t.homeHowCta} <span aria-hidden="true">→</span></a>
              <a className="k-hiw-btn k-hiw-ghost" href={ISSUE_HREF}>{t.homeHowIssue}</a>
            </div>
          </div>
        </div>

        <div className="k-hiw-desk">
          <div className="k-board-fit">
            <div className="k-board-slot" style={boardStyle(1200, 640)}>
              <div className="k-board k-dots">
                <p className="k-sr">{t.homeHowSummary}</p>
                <div className="k-sub" style={pos(20, 20, 420, 540)} />
                <div className="k-sub" style={pos(460, 20, 720, 540)} />
                <Wires id="home" wires={homeWires()} width={1200} height={640}>
                  <AgentDots />
                </Wires>

                <div className="k-lhead" style={pos(44, 42)}>
                  <img src="/brand/kzai.svg" alt="" width={30} height={30} />
                  <div>
                    <div className="k-tag">{t.layerCrowd}</div>
                    <h3 className="k-ltitle">{t.layerCrowdTitle}</h3>
                  </div>
                </div>
                <Pill kind="r" style={pos(64, 122, 170, 44)} title={t.morningPaper} note={t.morningPaperNote} />
                <div className="k-node k-n-a k-loopbox" style={pos(284, 186, 140, 196)}>
                  <span className="k-tag k-tag-saf">{t.oneOf}</span>
                </div>
                <div className="k-loop-pill k-above" style={pos(332, 228, 44)}>{t.loopRead}</div>
                <div className="k-loop-pill k-above" style={pos(296, 285, 51)}>{t.loopTrade}</div>
                <div className="k-loop-pill k-above" style={pos(358, 285, 58)}>{t.loopDecide}</div>
                <p className="k-quote k-above" style={pos(296, 328, 118)}>{t.loopCaption}<em>{t.loopWords}</em></p>
                <span className="k-loop-arrow k-above" aria-hidden="true">↻</span>
                <Pill kind="r" style={pos(44, 418, 210, 56)} title={t.dailyRecord} note={t.dailyRecordNote} />
                <p className="k-micro" style={pos(44, 494, 360)}>
                  <b>{t.microLabel}</b> {t.microText} <em aria-hidden="true">→</em> <b>{t.macroLabel}</b> {t.macroText}
                </p>

                <div className="k-lhead" style={pos(484, 42)}>
                  <img src="/brand/kirke.svg" alt="" width={30} height={30} />
                  <div>
                    <div className="k-tag">{t.layerRoom}</div>
                    <h3 className="k-ltitle">{t.layerRoomTitle}</h3>
                  </div>
                </div>
                <Pill kind="r" style={pos(490, 122, 200, 48)} title={t.everySunday} note={t.everySundayNote} />
                <div className="k-node k-n-a k-editor" style={pos(500, 214, 180, 176)}>
                  <img src="/brand/kirke.svg" alt="" width={52} height={52} />
                  <div className="k-tag k-tag-saf">{t.editorKicker}</div>
                  <div className="k-name">{t.editorName}</div>
                  <div className="k-chips">{t.editorChips.map((chip) => <span key={chip}>{chip}</span>)}</div>
                </div>
                <div className="k-desks-label" style={pos(730, 86)}>{t.desksLabel}</div>
                <ul className="k-flat">
                  {t.homeDesks.map((desk, i) => (
                    <li key={desk.title} className="k-node k-n-a k-pill" style={pos(730, 110 + i * 58, 190, 44)}>
                      <Dot kind="a" />
                      <span><b>{desk.title}</b><small>{desk.note}</small></span>
                    </li>
                  ))}
                </ul>
                <div className="k-bridge" style={pos(405, 477)}>{t.recordBridge}</div>
                <Pill kind="a" style={pos(978, 122, 170, 48)} title={t.writersTitle} note={t.writersNote} />
                <Pill kind="r" style={pos(978, 222, 170, 48)} title={t.factTitle} note={t.factNote} />
                <div className="k-rlab" style={pos(1110, 189)}>{t.factBack}</div>
                <Pill kind="h" style={pos(978, 322, 170, 48)} title={t.yesTitle} note={t.yesNote} />
                <div className="k-rlab" style={pos(1072, 284)}>{t.passLabel}</div>
                <div className="k-node k-n-letter" style={pos(978, 412, 170, 112)}>
                  <div className="k-tag">{t.letterKicker}</div>
                  <div className="k-lt">{t.letterName}</div>
                  <div className="k-lh">{t.letterTitle}</div>
                  <div className="k-tag k-letter-meta">{t.letterMeta}</div>
                </div>

                <Wires id="home-loop" className="k-wires k-wires-top" wires={[]} width={1200} height={640}>
                  <circle cx="354" cy="276" r="38" fill="none" stroke={SAFFRON} strokeOpacity="0.45" strokeWidth="1.5" />
                  <circle className="k-dash" cx="354" cy="276" r="38" fill="none" stroke={SAFFRON} strokeWidth="1.5" />
                  <circle className="k-flowdot" r="3" fill={SAFFRON} filter="url(#home-loop-glow)">
                    <animateMotion dur="3s" repeatCount="indefinite" path="M354,238 A38,38 0 1,1 353.99,238" />
                  </circle>
                </Wires>

                <div className="k-hiw-foot" style={pos(24, 584, 1152)}>
                  <span>{t.disclaimer}</span>
                  <Key items={key} />
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className="k-hiw-mob">
          <div className="k-mcard">
            <div className="k-mhead">
              <img src="/brand/kzai.svg" alt="" width={28} height={28} />
              <div>
                <div className="k-tag">{t.layerCrowd}</div>
                <h3 className="k-ltitle">{t.layerCrowdTitle}</h3>
              </div>
            </div>
            <MNode kind="r" title={t.morningPaper} note={t.morningPaperShort} />
            <VLine kind="r" />
            <div className="k-mswarm" aria-hidden="true">
              {Array.from({ length: 38 }, (_, i) => <span key={i} className={i === 13 ? 'k-hi' : undefined} />)}
            </div>
            <div className="k-mloop">
              <span>{t.loopRead}</span><em aria-hidden="true">→</em>
              <span>{t.loopDecide}</span><em aria-hidden="true">→</em>
              <span>{t.loopTrade}</span><em className="k-re" aria-hidden="true">↺</em>
            </div>
            <p className="k-mnote">{t.eachOwn}</p>
            <VLine kind="a" />
            <MNode kind="r" title={t.dailyRecord} note={t.dailyRecordShort} />
          </div>
          <div className="k-mbridge">
            <VLine kind="r" tall />
            <span>{t.recordBridge}</span>
            <VLine kind="r" tall />
          </div>
          <div className="k-mcard">
            <div className="k-mhead">
              <img src="/brand/kirke.svg" alt="" width={28} height={28} />
              <div>
                <div className="k-tag">{t.layerRoom}</div>
                <h3 className="k-ltitle">{t.layerRoomTitle}</h3>
              </div>
            </div>
            <MNode kind="r" title={t.everySunday} note={t.everySundayShort} />
            <VLine kind="r" />
            <MNode kind="a" editor title={t.editorMobile} note={t.editorMobileNote}>
              <img src="/brand/kirke.svg" alt="" width={40} height={40} />
            </MNode>
            <VLine kind="a" />
            <div className="k-mdesks-label">{t.desksLabel}</div>
            <ul className="k-mdesks">
              {crowdFirst.map((desk) => (
                <li key={desk.title} className="k-mchip"><Dot kind="a" />{desk.title}</li>
              ))}
            </ul>
            <VLine kind="a" />
            <MNode kind="a" title={t.writersTitle} note={t.writersNote} />
            <VLine kind="a" />
            <MNode kind="r" title={t.factTitle} note={t.factMobileNote} />
            <VLine kind="r" />
            <MNode kind="h" title={t.yesTitle} note={t.yesNote} />
            <VLine kind="h" />
            <div className="k-mletter">
              <div className="k-tag">{t.letterMobileKicker}</div>
              <div className="k-lh">{t.letterTitle}</div>
            </div>
          </div>
          <Key items={key} />
          <p className="k-mnote k-mdisc">{t.disclaimer}</p>
        </div>
      </div>
    </section>
  );
}
