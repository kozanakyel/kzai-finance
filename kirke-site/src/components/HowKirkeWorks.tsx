import type { ReactNode } from 'react';
import type { Copy } from '../copy';
import { Dot, Key, Wires, boardStyle, pos, type Kind, type Wire } from './hiw';

// /how-it-works: the Sunday run as one graph, then one Issue 1 finding followed from the desk to the letter.
// Wide screens draw the graph; narrow screens stack the same desks and the same checks.

const SAFFRON = '#E8A93B';
const RULE = '#7FA6BA';
const TERRA = '#C2552B';
const DESK_X = [85, 270, 455, 640, 825, 1010, 1195];
const ISSUE_HREF = '/weekly/1';
// Desk cards are a little taller than the mockup's 272px so the wrapped source lines are not clipped.
const DESK_TOP = 350;
const DESK_H = 300;
const DESK_BOTTOM = DESK_TOP + DESK_H;
const BUS_Y = DESK_BOTTOM + 34;
const PIPE_TOP = BUS_Y + 48;
const PIPE_H = 176;
const PIPE_MID = PIPE_TOP + 88;
const PIPE_BOTTOM = PIPE_TOP + PIPE_H;
const GRAPH_H = PIPE_BOTTOM + 100;

// Bar geometry from the approved diagram (baseline y = 150, 0.4px per $K, with a 2px minimum).
// Days 9 and 12 are the ones whose stop-loss / other split the issue does not state in dollars.
const BAR_H: { otherH: number; stopH?: number }[] = [
  { otherH: 4.8 },
  { otherH: 3.2, stopH: 68 },
  { otherH: 2, stopH: 125.6 },
  { otherH: 2 },
  { otherH: 1.2, stopH: 88 },
  { otherH: 3.6 },
  { otherH: 2 },
];

function orchWires(): Wire[] {
  const fans = DESK_X.flatMap((x, i): Wire[] => {
    const travelling = i % 2 === 0;
    return [
      {
        d: `M640,270 C640,312.9 ${x},305.1 ${x},348`,
        stroke: SAFFRON,
        w: 1.3,
        ghost: 0.25,
        flow: 0.85,
        marker: 'a',
        dots: travelling ? [{ dur: '1.8s', begin: `${-0.5 * (i / 2)}s`, r: 2.8 }] : undefined,
      },
      { d: `M${x},${DESK_BOTTOM} L${x},${BUS_Y}`, stroke: SAFFRON, w: 1.2, ghost: 0.22, flow: 0.76 },
    ];
  });
  return [
    { d: 'M460,66 C460,97.2 600,86.8 600,118', stroke: RULE, w: 1.5, ghost: 0.28, flow: 0.95, marker: 'r', dots: [{ dur: '2s', r: 3 }] },
    { d: 'M820,66 C820,97.2 680,86.8 680,118', stroke: TERRA, w: 1.5, ghost: 0.28, flow: 0.95, marker: 'h' },
    { d: 'M135,222 C135,285 40,285 40,348', stroke: RULE, w: 1.5, ghost: 0.28, flow: 0.95, marker: 'r' },
    ...fans,
    { d: `M85,${BUS_Y} L1195,${BUS_Y}`, stroke: SAFFRON, w: 2, ghost: 0.35 },
    { d: `M1195,${BUS_Y} L140,${BUS_Y}`, stroke: SAFFRON, w: 2, ghost: 0, flow: 1, dots: [{ dur: '3.2s', r: 3 }, { dur: '3.2s', begin: '-1.6s', r: 3 }] },
    { d: `M140,${BUS_Y} L140,${PIPE_TOP - 2}`, stroke: SAFFRON, w: 1.6, ghost: 0.28, flow: 0.95, marker: 'a' },
    { d: `M260,${PIPE_MID} L303,${PIPE_MID}`, stroke: SAFFRON, w: 1.6, ghost: 0.28, flow: 0.95, marker: 'a' },
    { d: `M545,${PIPE_MID} L588,${PIPE_MID}`, stroke: RULE, w: 1.6, ghost: 0.28, flow: 0.95, marker: 'r' },
    { d: `M800,${PIPE_MID} L843,${PIPE_MID}`, stroke: RULE, w: 1.6, ghost: 0.28, flow: 0.95, marker: 'r' },
    { d: `M1045,${PIPE_MID} L1088,${PIPE_MID}`, stroke: TERRA, w: 1.6, ghost: 0.28, flow: 0.95, marker: 'h' },
    { d: `M425,${PIPE_BOTTOM} C425,${PIPE_BOTTOM + 60} 150,${PIPE_BOTTOM + 60} 150,${PIPE_BOTTOM + 4}`, stroke: RULE, w: 1.6, ghost: 1, staticDash: '5 5', marker: 'r', dots: [{ dur: '2.2s', r: 3 }] },
  ];
}

function VLine({ kind }: { kind: Kind }) {
  return <div className={`k-vline k-vline-${kind}`} aria-hidden="true" />;
}

function SellChart({ t }: { t: Copy }) {
  return (
    <figure className="k-sell">
      <figcaption id="sell-title" className="k-ctitle">{t.traceChartTitle}</figcaption>
      <svg viewBox="0 0 270 170" width="100%" height="170" role="img" aria-labelledby="sell-title sell-note">
        {t.traceSell.map((row, i) => {
          const bar = BAR_H[i];
          if (!bar) return null;
          const x = 14 + i * 36;
          const stopH = bar.stopH ?? 0;
          const otherY = 150 - bar.otherH - stopH;
          const cx = x + 13;
          const day = row.day.split(' ')[0];
          return (
            <g key={row.day}>
              {stopH > 0 && <rect x={x} y={otherY + bar.otherH} width="26" height={stopH} fill="#C2552B" rx="2" />}
              <rect x={x} y={otherY} width="26" height={bar.otherH} fill="#8a8178" rx="2" />
              {row.orders !== '0' && (
                <text x={cx} y={otherY + bar.otherH + 14} textAnchor="middle" fill="#F2E9D8" fontSize="10" fontFamily="IBM Plex Mono">{row.orders}</text>
              )}
              <text x={cx} y={otherY - 5} textAnchor="middle" fill="rgba(242,233,216,.6)" fontSize="9.5" fontFamily="IBM Plex Mono">{row.sold.replace('$', '').replace('K', '')}</text>
              <text x={cx} y="164" textAnchor="middle" fill="rgba(242,233,216,.45)" fontSize="9.5" fontFamily="IBM Plex Mono">{day}</text>
            </g>
          );
        })}
      </svg>
      <p id="sell-note" className="k-tnote">{t.traceChartNote}</p>
      <div className="k-sr-fixed"><table>
        <caption>Dollars sold per day, 8–14 November 2026, and how many of the sales were stop-loss orders.</caption>
        <thead>
          <tr><th>Day</th><th>Sold</th><th>Stop-loss orders</th></tr>
        </thead>
        <tbody>
          {t.traceSell.map((row) => (
            <tr key={row.day}><td>{row.day}</td><td>{row.sold}</td><td>{row.orders}</td></tr>
          ))}
        </tbody>
      </table></div>
    </figure>
  );
}

function Step({ n, title, paper, children }: { n: string; title: string; paper?: boolean; children: ReactNode }) {
  return (
    <div className={`k-tstep${paper ? ' k-paper' : ''}`}>
      <div className="k-tn"><span>{n}</span>{title}</div>
      <div className="k-tbody">{children}</div>
    </div>
  );
}

export function HowKirkeWorks({ t }: { t: Copy }) {
  const key = [
    { kind: 'a' as const, label: t.legendAgentThe },
    { kind: 'r' as const, label: t.legendRuleA },
    { kind: 'h' as const, label: t.legendPerson },
  ];
  const pipe: { kind: Kind; left: number; width: number; kicker: string; title: string; body: string; sections?: readonly string[]; url?: string }[] = [
    { kind: 'a', left: 0, width: 260, kicker: t.kindAgent, title: t.writersTitle, body: t.writersBody, sections: t.writerSections },
    { kind: 'r', left: 305, width: 240, kicker: t.kindRule, title: t.factTitle, body: t.factBody },
    { kind: 'r', left: 590, width: 210, kicker: t.kindRule, title: t.issueTitle, body: t.issueBody },
    { kind: 'h', left: 845, width: 200, kicker: t.kindPerson, title: t.yesTitle, body: t.yesBody },
    { kind: 'r', left: 1090, width: 190, kicker: t.kindRule, title: t.pubTitle, body: t.pubBody, url: t.pubUrl },
  ];
  return (
    <main className="k-orch">
      <div className="k-orch-hero">
        <div className="k-orch-wrap">
          <div className="k-orch-head">
            <div>
              <p className="k-eyebrow">{t.flowEyebrow}</p>
              <h1>{t.flowTitleBefore}<em>{t.flowTitleEm}</em></h1>
            </div>
            <div>
              <p className="k-lede">{t.flowLede}</p>
              <div className="k-lbox"><Key items={key} /></div>
            </div>
          </div>

          <div className="k-orch-canvas k-dots">
            <div className="k-cbar">
              <p className="k-eyebrow">{t.orchEyebrow}</p>
              <p className="k-live"><i className="k-live-dot" aria-hidden="true" />{t.orchLive}</p>
            </div>

            <div className="k-orch-desk">
              <div className="k-board-fit">
                <div className="k-board-slot" style={boardStyle(1280, GRAPH_H)}>
                  <div className="k-board k-board-plain">
                    <Wires id="orch" wires={orchWires()} width={1280} height={GRAPH_H}>
                      {DESK_X.map((x) => <circle key={x} cx={x} cy={BUS_Y} r="3" fill={SAFFRON} />)}
                    </Wires>

                    <div className="k-node k-n-r k-trig" style={pos(330, 0, 260, 66)}>
                      <Dot kind="r" />
                      <span><span className="k-tag">{t.trigSchedule}</span><b>{t.everySunday}</b><small>{t.everySundayNote}</small></span>
                    </div>
                    <div className="k-node k-n-h k-trig" style={pos(690, 0, 260, 66)}>
                      <Dot kind="h" />
                      <span><span className="k-tag">{t.trigPerson}</span><b>{t.trigQuestion}</b><small>{t.trigQuestionNote}</small></span>
                    </div>
                    <div className="k-node k-n-r k-side" style={pos(0, 138, 270, 84)}>
                      <div className="k-tag">{t.inputKicker}</div>
                      <b>{t.inputTitle}</b>
                      <small>{t.inputNote}</small>
                    </div>
                    <div className="k-node k-side k-dashed" style={pos(1010, 132, 270, 100)}>
                      <div className="k-tag">{t.statKicker}</div>
                      <div className="k-stats">
                        {t.issueStats.map((stat) => (
                          <div key={stat.label}><b>{stat.n}</b><small>{stat.label}</small></div>
                        ))}
                      </div>
                    </div>
                    <div className="k-node k-n-a k-orch-ed" style={pos(420, 120, 440, 150)}>
                      <img src="/brand/kirke.svg" alt="" width={84} height={84} />
                      <div>
                        <div className="k-tag k-tag-saf">{t.editorRole}</div>
                        <span className="k-name">{t.editorName}</span>
                        <div className="k-chips k-chips-orch">{t.editorVerbs.map((verb) => <span key={verb}>{verb}</span>)}</div>
                      </div>
                    </div>
                    <div className="k-par" style={pos(560, 296)}>{t.desksLabel}</div>
                    <ul className="k-flat">
                      {t.orchDesks.map((desk, i) => (
                        <li key={desk.title} className="k-node k-n-a k-dcard" style={pos(i * 185, DESK_TOP, 170, DESK_H)}>
                          <div className="k-dh"><Dot kind="a" /><b>{desk.title}</b></div>
                          <div className="k-fl"><span className="k-tag">{t.goalLabel}</span><p>{desk.goal}</p></div>
                          <div className="k-fl"><span className="k-tag">{t.sourcesLabel}</span><p className="k-src">{desk.sources}</p></div>
                          <div className="k-out">
                            <span className="k-tag">
                              {t.returnsLabel}{' '}
                              <em className={desk.badge === 'format' ? 'k-badge k-badge-format' : 'k-badge'}>{desk.badge === 'format' ? 'format' : desk.badge}</em>
                            </span>
                            <p>{desk.returns}</p>
                            <small>{t.returnsMeta}</small>
                          </div>
                        </li>
                      ))}
                    </ul>
                    <div className="k-bus" style={pos(520, BUS_Y - 12)}>{t.findingsBus}</div>
                    {pipe.map((card) => (
                      <div key={card.title} className={`k-node k-n-${card.kind} k-pcard`} style={pos(card.left, PIPE_TOP, card.width, PIPE_H)}>
                        <span className={`k-kind k-kind-${card.kind}`}>{card.kicker}</span>
                        <div className="k-dh"><Dot kind={card.kind} /><b>{card.title}</b></div>
                        {card.url && <p className="k-pub-url">{card.url}</p>}
                        <p>{card.body}</p>
                        {card.sections && <div className="k-secs">{card.sections.map((section) => <span key={section}>{section}</span>)}</div>}
                      </div>
                    ))}
                    <div className="k-pass" style={pos(550, PIPE_TOP + 64)}>{t.passCheck}</div>
                    <div className="k-ret" style={pos(205, PIPE_BOTTOM + 36)}>{t.sentBack}</div>
                  </div>
                </div>
              </div>
            </div>

            <div className="k-orch-mob">
              <p className="k-sr">
                {t.statKicker}: {t.issueStats.map((stat) => `${stat.n} ${stat.label}`).join(', ')}. {t.inputTitle}: {t.inputNote}.
              </p>
              <div className="k-mrow">
                <div className="k-mn k-mn-r"><Dot kind="r" /><span><b>{t.everySunday}</b><small>{t.everySundayShort}</small></span></div>
                <div className="k-mn k-mn-h"><Dot kind="h" /><span><b>{t.trigQuestion}</b><small>{t.trigQuestionNote}</small></span></div>
              </div>
              <VLine kind="a" />
              <div className="k-mn k-mn-a k-med">
                <img src="/brand/kirke.svg" alt="" width={56} height={56} />
                <div>
                  <span className="k-tag k-tag-saf">{t.editorRole}</span>
                  <b className="k-name">{t.editorName}</b>
                  <small>{t.editorMobileVerbs}</small>
                </div>
              </div>
              <VLine kind="a" />
              <div className="k-mpar">{t.desksLabel}</div>
              <VLine kind="a" />
              <div className="k-mdesks-col">
                {t.orchDesks.map((desk) => (
                  <div key={desk.title} className="k-mdc">
                    <div className="k-dh"><Dot kind="a" /><b>{desk.title}</b></div>
                    <p>{desk.goal}</p>
                    <p className="k-src">{desk.sources}</p>
                    <div className="k-mo">
                      → {desk.returns}
                      {desk.badge === 'Issue 1' && <em className="k-badge">{desk.badge}</em>}
                    </div>
                  </div>
                ))}
              </div>
              <VLine kind="a" />
              <div className="k-mpar k-mbus">{t.findingsBus}</div>
              <VLine kind="a" />
              <div className="k-mn k-mn-a"><Dot kind="a" /><span><b>{t.writersTitle}</b><small>{t.writersMobile}</small></span></div>
              <VLine kind="a" />
              <div className="k-mn k-mn-r"><Dot kind="r" /><span><b>{t.factTitle}</b><small>{t.factMobile}</small></span></div>
              <p className="k-mret">{t.sentBackMobile}</p>
              <VLine kind="r" />
              <div className="k-mpar k-mpass">{t.passCheck}</div>
              <VLine kind="r" />
              <div className="k-mn k-mn-r"><Dot kind="r" /><span><b>{t.issueTitle}</b><small>{t.issueMobile}</small></span></div>
              <VLine kind="r" />
              <div className="k-mn k-mn-h"><Dot kind="h" /><span><b>{t.yesTitle}</b><small>{t.yesMobile}</small></span></div>
              <VLine kind="h" />
              <div className="k-mn k-mn-r"><Dot kind="r" /><span><b>{t.pubTitle}</b><small>{t.pubUrl}</small></span></div>
            </div>

            <div className="k-orch-foot">
              <span>{t.promises.map((promise) => promise.title).join(' · ')}</span>
              <span>{t.disclaimer}</span>
            </div>
            <ul className="k-sr">
              {t.promises.map((promise) => <li key={promise.title}>{promise.title}. {promise.text}</li>)}
            </ul>
          </div>
        </div>
      </div>

      <div className="k-trace-sec">
        <div className="k-orch-wrap">
          <div className="k-trace-head">
            <div>
              <p className="k-eyebrow">{t.traceEyebrow}</p>
              <h2>{t.traceTitle}</h2>
            </div>
            <p>{t.traceLede}<a href={ISSUE_HREF}>kirkeai.org/weekly/1</a>.</p>
          </div>
          <div className="k-trace">
            <Step n="01" title={t.traceStep1}>
              <dl className="k-kvs">
                {t.traceFinding.map((row) => (
                  <div key={row.k} className="k-kv"><dt>{row.k}</dt><dd>{row.v}</dd></div>
                ))}
              </dl>
            </Step>
            <div className="k-tarrow" aria-hidden="true">→</div>
            <Step n="02" title={t.traceStep2}>
              <p className="k-calc">{t.traceCalc}<b>{t.traceCalcResult}</b></p>
              <ul className="k-checks">
                {t.traceChecks.map((check) => <li key={check}>✓ {check}</li>)}
              </ul>
              <p className="k-tnote">{t.traceCheckNote}</p>
            </Step>
            <div className="k-tarrow" aria-hidden="true">→</div>
            <Step n="03" title={t.traceStep3}>
              <SellChart t={t} />
            </Step>
            <div className="k-tarrow" aria-hidden="true">→</div>
            <Step n="04" title={t.traceStep4} paper>
              <div className="k-ptag">{t.traceLetterKicker}</div>
              <h3>{t.letterTitle}</h3>
              <p className="k-pq">{t.traceLetterBody}<sup><a href={`${ISSUE_HREF}#s1`}>1</a></sup>.</p>
              <div className="k-pok"><Dot kind="h" /><span>{t.traceYes} · <a href={ISSUE_HREF}>kirkeai.org/weekly/1</a></span></div>
            </Step>
          </div>
          <p className="k-disc">{t.disclaimer}</p>
        </div>
      </div>
    </main>
  );
}
