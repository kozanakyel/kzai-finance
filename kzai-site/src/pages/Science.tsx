import { ArrowRight, ExternalLink, FileText } from 'lucide-react'
import { PageHeader } from '../components/layout/PageHeader'
import { Section } from '../components/layout/Section'
import { Badge } from '../components/ui/Badge'
import { LinkButton, RouteButton } from '../components/ui/Button'
import { Reveal } from '../components/ui/Reveal'
import { PAPER, PAPER_NUMBERS } from '../data/paper'
import { APPARATUS, CAUSES, FINDINGS, HIT_RATES, REMOVED } from '../data/science'

export function Science() {
  return (
    <>
      <PageHeader
        eyebrow="Science"
        title="An honest negative result"
        lede="The mission is realism, not prediction: make a simulated crowd behave measurably like a real one, and publish the scoring either way. The first observation window (2026-07-13 → 2026-08-13, 31 runs) is now scored, and the result is unambiguously negative. This page is the result, the diagnosis, and the paper — numbers first, denominators attached."
      />

      <Section
        eyebrow="The paper"
        title="Read the v1 post-mortem"
        lede="Everything on this page, with methodology, figures and the raw audit tables behind it."
      >
        <Reveal>
          <article className="panel rounded-xl border border-signature/40 p-6 sm:p-8">
            <div className="flex flex-wrap items-center gap-3">
              <Badge tone="signature">{PAPER.version}</Badge>
              <span className="num text-xs uppercase tracking-wider text-ink-faint">
                published {PAPER.publishedOn} · window {PAPER.window}
              </span>
            </div>
            <h3 className="mt-4 max-w-3xl text-xl font-semibold leading-snug text-ink sm:text-2xl">
              {PAPER.title}
            </h3>
            <p className="num mt-3 text-sm text-ink-dim">
              {PAPER.author} · {PAPER.affiliation}
            </p>
            <p className="mt-4 max-w-3xl text-sm leading-relaxed text-ink-dim">
              Six capital-weighted LLM investor archetypes, an adversarial
              market maker and a game theorist, reasoning daily over a curated
              six-source newspaper — audited against realized closes after 31
              runs. Directional accuracy {PAPER_NUMBERS.hitRate} at one day
              against {PAPER_NUMBERS.neutralBaseline} for an always-NEUTRAL
              baseline, {PAPER_NUMBERS.correlations} signal correlations
              significant, confidence anti-calibrated. The paper argues the
              honestly instrumented negative result is the actual
              contribution: the apparatus that falsified the product&rsquo;s
              central claim is the only component that unambiguously worked.
            </p>
            <div className="mt-6 flex flex-wrap items-center gap-3">
              <LinkButton
                href={PAPER.pdfPath}
                target="_blank"
                rel="noopener noreferrer"
              >
                <FileText size={15} />
                Read the paper · PDF
              </LinkButton>
              <LinkButton
                href={PAPER.githubUrl}
                target="_blank"
                rel="noopener noreferrer"
                variant="ghost"
              >
                <ExternalLink size={15} />
                View on GitHub
              </LinkButton>
            </div>
          </article>
        </Reveal>
      </Section>

      <Section
        eyebrow="The measured result"
        title="Worse than doing nothing"
        lede="Over the 31-run window the market was dead flat — 19 of 32 days closed inside the ±1% scoring band, so 'say NEUTRAL every day' scored 56.7%. Any claim of skill had to clear that bar. The simulation finished last."
      >
        <Reveal>
          <div className="panel overflow-x-auto rounded-xl">
            <table className="w-full min-w-[560px] text-left text-sm">
              <thead>
                <tr className="border-b border-line text-ink-faint">
                  <th className="num px-5 py-3.5 text-xs font-medium uppercase tracking-wider">
                    Predictor
                  </th>
                  <th className="num px-5 py-3.5 text-xs font-medium uppercase tracking-wider">
                    Hit rate @ 1 day
                  </th>
                  <th className="num px-5 py-3.5 text-xs font-medium uppercase tracking-wider">
                    Note
                  </th>
                </tr>
              </thead>
              <tbody>
                {HIT_RATES.map((row) => (
                  <tr
                    key={row.predictor}
                    className={`border-b border-line/50 last:border-0 ${
                      row.isSimulation ? 'bg-panel-2/60' : ''
                    }`}
                  >
                    <td className="px-5 py-4 font-medium text-ink">
                      {row.predictor}
                    </td>
                    <td
                      className={`num px-5 py-4 font-bold ${
                        row.isSimulation ? 'text-bearish' : 'text-ink-dim'
                      }`}
                    >
                      {row.atOneDay}
                    </td>
                    <td className="px-5 py-4 leading-relaxed text-ink-dim">
                      {row.note}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="num mt-3 text-xs text-ink-faint">
            Short-term bias at the 1-day horizon, all prompt versions pooled,
            ±1% band. At 7 days the simulation scored 16.7% (4/24) against a
            best baseline of 37.5%.
          </p>
        </Reveal>

        <div className="mt-10 grid gap-5 sm:grid-cols-2">
          {FINDINGS.map((f, i) => (
            <Reveal key={f.id} delay={i * 0.06} className="h-full">
              <article className="panel h-full rounded-xl p-6">
                <p className="num text-3xl font-bold text-ink">{f.stat}</p>
                <p className="num mt-1 text-xs uppercase tracking-wider text-ink-faint">
                  {f.label}
                </p>
                <p className="mt-4 text-sm leading-relaxed text-ink-dim">
                  {f.plain}
                </p>
              </article>
            </Reveal>
          ))}
        </div>
      </Section>

      <Section
        eyebrow="The diagnosis"
        title="Why it failed — structurally, not statistically"
        lede="Small-sample caveats are real: n=30, one regime, one asset. What survives them is a pattern with a mechanism. Three causes, in order of weight."
      >
        <div className="grid gap-5 lg:grid-cols-3">
          {CAUSES.map((c, i) => (
            <Reveal key={c.id} delay={i * 0.08} className="h-full">
              <article className="panel relative h-full overflow-hidden rounded-xl p-6">
                <span
                  aria-hidden
                  className="num pointer-events-none absolute -right-2 -top-4 text-7xl font-bold text-ink/5"
                >
                  {i + 1}
                </span>
                <h3 className="text-lg font-semibold leading-snug text-ink">
                  {c.title}
                </h3>
                <p className="mt-3 text-sm leading-relaxed text-ink-dim">
                  {c.plain}
                </p>
              </article>
            </Reveal>
          ))}
        </div>
      </Section>

      <Section
        eyebrow="The reset"
        title="What was removed on 2026-08-15"
        lede="Core = the simulation, nothing else. These were live, shipped components — deleted because a measured audit showed they carried no information, not because they were unfinished. Saying that out loud is the point: the removal is the story."
      >
        <div className="space-y-4">
          {REMOVED.map((r, i) => (
            <Reveal key={r.id} delay={i * 0.05}>
              <article className="panel flex flex-col gap-2 rounded-xl p-5 sm:flex-row sm:items-baseline sm:gap-6">
                <h3 className="num shrink-0 text-sm font-bold text-ink sm:w-64">
                  {r.name}
                </h3>
                <p className="text-sm leading-relaxed text-ink-dim">
                  {r.verdict}
                </p>
              </article>
            </Reveal>
          ))}
        </div>
      </Section>

      <Section
        eyebrow="What actually worked"
        title="The measurement apparatus"
        lede={APPARATUS.lede}
      >
        <Reveal>
          <div className="panel rounded-xl border border-signature/40 p-6 sm:p-8">
            <ul className="space-y-3">
              {APPARATUS.points.map((point) => (
                <li
                  key={point}
                  className="flex items-start gap-2.5 text-sm leading-relaxed text-ink-dim"
                >
                  <span className="mt-1.5 inline-block size-1.5 shrink-0 rounded-full bg-signature" />
                  {point}
                </li>
              ))}
            </ul>
            <p className="mt-6 border-t border-line/60 pt-5 text-sm leading-relaxed text-ink">
              {APPARATUS.closing}
            </p>
          </div>
        </Reveal>

        <Reveal delay={0.15}>
          <div className="mt-12 flex flex-wrap items-center gap-3">
            <RouteButton to="/roadmap" variant="ghost">
              What the audit pointed to next
              <ArrowRight size={15} />
            </RouteButton>
            <RouteButton to="/technology" variant="ghost">
              What the simulation core is now
              <ArrowRight size={15} />
            </RouteButton>
          </div>
        </Reveal>
      </Section>
    </>
  )
}
