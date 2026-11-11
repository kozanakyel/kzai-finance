import { useState } from 'react'
import { ArrowRight, Check, ChevronDown, FileText } from 'lucide-react'
import { Container } from '../components/layout/Container'
import { PageHeader } from '../components/layout/PageHeader'
import { Section } from '../components/layout/Section'
import { Badge } from '../components/ui/Badge'
import { LinkButton, RouteButton } from '../components/ui/Button'
import { Reveal } from '../components/ui/Reveal'
import { AUDIT_TO_CROWD, TIMELINE } from '../data/history'
import { PAPERS, PAPER_NUMBERS } from '../data/paper'
import { APPARATUS, CAUSES, FINDINGS, HIT_RATES, REMOVED } from '../data/science'
import { TRACK_RECORD } from '../data/trackRecord'
import { useApi } from '../hooks/useApi'
import { usePageMeta } from '../hooks/usePageMeta'
import { CallLegend, CallStrip, cardFor } from '../components/ui/CallStrip'
import type { CrowdScorecard, Scorecard } from '../lib/api'
import { SYMBOL } from '../lib/api'

/** Every version of the crowd, oldest first. The first ran before wallets
 *  existed and is scored from its paper; the rest are read from the record
 *  as it stands today, one population each. */
const VERSIONS = [
  {
    id: 'six-agents',
    population: null,
    dates: '13 Jul → 13 Aug',
    name: 'Six agents and a vote',
    what: 'Six archetype agents, a market maker and a game theorist, one weighted vote a day.',
    lesson: 'Language-model agents always have an opinion, and the vote had no way to say “nothing to see”.',
    paper: 'v1',
  },
  {
    id: 'crowd-v1',
    population: 'crowd-v1',
    dates: '17 Sep → 3 Oct',
    name: 'The checklist crowd',
    what: 'Thirty-six people with wallets, one order a day each, a verdict from dollar flow.',
    lesson: 'The models were running a checklist, not deciding: the prompts’ own rule table reproduced 611 of 611 decisions.',
    paper: 'v2',
  },
  {
    id: 'crowd-v2',
    population: 'crowd-v2',
    dates: '4 Oct → 8 Nov',
    name: 'The persona agents',
    what: 'Persona agents in 21 sub-types, two rounds of talk a day, rules that fire in code, read-only tools.',
    lesson: 'People now decided for themselves, but still read as cards, and their follows never changed.',
    paper: 'v3',
  },
  {
    id: 'crowd-v3',
    population: 'crowd-v3',
    dates: '4 Oct → today',
    name: 'The written lives',
    what: 'Thirty-eight people with written life histories, layered memory and follows that can change.',
    lesson: 'Running now. Its record, day by day, is on the Record page.',
    paper: 'v3',
    live: true,
  },
] as const

function pct(v: number): string {
  return `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(2)}%`
}

/** A short window in a strongly rising (or falling) market makes calls in
 *  that direction easy; say so on the card rather than let the count shine. */
function windowCaveat(c: CrowdScorecard): string | null {
  const hold = c.money.hold_pct
  const d = c.directional
  if (hold === null || Math.abs(hold) < 5 || d.n >= 10) return null
  const rising = hold > 0
  const easy = rising ? d.bullish : d.bearish
  const hard = rising ? d.bearish : d.bullish
  const moved = c.days.filter((x) => (rising ? x.next_move_pct > 0 : x.next_move_pct < 0)).length
  return (
    `Read with care: only ${d.n} calls, in a ${rising ? 'rising' : 'falling'} market. Bitcoin ${rising ? 'gained' : 'lost'} about ${Math.abs(hold).toFixed(0)}% ` +
    `over these days and closed ${rising ? 'higher' : 'lower'} on ${moved} of ${c.days_scored}, so the “${rising ? 'up' : 'down'}” calls went ${easy.hits} of ${easy.n}; ` +
    `the “${rising ? 'down' : 'up'}” calls went ${hard.hits} of ${hard.n}.`
  )
}

function Calls({ c, live }: { c: CrowdScorecard; live: boolean }) {
  const d = c.directional
  const sub = live ? 'text-paper-dim' : 'text-ink-faint'
  const caveat = windowCaveat(c)
  return (
    <>
      <div className="flex flex-col gap-1.5">
        <span className={`num text-[10.5px] uppercase tracking-[0.06em] ${sub}`}>when it picked a side</span>
        {d.n === 0 ? (
          <span className={`text-sm ${sub}`}>no calls yet</span>
        ) : (
          <>
            <div className="flex flex-wrap items-baseline gap-x-2.5">
              <span className="font-display text-[44px] font-semibold leading-[0.95]">
                {d.hits}
                <span className={`text-[24px] ${sub}`}> of {d.n}</span>
              </span>
              <span className={`num text-[13px] ${sub}`}>{Math.round((d.hits / d.n) * 100)}% right</span>
            </div>
            <CallStrip days={c.days} size={13} />
            <span className={`num text-xs ${sub}`}>
              up {d.bullish.hits} of {d.bullish.n} · down {d.bearish.hits} of {d.bearish.n}
            </span>
          </>
        )}
      </div>
      {caveat && <p className={`text-[13px] leading-relaxed ${sub}`}>{caveat}</p>}
      <div className={`num flex flex-col gap-1 border-t pt-3 text-xs ${live ? 'border-[#3a322a]' : 'border-line'} ${sub}`}>
        {c.money.crowd_pnl_pct !== null && c.money.hold_pct !== null && (
          <span>
            money · crowd <b className={live ? 'text-paper' : 'text-ink'}>{pct(c.money.crowd_pnl_pct)}</b> · holding{' '}
            <b className={live ? 'text-paper' : 'text-ink'}>{pct(c.money.hold_pct)}</b>
          </span>
        )}
        <span>
          said nothing on {c.neutral.n} day{c.neutral.n === 1 ? '' : 's'} · {c.neutral.flat} of them flat (±{c.neutral.band_pct}%)
        </span>
        <span>
          {c.days_scored} days
          {Object.keys(c.mode_counts).length > 1 &&
            ` · ${Object.entries(c.mode_counts)
              .map(([m, n]) => `${n} ${m === 'replay' ? 'replayed' : m}`)
              .join(', ')}`}
        </span>
      </div>
    </>
  )
}

function VersionCard({ v, card, failed }: { v: (typeof VERSIONS)[number]; card: CrowdScorecard | null; failed: boolean }) {
  const live = 'live' in v && v.live
  const paper = PAPERS.find((p) => p.id === v.paper)
  if (!v.population) {
    const [k, n] = PAPER_NUMBERS.hitRateDetail.split(' ').filter((x) => /^\d+$/.test(x)).map(Number)
    const base = Math.round((parseFloat(PAPER_NUMBERS.neutralBaseline) / 100) * n)
    return (
      <article className="flex min-w-0 flex-col gap-3 rounded-[18px] border-[1.5px] border-dashed border-line p-5 text-ink-dim">
        <span className="num text-xs font-semibold text-ink-faint">
          {VERSIONS.indexOf(v) + 1} · {v.dates}
        </span>
        <h3 className="font-display text-[22px] font-semibold leading-tight text-ink">{v.name}</h3>
        <p className="text-[13.5px] leading-relaxed">{v.what}</p>
        <p className="text-[13.5px] leading-relaxed">
          Ran before wallets and before the day-by-day record. Its calls live only in its paper: {k} of {n} one-day calls inside the ±1% band, against {base} for
          always-neutral.
        </p>
        <p className="font-display text-base italic leading-snug text-ink">{v.lesson}</p>
        {paper && (
          <a href={paper.pdfUrl} target="_blank" rel="noopener noreferrer" className="num mt-auto inline-flex items-center gap-1.5 text-[13px] font-semibold text-signature hover:underline">
            <FileText size={14} aria-hidden /> The {paper.id} paper
          </a>
        )}
      </article>
    )
  }
  return (
    <article className={`flex min-w-0 flex-col gap-3.5 rounded-[18px] border-[1.5px] p-5 ${live ? 'border-ink bg-ink text-paper' : 'border-line bg-panel text-ink'}`}>
      <div className="flex items-center justify-between gap-2">
        <span className={`num text-xs font-semibold ${live ? 'text-saffron' : 'text-signature'}`}>
          {VERSIONS.indexOf(v) + 1} · {v.dates}
        </span>
        {live && <span className="num rounded-full bg-saffron px-2 py-0.5 text-[10.5px] font-semibold text-ink">LIVE</span>}
      </div>
      <h3 className="font-display text-[22px] font-semibold leading-tight">{v.name}</h3>
      <p className="text-[13.5px] leading-relaxed opacity-85">{v.what}</p>
      {card ? (
        <Calls c={card} live={!!live} />
      ) : failed ? (
        <span className="text-sm opacity-75">The scored record is not reachable right now.</span>
      ) : (
        <span aria-busy="true" className={`block h-40 animate-pulse rounded-xl ${live ? 'bg-[#241d17]' : 'bg-panel-2'}`} />
      )}
      <p className="font-display text-base italic leading-snug">{v.lesson}</p>
      {live ? (
        <RouteButton to="/record" variant="ghostLight" className="mt-auto self-start !min-h-10 !px-4 text-sm">
          Its record <ArrowRight size={14} />
        </RouteButton>
      ) : (
        paper && (
          <a href={paper.pdfUrl} target="_blank" rel="noopener noreferrer" className="num mt-auto inline-flex items-center gap-1.5 text-[13px] font-semibold text-signature hover:underline">
            <FileText size={14} aria-hidden /> The {paper.id} paper
          </a>
        )
      )}
    </article>
  )
}

function LogEntry({ e }: { e: (typeof TIMELINE)[number] }) {
  const [open, setOpen] = useState(false)
  const key = e.id === 'plan-015' || e.id === 'plan-019' || e.id === 'v3-live'
  return (
    <li className="border-b border-line">
      <button type="button" onClick={() => setOpen(!open)} aria-expanded={open} className="grid min-h-11 w-full grid-cols-[14px_minmax(0,1fr)_auto] items-center gap-x-3.5 gap-y-1 py-3 text-left sm:grid-cols-[14px_150px_minmax(0,1fr)_auto]">
        <span className={`size-3 rounded-full ${key ? 'bg-saffron' : 'bg-ink'}`} aria-hidden />
        <span className="num col-start-2 text-[12.5px] text-ink-faint sm:col-start-auto">{e.date}</span>
        <span className="col-start-2 text-[15.5px] font-semibold text-ink sm:col-start-auto">{e.title}</span>
        <ChevronDown size={18} className={`col-start-3 row-start-1 shrink-0 text-signature transition-transform sm:col-start-4 ${open ? 'rotate-180' : ''}`} aria-hidden />
      </button>
      {open && <p className="mb-4 max-w-3xl pl-[26px] text-[15px] leading-relaxed text-ink-dim sm:pl-[178px]">{e.body}</p>}
    </li>
  )
}

export function Research() {
  usePageMeta(
    'Research',
    'Every version of the KZAI crowd is audited against real closes and written up, including the versions that lost to doing nothing.',
  )
  const score = useApi<Scorecard>(`/crowd/scorecard/${SYMBOL}`)
  const crowds = score.status === 'ok' ? score.data.crowds : undefined
  return (
    <>
      <PageHeader
        eyebrow="Research and method · BTC arena"
        title="We publish the versions that lost too."
        lede={`${VERSIONS.length === 4 ? 'Four' : VERSIONS.length} versions of the crowd so far, each audited against real closes and written up whatever the result. ${PAPERS.length === 3 ? 'Three' : PAPERS.length} papers, numbers first, denominators attached. Each version was designed from the audit of the one before.`}
      />

      <Section
        id="versions"
        eyebrow="Every version, side by side"
        title="Each version, scored the way you would ask it."
        lede="When the crowd picked a side, did the next close go that way? A call is right when it did, by any amount. Days it said “neutral” are not calls and are not counted. Money against simply holding sits underneath, smaller."
      >
        <div className="mb-4">
          <CallLegend />
        </div>
        <div className="grid gap-3.5 sm:grid-cols-2 xl:grid-cols-4">
          {VERSIONS.map((v, i) => (
            <Reveal key={v.id} delay={i * 0.05} className="h-full">
              <VersionCard v={v} card={cardFor(crowds, v.population)} failed={score.status === 'error'} />
            </Reveal>
          ))}
        </div>
        <p className="num mt-4 text-xs leading-relaxed text-ink-faint">
          Each square is one day the crowd picked a side, oldest first. Versions 2 to 4 come from the record as it stands today; version 1 ran before wallets
          and the day-by-day record existed, so its numbers are from its paper.
        </p>
      </Section>

      <Section id="papers" eyebrow="The papers" title="Read the post-mortems." className="border-t border-line">
        <div className="grid gap-4 lg:grid-cols-3">
          {PAPERS.map((paper, i) => (
            <Reveal key={paper.id} delay={i * 0.06} className="h-full">
              <article className="panel flex h-full flex-col gap-3.5 p-6">
                <div className="flex flex-wrap items-center gap-2.5">
                  <Badge tone="accent">{paper.system}</Badge>
                  <span className="num text-[11.5px] text-ink-faint">
                    {paper.publishedOn} · window {paper.window}
                  </span>
                </div>
                <h3 className="text-[20px] leading-snug text-ink">{paper.title}</h3>
                <p className="text-[14.5px] leading-relaxed text-ink-dim">{paper.brief}</p>
                <dl className="grid gap-3 sm:grid-cols-3 lg:grid-cols-1 xl:grid-cols-3">
                  {paper.headline.map((h) => (
                    <div key={h.stat} className="border-t-2 border-ink pt-2">
                      <dt className="font-display text-[22px] text-ink">{h.stat}</dt>
                      <dd className="mt-0.5 text-xs leading-relaxed text-ink-faint">{h.label}</dd>
                    </div>
                  ))}
                </dl>
                <div className="mt-auto pt-2">
                  <LinkButton href={paper.pdfUrl} target="_blank" rel="noopener noreferrer" className="!min-h-11 text-[15px]">
                    <FileText size={16} />
                    Read the paper · PDF
                  </LinkButton>
                </div>
              </article>
            </Reveal>
          ))}
        </div>
      </Section>

      <Section tone="ink" eyebrow="What actually worked" title="The scoreboard came before the product." lede={APPARATUS.lede}>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {APPARATUS.points.map((point, i) => {
            const [head, ...rest] = point.split(': ')
            const body = rest.join(': ')
            return (
              <Reveal key={point} delay={i * 0.05} className="h-full">
                <div className="flex h-full flex-col gap-1.5 rounded-[14px] border border-[#3a322a] bg-[#241d17] p-5">
                  <span className="font-display text-[19px] font-semibold text-paper">{head.charAt(0).toUpperCase() + head.slice(1)}</span>
                  <span className="text-sm leading-relaxed text-paper-dim">{body.charAt(0).toUpperCase() + body.slice(1)}</span>
                </div>
              </Reveal>
            )
          })}
        </div>
        <p className="mt-6 max-w-3xl text-[15px] leading-relaxed text-paper-dim">{APPARATUS.closing}</p>
      </Section>

      <Section
        id="log"
        eyebrow="The log"
        title="How the crowd got here."
        lede="Every stored verdict from every window stays in the database and remains scoreable. Nothing was deleted from the record; the code that produced it lives in git history."
      >
        <ol className="border-t border-line">
          {TIMELINE.map((e) => (
            <LogEntry key={e.id} e={e} />
          ))}
        </ol>
      </Section>

      <section id="v1" className="border-t border-line py-16 sm:py-24">
        <Container>
          <Reveal>
            <p className="num text-[13px] uppercase tracking-[0.08em] text-sea">History</p>
            <h2 className="mt-3 font-display text-[28px] font-semibold leading-tight text-ink sm:text-[40px]">The first audit, in full.</h2>
            <p className="mt-3 max-w-3xl text-base leading-relaxed text-ink-dim">
              The v1 audit is where the scoreboard proved itself. Its full account stays here for anyone who wants the detail behind the first paper.
            </p>
          </Reveal>
          <details className="group mt-7 overflow-hidden rounded-[14px] border-[1.5px] border-ink">
            <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-3 bg-panel-2 px-5 py-3.5 text-[15.5px] font-semibold text-ink">
              <span>The v1 post-mortem, in full · the measured result, the diagnosis, the reset and the five priorities</span>
              <ChevronDown size={18} aria-hidden className="shrink-0 transition-transform group-open:rotate-180" />
            </summary>
            <div className="flex flex-col gap-14 border-t border-line bg-bg p-5 sm:p-8">
      <div className="flex flex-col gap-3">
        <p className="num text-[12px] uppercase tracking-[0.08em] text-sea">v1 · The measured result</p>
        <h3 className="font-display text-[24px] font-semibold leading-tight text-ink sm:text-[30px]">Worse than doing nothing</h3>
        <p className="max-w-3xl text-[15px] leading-relaxed text-ink-dim">Over the 31-run window the market was dead flat — 19 of 32 days closed inside the ±1% scoring band, so 'say NEUTRAL every day' scored 56.7%. Any claim of skill had to clear that bar. The simulation finished last.</p>
        <div className="mt-3">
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
            is when the live crowd record began with the checklist crowd.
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
        </div>
      </div>

      <div className="flex flex-col gap-3">
        <p className="num text-[12px] uppercase tracking-[0.08em] text-sea">v1 · The diagnosis</p>
        <h3 className="font-display text-[24px] font-semibold leading-tight text-ink sm:text-[30px]">Why it failed — structurally, not statistically</h3>
        <p className="max-w-3xl text-[15px] leading-relaxed text-ink-dim">Small-sample caveats are real: n=30, one regime, one asset. What survives them is a pattern with a mechanism. Three causes, in order of weight.</p>
        <div className="mt-3">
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
        </div>
      </div>

      <div className="flex flex-col gap-3">
        <p className="num text-[12px] uppercase tracking-[0.08em] text-sea">v1 · The reset</p>
        <h3 className="font-display text-[24px] font-semibold leading-tight text-ink sm:text-[30px]">What was removed on 2026-08-15</h3>
        <p className="max-w-3xl text-[15px] leading-relaxed text-ink-dim">Core = the simulation, nothing else. These were live, shipped components — deleted because a measured audit showed they carried no information, not because they were unfinished. Saying that out loud is the point: the removal is the story.</p>
        <div className="mt-3">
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
        </div>
      </div>

      <div className="flex flex-col gap-3">
        <p className="num text-[12px] uppercase tracking-[0.08em] text-sea">What the audit pointed to, and what shipped</p>
        <h3 className="font-display text-[24px] font-semibold leading-tight text-ink sm:text-[30px]">Five priorities, four shipped</h3>
        <p className="max-w-3xl text-[15px] leading-relaxed text-ink-dim">The post-mortem ended with five ordered development priorities. They were the crowd's design brief. Four of them are how the crowd works today; the fifth is still open, and says so.</p>
        <div className="mt-3">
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

        </div>
      </div>

            </div>
          </details>
          <div className="mt-12 flex flex-wrap items-center gap-3">
            <RouteButton to="/today" variant="ghost">
              What the crowd did today
              <ArrowRight size={15} />
            </RouteButton>
            <RouteButton to="/record" variant="ghost">
              How it scores so far
              <ArrowRight size={15} />
            </RouteButton>
            <RouteButton to="/how-it-works" variant="ghost">
              How the simulation works
              <ArrowRight size={15} />
            </RouteButton>
          </div>
        </Container>
      </section>
    </>
  )
}
