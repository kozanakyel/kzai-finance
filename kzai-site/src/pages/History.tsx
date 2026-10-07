import { ArrowRight, Check, FileText } from 'lucide-react'
import { PageHeader } from '../components/layout/PageHeader'
import { Section } from '../components/layout/Section'
import { Badge } from '../components/ui/Badge'
import { LinkButton, RouteButton } from '../components/ui/Button'
import { Reveal } from '../components/ui/Reveal'
import { AUDIT_TO_CROWD, TIMELINE } from '../data/history'
import { PAPERS } from '../data/paper'
import { APPARATUS, CAUSES, FINDINGS, HIT_RATES, REMOVED } from '../data/science'
import { TRACK_RECORD } from '../data/trackRecord'

export function History() {
  return (
    <>
      <PageHeader
        eyebrow="History"
        title="The failure is why the crowd exists"
        lede="The first version of this system — six archetype agents and a weighted vote — ran from July to August 2026, was scored against realized closes, and lost to doing nothing. A second window reproduced the failure in a new shape. The ledgered crowd that replaced it followed its rules so exactly that a rule table reproduced every decision it made. The crowd that runs today was designed from those audits. This page is the results, the diagnoses and both papers, numbers first, denominators attached."
      />

      <Section
        eyebrow="In time"
        title="Two windows, one reset, two rebuilds"
        lede="Every stored verdict from both windows stays in the database and remains scoreable. Nothing was deleted from the record; the code that produced it lives in git history."
      >
        <ol className="relative ml-2 border-l border-line/60 pl-8 sm:ml-4">
          {TIMELINE.map((e, i) => (
            <Reveal key={e.id} delay={i * 0.05}>
              <li className="relative pb-10 last:pb-0">
                <span
                  aria-hidden
                  className={`absolute -left-[38.5px] top-1.5 size-2.5 rounded-full ${
                    e.id === 'plan-015' || e.id === 'plan-019' ? 'bg-bullish ring-4 ring-bullish/20' : 'bg-ink-faint'
                  }`}
                />
                <div className="panel p-6">
                  <span className="num text-xs uppercase tracking-[0.16em] text-signature">{e.date}</span>
                  <h3 className="mt-2 text-lg font-semibold text-ink">{e.title}</h3>
                  <p className="mt-2 max-w-2xl text-sm leading-relaxed text-ink-dim">{e.body}</p>
                </div>
              </li>
            </Reveal>
          ))}
        </ol>
      </Section>

      <Section
        id="papers"
        eyebrow="The papers"
        title="Read the post-mortems"
        lede="One paper for each system that failed its audit, newest first — each with its methodology, figures and the tables behind every number. The sections below take the first paper apart; the second is summarised here and in the timeline."
      >
        <div className="space-y-6">
          {PAPERS.map((paper, i) => (
            <Reveal key={paper.id} delay={i * 0.06}>
              <article className="panel border border-signature/40 p-6 sm:p-8">
                <div className="flex flex-wrap items-center gap-3">
                  <Badge tone="signature">{paper.system}</Badge>
                  <Badge>{paper.version}</Badge>
                  <span className="num text-xs uppercase tracking-wider text-ink-faint">
                    published {paper.publishedOn} · window {paper.window}
                  </span>
                </div>
                <h3 className="mt-4 max-w-3xl text-xl font-semibold leading-snug text-ink sm:text-2xl">{paper.title}</h3>
                <p className="num mt-3 text-sm text-ink-dim">
                  {paper.author} · {paper.affiliation}
                </p>
                <p className="mt-4 max-w-3xl text-sm leading-relaxed text-ink-dim">{paper.summary}</p>
                <dl className="mt-6 grid gap-4 border-t border-line/60 pt-5 sm:grid-cols-3">
                  {paper.headline.map((h) => (
                    <div key={h.stat}>
                      <dt className="num text-2xl font-bold text-ink">{h.stat}</dt>
                      <dd className="mt-1 text-xs leading-relaxed text-ink-faint">{h.label}</dd>
                    </div>
                  ))}
                </dl>
                <div className="mt-6 flex flex-wrap items-center gap-3">
                  <LinkButton href={paper.pdfUrl} target="_blank" rel="noopener noreferrer">
                    <FileText size={15} />
                    Read the {paper.id} paper · PDF
                  </LinkButton>
                </div>
              </article>
            </Reveal>
          ))}
        </div>
      </Section>

      <Section
        eyebrow="v1 · The measured result"
        title="Worse than doing nothing"
        lede="Over the 31-run window the market was dead flat — 19 of 32 days closed inside the ±1% scoring band, so 'say NEUTRAL every day' scored 56.7%. Any claim of skill had to clear that bar. The simulation finished last."
      >
        <Reveal>
          <div className="panel overflow-x-auto">
            <table className="w-full min-w-[560px] text-left text-sm">
              <thead>
                <tr className="border-b border-line text-ink-faint">
                  <th className="num px-5 py-3.5 text-xs font-medium uppercase tracking-wider">Predictor</th>
                  <th className="num px-5 py-3.5 text-xs font-medium uppercase tracking-wider">Hit rate @ 1 day</th>
                  <th className="num px-5 py-3.5 text-xs font-medium uppercase tracking-wider">Note</th>
                </tr>
              </thead>
              <tbody>
                {HIT_RATES.map((row) => (
                  <tr key={row.predictor} className={`border-b border-line/50 last:border-0 ${row.isSimulation ? 'bg-panel-2/60' : ''}`}>
                    <td className="px-5 py-4 font-medium text-ink">{row.predictor}</td>
                    <td className={`num px-5 py-4 font-bold ${row.isSimulation ? 'text-bearish' : 'text-ink-dim'}`}>{row.atOneDay}</td>
                    <td className="px-5 py-4 leading-relaxed text-ink-dim">{row.note}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="num mt-3 text-xs text-ink-faint">
            Short-term bias at the 1-day horizon, all prompt versions pooled, ±1% band. At 7 days the simulation
            scored 16.7% (4/24) against a best baseline of 37.5%. History: the v1 window, {TRACK_RECORD.liveSince}{' '}
            is when the live crowd record began with population btc-v1.
          </p>
        </Reveal>

        <div className="mt-10 grid gap-5 sm:grid-cols-2">
          {FINDINGS.map((f, i) => (
            <Reveal key={f.id} delay={i * 0.06} className="h-full">
              <article className="panel h-full p-6">
                <p className="num text-3xl font-bold text-ink">{f.stat}</p>
                <p className="num mt-1 text-xs uppercase tracking-wider text-ink-faint">{f.label}</p>
                <p className="mt-4 text-sm leading-relaxed text-ink-dim">{f.plain}</p>
              </article>
            </Reveal>
          ))}
        </div>
      </Section>

      <Section
        eyebrow="v1 · The diagnosis"
        title="Why it failed — structurally, not statistically"
        lede="Small-sample caveats are real: n=30, one regime, one asset. What survives them is a pattern with a mechanism. Three causes, in order of weight."
      >
        <div className="grid gap-5 lg:grid-cols-3">
          {CAUSES.map((c, i) => (
            <Reveal key={c.id} delay={i * 0.08} className="h-full">
              <article className="panel relative h-full overflow-hidden p-6">
                <span aria-hidden className="num pointer-events-none absolute -right-2 -top-4 text-7xl font-bold text-ink/5">
                  {i + 1}
                </span>
                <h3 className="text-lg font-semibold leading-snug text-ink">{c.title}</h3>
                <p className="mt-3 text-sm leading-relaxed text-ink-dim">{c.plain}</p>
              </article>
            </Reveal>
          ))}
        </div>
      </Section>

      <Section
        eyebrow="v1 · The reset"
        title="What was removed on 2026-08-15"
        lede="Core = the simulation, nothing else. These were live, shipped components — deleted because a measured audit showed they carried no information, not because they were unfinished. Saying that out loud is the point: the removal is the story."
      >
        <div className="space-y-4">
          {REMOVED.map((r, i) => (
            <Reveal key={r.id} delay={i * 0.05}>
              <article className="panel flex flex-col gap-2 p-5 sm:flex-row sm:items-baseline sm:gap-6">
                <h3 className="num shrink-0 text-sm font-bold text-ink sm:w-64">{r.name}</h3>
                <p className="text-sm leading-relaxed text-ink-dim">{r.verdict}</p>
              </article>
            </Reveal>
          ))}
        </div>
      </Section>

      <Section eyebrow="What actually worked" title="The measurement apparatus" lede={APPARATUS.lede}>
        <Reveal>
          <div className="panel border border-signature/40 p-6 sm:p-8">
            <ul className="space-y-3">
              {APPARATUS.points.map((point) => (
                <li key={point} className="flex items-start gap-2.5 text-sm leading-relaxed text-ink-dim">
                  <span className="mt-1.5 inline-block size-1.5 shrink-0 rounded-full bg-signature" />
                  {point}
                </li>
              ))}
            </ul>
            <p className="mt-6 border-t border-line/60 pt-5 text-sm leading-relaxed text-ink">{APPARATUS.closing}</p>
          </div>
        </Reveal>
      </Section>

      <Section
        id="next"
        eyebrow="What the audit pointed to, and what shipped"
        title="Five priorities, four shipped"
        lede="The post-mortem ended with five ordered development priorities. They were the crowd's design brief. Four of them are how the crowd works today; the fifth is still open, and says so."
      >
        <div className="space-y-4">
          {AUDIT_TO_CROWD.map((m, i) => (
            <Reveal key={m.id} delay={i * 0.05}>
              <article className="panel p-6">
                <div className="flex flex-wrap items-center gap-3">
                  <span className="num text-xs uppercase tracking-[0.16em] text-signature">{m.priority}</span>
                  <Badge tone={m.status === 'shipped' ? 'bullish' : 'warn'}>{m.status === 'shipped' ? 'shipped' : 'open'}</Badge>
                </div>
                <p className="mt-3 max-w-3xl text-sm leading-relaxed text-ink-dim">{m.pointedTo}</p>
                <p className="mt-3 flex max-w-3xl items-start gap-2.5 border border-line bg-panel-2 px-4 py-3 text-sm leading-relaxed text-ink">
                  <Check size={15} className={`mt-0.5 shrink-0 ${m.status === 'shipped' ? 'text-bullish' : 'text-warn'}`} aria-hidden />
                  {m.shipped}
                </p>
              </article>
            </Reveal>
          ))}
        </div>

        <Reveal delay={0.15}>
          <div className="mt-12 flex flex-wrap items-center gap-3">
            <RouteButton to="/today" variant="ghost">
              What the crowd did today
              <ArrowRight size={15} />
            </RouteButton>
            <RouteButton to="/record" variant="ghost">
              How it scores so far
              <ArrowRight size={15} />
            </RouteButton>
            <RouteButton to="/technology" variant="ghost">
              What the crowd is made of
              <ArrowRight size={15} />
            </RouteButton>
          </div>
        </Reveal>
      </Section>
    </>
  )
}
