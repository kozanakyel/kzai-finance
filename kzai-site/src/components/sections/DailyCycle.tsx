import { PIPELINE_TIME } from '../../lib/api'
import { Container } from '../layout/Container'
import { Reveal } from '../ui/Reveal'

const STEPS = [
  { tag: `${PIPELINE_TIME}`, title: 'The day closes', body: 'The run starts for the day that just ended, never during it.' },
  { tag: 'Paper', title: 'Hand them the day', body: 'A daily paper of real news, sorted into six sections.' },
  { tag: 'Round A', title: 'First read', body: 'The early movers read, post to the feed and message each other.' },
  { tag: 'Round B', title: 'Each decides alone', body: 'Everyone awake reads them and decides in character: buy, sell or hold.' },
  { tag: 'Fill', title: 'Code does the maths', body: 'Orders fill at the real close. The analyst explains and never votes.' },
  { tag: 'Publish', title: 'Score in public', body: 'The run is appended to the record, misses included.' },
] as const

const BUILDERS = [
  'Personas: temperaments and sub-types, from /crowd/people',
  'Memory: beliefs kept with the fact they came from',
  'Tools: per-day limits per persona',
  'Reflexes and standing orders, set by each person',
  'Rule checks before every order',
  'Append-only record, one row per run',
  'Read-only API today, MCP server next',
] as const

/** The six-step daily cycle in plain words, with the builder's list beside it. */
export function DailyCycle() {
  return (
    <section aria-label="The daily cycle" className="pb-16 sm:pb-24">
      <Container>
        <div className="flex flex-wrap items-start gap-10">
          <ol className="flex-[1_1_520px]">
            {STEPS.map((s, i) => (
              <li key={s.title} className="grid grid-cols-[56px_minmax(0,1fr)] gap-x-6 sm:gap-x-7">
                <div className="flex flex-col items-center">
                  <span
                    className={`inline-flex size-14 shrink-0 items-center justify-center rounded-full font-display text-[26px] text-paper ${
                      i % 2 === 0 ? 'bg-terracotta' : 'bg-ink'
                    }`}
                    aria-hidden
                  >
                    {i + 1}
                  </span>
                  {i < STEPS.length - 1 && <span className="min-h-6 w-0.5 flex-1 bg-ink" aria-hidden />}
                </div>
                <Reveal delay={i * 0.04} className="pb-8 pt-1">
                  <p className="num text-xs font-medium uppercase tracking-[0.08em] text-sea">{s.tag}</p>
                  <h2 className="mt-1 text-[26px] text-ink sm:text-[28px]">
                    <span className="sr-only">Step {i + 1}: </span>
                    {s.title}
                  </h2>
                  <p className="mt-1 text-base leading-relaxed text-ink-dim">{s.body}</p>
                </Reveal>
              </li>
            ))}
          </ol>
          <aside className="panel flex flex-[1_1_380px] flex-col gap-4 p-7">
            <p className="eyebrow">For builders</p>
            <h2 className="text-[28px] text-ink">The technical detail</h2>
            <ul className="flex flex-col gap-3">
              {BUILDERS.map((b) => (
                <li key={b} className="flex items-start gap-3 text-base leading-snug text-ink">
                  <span className="mt-2 inline-block size-2 shrink-0 rounded-full bg-terracotta" aria-hidden />
                  {b}
                </li>
              ))}
            </ul>
          </aside>
        </div>
      </Container>
    </section>
  )
}
