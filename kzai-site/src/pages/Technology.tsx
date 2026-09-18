import { ArrowRight, ExternalLink } from 'lucide-react'
import { PageHeader } from '../components/layout/PageHeader'
import { Section } from '../components/layout/Section'
import { Badge } from '../components/ui/Badge'
import { LinkButton, RouteButton } from '../components/ui/Button'
import { Reveal } from '../components/ui/Reveal'
import { PipelineFlow } from '../components/diagrams/PipelineFlow'
import { NewspaperFlow } from '../components/diagrams/NewspaperFlow'
import { DIGEST_NOTE } from '../data/newspaper'
import { SITE } from '../data/site'
import { API_ENDPOINTS, ENGINEERING_RULES, TECH_LAYERS } from '../data/technology'
import { useApi } from '../hooks/useApi'
import type { Health } from '../lib/api'

export function Technology() {
  const health = useApi<Health>('/health')

  return (
    <>
      <PageHeader
        eyebrow="Technology"
        title="How it is built"
        lede="Since plan 015 the system is one thing: a ledgered crowd. Three layers with an enforced dependency direction, a key-free price chain, a six-source newspaper, thirty-six persona calls, and a ledger, a market-maker book, a payoff matrix and a verdict that never call a model. Every one of those phrases is unpacked below."
      />

      <Section
        eyebrow="Architecture"
        title="Three layers, one direction"
        lede="The input layer writes the day's paper, the crowd turns it into filled orders, and the surfaces read the stored rows. Data only ever flows forward: the layer that scores the results can never be touched by the layers being scored."
      >
        <div className="grid gap-5 lg:grid-cols-3">
          {TECH_LAYERS.map((layer, i) => (
            <Reveal key={layer.id} delay={i * 0.08} className="h-full">
              <article className="panel relative h-full overflow-hidden p-6">
                <span aria-hidden className="num pointer-events-none absolute -right-2 -top-4 text-7xl font-bold text-ink/5">
                  {i + 1}
                </span>
                <div className="flex items-center gap-3">
                  <span className="num text-xs uppercase tracking-[0.16em] text-signature">{layer.phase}</span>
                  <Badge tone="bullish">live</Badge>
                </div>
                <h3 className="mt-3 text-lg font-semibold text-ink">{layer.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-ink-dim">{layer.plain}</p>
                <ul className="mt-5 space-y-2 border-t border-line/60 pt-4">
                  {layer.points.map((point) => (
                    <li key={point} className="flex items-start gap-2.5 text-sm leading-relaxed text-ink-dim">
                      <span className="mt-1.5 inline-block size-1.5 shrink-0 rounded-full bg-accent" />
                      {point}
                    </li>
                  ))}
                </ul>
              </article>
            </Reveal>
          ))}
        </div>
      </Section>

      <Section
        wide
        eyebrow="The full chain"
        title="Every step of one daily run"
        lede="The hero diagram on the overview shows the ledger step. This is the whole chain: prices, the paper and sentiment feed a mark-to-market pass, 36 people each return one order, the ledger fills them, aggregation computes the flows, the book and the payoff matrix, the verdict is arithmetic, and one analyst call explains it afterwards — one way, never back."
      >
        <Reveal>
          <div className="panel p-4 sm:p-7">
            <div className="overflow-x-auto">
              <div className="min-w-[980px]">
                <PipelineFlow />
              </div>
            </div>
          </div>
          <p className="num mt-3 text-center text-xs text-ink-faint">
            Terracotta LLM tags mark the two places a language model is called: the 36 persona calls and the
            analyst note. Green MATH tags mark deterministic stages — the same stored inputs always give the same
            numbers, so a stored day replays at $0. The dashed line is tomorrow: the newest row per person is the
            wallet the next day starts from.
          </p>
        </Reveal>
      </Section>

      <Section
        eyebrow="The newspaper"
        title="One paper, six themes, six sources"
        lede="Every day the system writes itself a newspaper. Six themed queries each go to the search tool best at them, with a fallback route; one distillation call turns the answers into six sections that are each allowed to be empty; and the crowd reads it — each person their own pages, at their own depth."
      >
        <Reveal>
          <div className="panel p-4 sm:p-7">
            <div className="overflow-x-auto">
              <div className="min-w-[760px]">
                <NewspaperFlow />
              </div>
            </div>
          </div>
          <p className="num mt-3 text-center text-xs text-ink-faint">{DIGEST_NOTE}</p>
        </Reveal>
      </Section>

      <Section
        eyebrow="Engineering rules"
        title="The constraints that keep it honest"
        lede="Each rule exists for the same reason: a system that grades itself in public cannot afford a single place where a result could be nudged."
      >
        <div className="grid gap-5 sm:grid-cols-2">
          {ENGINEERING_RULES.map((rule, i) => (
            <Reveal key={rule.id} delay={i * 0.06} className="h-full">
              <article className={`panel h-full p-6 ${rule.featured ? 'border border-signature/40' : ''}`}>
                <h3 className="num text-sm font-bold uppercase tracking-wider text-ink">{rule.term}</h3>
                <p className="mt-3 text-sm leading-relaxed text-ink-dim">{rule.plain}</p>
              </article>
            </Reveal>
          ))}
        </div>
      </Section>

      <Section
        eyebrow="The API"
        title="Six read-only endpoints"
        lede="Everything on this site is read from the record's own API through a same-origin proxy that adds the key server-side. The API is GET-only, JSON, cached five minutes, and every statistic is nullable. It never spends."
      >
        <Reveal>
          <div className="panel overflow-x-auto">
            <table className="w-full min-w-[640px] text-left text-sm">
              <thead>
                <tr className="border-b border-line text-ink-faint">
                  {['endpoint', 'returns', 'feeds'].map((h) => (
                    <th key={h} className="num px-5 py-3 text-[10px] font-medium uppercase tracking-wider">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {API_ENDPOINTS.map((e) => (
                  <tr key={e.path} className="border-b border-line/50 last:border-0">
                    <td className="num px-5 py-3 font-bold text-ink">{e.path}</td>
                    <td className="px-5 py-3 text-ink-dim">{e.returns}</td>
                    <td className="px-5 py-3 text-ink-dim">{e.feeds}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="num mt-3 text-xs leading-relaxed text-ink-faint">
            A bearer key is required for every route except /health.{' '}
            {health.status === 'ok'
              ? `Live now: api ${health.data.version ?? 'n/a'} · schema ${health.data.schema_state.db_revision ?? 'n/a'}${health.data.schema_state.in_sync === false ? ' (out of sync)' : ''} · ${health.data.n_days_stored} days stored · newest ${health.data.newest_day ?? 'n/a'}.`
              : health.status === 'error'
                ? `Status line unavailable: ${health.detail}.`
                : 'Reading the status line…'}
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-3">
            <LinkButton href={SITE.apiDocsUrl} target="_blank" rel="noopener noreferrer" variant="ghost">
              Interactive schema
              <ExternalLink size={15} />
            </LinkButton>
            <RouteButton to="/today" variant="ghost">
              See it feed a day
              <ArrowRight size={15} />
            </RouteButton>
            <RouteButton to="/history" variant="ghost">
              Why it is built this way
              <ArrowRight size={15} />
            </RouteButton>
          </div>
        </Reveal>
      </Section>
    </>
  )
}
