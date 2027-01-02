import { Cover } from '../components/Cover'
import { Fragment, useMemo, type ReactNode } from 'react'
import { useCoin } from '../hooks/useCoin'
import { CoinMark } from '../components/layout/CoinMenu'
import { ArrowRight, ChevronDown, ChevronLeft, ChevronRight } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import { Container } from '../components/layout/Container'
import { ApiBoundary, ErrorNote, Loading } from '../components/ui/DataState'
import { PopulationBadge } from '../components/ui/PopulationBadge'
import { ARCHETYPES, ARCHETYPE_BY_ID, archetypeHex, archetypeLabel, type Tone } from '../data/personalities'
import { useApi } from '../hooks/useApi'
import { usePageMeta } from '../hooks/usePageMeta'
import { usePopulation } from '../hooks/usePopulation'
import type { CrowdDay, CrowdRecord, Newspaper as Paper, People, Person, Scorecard, SectionHeadline } from '../lib/api'
import { MORNING_PAPER_SINCE, SECTION_LABEL, SENTIMENT_KEYS, paperSections } from '../lib/api'
import { numSigned, pctSigned, price } from '../lib/format'
import {
  type Citation,
  citationsBySection,
  frontPageItems,
  marginNotes,
  mostQuotedSentence,
  quoters,
  readersSummary,
  sectionLayout,
} from '../lib/newspaper'

const FRONT = 'front_page'

// Match the illustration job's first-item fallback when the headline check failed.
function firstCoverItem(text?: string | null) {
  const first = text?.trim().split('\n\n')[0].split(' [')[0].replaceAll('**', '').trim()
  if (!first) return null
  const end = first.indexOf('. ')
  return end < 0 ? {headline:first, deck:null} : {headline:first.slice(0,end), deck:first.slice(end+2)}
}

/** Handwriting ink per temperament: the brand colour, darkened where the
 *  light ones (saffron, clay, olive) would not read as text on bone. */
const NOTE_INK: Record<Tone, string> = {
  neutral: '#23465a',
  warn: '#8a5a1c',
  accent: '#565a24',
  signature: '#a8441f',
  bearish: '#8a5a1c',
  bullish: '#111111',
}
const noteInk = (archetype: string) => NOTE_INK[ARCHETYPE_BY_ID[archetype]?.tone ?? 'neutral']

const LONG_DATE = new Intl.DateTimeFormat('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' })
const SHORT_DATE = new Intl.DateTimeFormat('en-GB', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' })
const longDate = (d: string) => LONG_DATE.format(new Date(`${d}T00:00:00Z`))
const shortDate = (d: string) => SHORT_DATE.format(new Date(`${d}T00:00:00Z`))

const sectionLabel = (id: string) => SECTION_LABEL[id] ?? id.replace(/_/g, ' ')

/** A day before the Morning Paper: the crowd read wire briefings. */
const isWire = (d: string) => d < MORNING_PAPER_SINCE

/** `**bold**` in the stored text prints bold; nothing else is touched. */
function Inline({ text }: { text: string }) {
  const parts = text.split(/\*\*(.+?)\*\*/g)
  return (
    <>
      {parts.map((p, i) => (i % 2 === 1 ? <strong key={i}>{p}</strong> : <Fragment key={i}>{p}</Fragment>))}
    </>
  )
}

/** A paragraph with one sentence marked, if it is in there. */
function Marked({ text, sentence, badge }: { text: string; sentence: string | null; badge: ReactNode }) {
  const clean = text.replace(/\*\*/g, '')
  const at = sentence ? clean.indexOf(sentence) : -1
  if (!sentence || at < 0) return <Inline text={text} />
  return (
    <>
      {clean.slice(0, at)}
      <mark style={{ background: 'linear-gradient(transparent 55%, var(--color-saffron) 55%)', color: 'inherit' }}>{sentence}</mark> {badge}
      {clean.slice(at + sentence.length)}
    </>
  )
}

/* ---------- page ---------- */

export function Newspaper() {
  const coin = useCoin()
  const SYMBOL = coin.symbol
  usePageMeta(
    'The Morning Paper',
    'The newspaper the KZAI population read before it decided: every section as stored, ranked by how many of them quoted it, with their own notes in the margin.',
  )
  const [params] = useSearchParams()
  const { requested, withPop, href } = usePopulation()
  const record = useApi<CrowdRecord>(withPop(`/crowd/record/${SYMBOL}`))
  const dates = useMemo(() => (record.status === 'ok' ? record.data.equity.dates : []), [record])
  const selected = params.get('date') ?? (dates.length > 0 ? dates[dates.length - 1] : null)
  const day = useApi<CrowdDay>(selected ? withPop(`/crowd/days/${SYMBOL}/${selected}`) : null)
  const paper = useApi<Paper>(selected ? withPop(`/newspaper/${SYMBOL}/${selected}`) : null)
  const people = useApi<People>(withPop(`/crowd/people/${SYMBOL}`))
  const score = useApi<Scorecard>(`/crowd/scorecard/${SYMBOL}`)
  const verdicts = useMemo(() => {
    const out = new Map<string, string>()
    if (score.status !== 'ok') return out
    const crowd = score.data.crowds.find((c) => c.population_id === (requested ?? score.data.live_population)) ?? score.data.crowds[0]
    for (const d of crowd?.days ?? []) out.set(d.date, d.verdict)
    return out
  }, [score, requested])

  const at = selected ? dates.indexOf(selected) : -1
  const prev = at > 0 ? dates[at - 1] : null
  const next = at >= 0 && at < dates.length - 1 ? dates[at + 1] : null
  const editions = useMemo(() => dates.filter((d) => !isWire(d)), [dates])
  const coverStory = paper.status === 'ok' && paper.data.date === selected
    ? paper.data.headlines?.[FRONT] ?? firstCoverItem(paper.data.digest[FRONT])
    : null
  const wire = selected ? isWire(selected) : false
  const no = selected && !wire ? editions.indexOf(selected) + 1 : 0

  return (
    <Container className="pb-20">
      {/* top strip */}
      <div className="num flex flex-wrap items-center justify-between gap-3 py-4 text-[11.5px] uppercase tracking-[0.06em] text-ink-soft">
        <Link to={href('/today', selected ? { date: selected } : {})} className="font-semibold text-ink hover:text-sea">
          ← Today’s run
        </Link>
        <span>The paper the crowd read before it decided</span>
        {day.status === 'ok' ? (
          <span>
            {coin.tick} close {price(day.data.market.close ?? day.data.run.close)} · 24h {pctSigned(day.data.market.price_change_24h_pct ?? null)} · 7d{' '}
            {pctSigned(day.data.market.price_change_7d_pct ?? null)}
          </span>
        ) : (
          <span className="inline-flex items-center gap-1.5"><CoinMark coin={coin} size={14} />{coin.tick} arena</span>
        )}
      </div>

      {/* masthead */}
      <header className="flex flex-wrap items-center justify-between gap-5 border-y border-ink border-t-4 py-5">
        <div className="order-2 flex-[1_1_200px] border border-ink px-3 py-2.5 lg:order-1 lg:max-w-[240px]">
          <p className="num text-[10.5px] uppercase tracking-[0.08em] text-ink-soft">This edition’s readers</p>
          {day.status === 'ok' ? <Readers day={day.data} /> : <Loading lines={2} className="mt-2" />}
        </div>
        <div className="order-1 flex-[3_1_100%] text-center lg:order-2 lg:flex-[3_1_480px]">
          {wire ? (
            <h1 className="num text-[clamp(30px,4.4vw,54px)] font-semibold uppercase leading-none tracking-[0.04em]">Wire briefings</h1>
          ) : (
            <h1 className="text-[clamp(46px,5.6vw,78px)] font-[800] leading-[0.95] tracking-[-0.02em] [font-variation-settings:'opsz'_144]">
              <span className="mr-[0.2em] font-normal italic">The</span>Morning Paper
            </h1>
          )}
          <p className="num mt-2 text-[11.5px] uppercase tracking-[0.1em] text-ink-soft">
            {selected ? longDate(selected) : 'Loading the newest edition'}
            {no > 0 && ` · No. ${no}`}
            {wire && ' · before the paper'}
            {paper.status === 'ok' && ` · ${paper.data.sources_ok} of ${paper.data.sources_total} sources`}
          </p>
        </div>
        <div className="order-3 flex-[1_1_200px] border border-ink px-3 py-2.5 lg:max-w-[240px]">
          <p className="num text-[10.5px] uppercase tracking-[0.08em] text-ink-soft">Barometer · −1 to +1</p>
          {day.status === 'ok' ? <Barometer day={day.data} /> : <Loading lines={3} className="mt-2" />}
        </div>

      {coverStory && selected &&
        <Cover key={selected} date={selected} href="#front_page">
          <div><strong>Front page · World</strong>
            <h2>{coverStory.headline}</h2>
            <p>{coverStory.deck}</p>
            <a href="#front_page">Read the front page ↓</a>
          </div>
        </Cover>}
      </header>
      {/* edition picker */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b-[3px] border-double border-ink py-2.5">
        <div className="flex items-center gap-2">
          <EditionLink to={prev ? href('/newspaper', { date: prev }) : null} label="Previous edition">
            <ChevronLeft size={16} />
          </EditionLink>
          <EditionLink to={next ? href('/newspaper', { date: next }) : null} label="Next edition">
            <ChevronRight size={16} />
          </EditionLink>
          <a href="#back-issues" className="num text-[11px] uppercase tracking-wider text-ink-soft hover:text-sea">
            {editions.length > 0 ? `${editions.length} ${editions.length === 1 ? 'edition' : 'editions'} · back issues` : 'back issues'}
          </a>
        </div>
        {record.status === 'ok' && <PopulationBadge requested={requested} resetTo="/newspaper" />}
        {record.status === 'error' && <ErrorNote what="the list of editions" detail={record.detail} httpStatus={record.httpStatus} />}
      </div>

      {selected && (
        <ApiBoundary state={paper} what={`the paper for ${selected}`} lines={10}>
          {(p) => (
            <ApiBoundary state={day} what={`the run for ${selected}`} lines={6}>
              {(d) =>
                wire ? (
                  <WireDay paper={p} day={d} people={people.status === 'ok' ? people.data : null} />
                ) : (
                  <Edition paper={p} day={d} people={people.status === 'ok' ? people.data : null} />
                )
              }
            </ApiBoundary>
          )}
        </ApiBoundary>
      )}
      {!selected && record.status === 'loading' && <Loading lines={10} className="mt-8" />}

      {dates.length > 0 && <BackIssues dates={dates} selected={selected} verdicts={verdicts} />}

      <p className="mt-6 max-w-4xl text-xs leading-relaxed text-ink-faint">
        Every section is printed as it was stored for that day. Headlines and decks were written after the paper was frozen,
        from each section’s text only, and the readers never saw them; where none was stored, the headline is the section’s
        own first line or sentence. The order is how many readers quoted each section as evidence, not an editor’s choice;
        margin notes are the readers’ own stored reasons — people who traded first, then the others who quoted it.
        Simulated research, not investment advice.
      </p>
    </Container>
  )
}

function EditionLink({ to, label, children }: { to: string | null; label: string; children: ReactNode }) {
  const cls = 'inline-flex size-11 items-center justify-center border border-hair text-ink-soft'
  if (!to)
    return (
      <span aria-disabled="true" aria-label={label} className={`${cls} opacity-40`}>
        {children}
      </span>
    )
  return (
    <Link to={to} aria-label={label} className={`${cls} transition-colors hover:border-ink hover:text-ink`}>
      {children}
    </Link>
  )
}

function Readers({ day }: { day: CrowdDay }) {
  const r = readersSummary(day)
  const quoted = new Set([...citationsBySection(day).values()].flatMap((v) => quoters(v))).size
  return (
    <>
      <p className="mt-1 font-display text-[26px] font-light leading-none">{r.n} readers</p>
      <p className="mt-1.5 text-[12.5px] text-ink-soft">
        {r.awake} awake · {r.spoke} spoke · {quoted} quoted it as evidence
      </p>
    </>
  )
}

function Barometer({ day }: { day: CrowdDay }) {
  return (
    <div className="mt-2 space-y-1.5">
      {SENTIMENT_KEYS.map((k) => {
        const v = day.sentiment[k.id] ?? null
        const w = v === null ? 0 : Math.min(1, Math.abs(v)) * 50
        return (
          <div key={k.id} className="flex items-center gap-2 text-[12.5px]">
            <span className="w-14 capitalize">{k.label}</span>
            <span className="relative h-1.5 flex-1 rounded-full bg-panel-2">
              {v !== null && (
                <span
                  className={`absolute inset-y-0 rounded-full ${v < 0 ? 'right-1/2 bg-terracotta-deep' : 'left-1/2 bg-sea'}`}
                  style={{ width: `${w}%` }}
                />
              )}
              <span className="absolute -inset-y-1 left-1/2 w-px bg-ink" />
            </span>
            <span className={`num w-11 text-right text-xs ${v !== null && v < 0 ? 'text-signature' : 'text-ink'}`}>{numSigned(v, 2)}</span>
          </div>
        )
      })}
    </div>
  )
}

/* ---------- one edition ---------- */

type Story = { id: string; text: string; stored: SectionHeadline | null; cites: Citation[]; quoters: string[] }

/** A paragraph that is only a bold line is a sub-heading in the stored text. */
const isSubhead = (para: string) => /^\*\*[^*]+\*\*$/.test(para.trim())

function Edition({ paper, day, people }: { paper: Paper; day: CrowdDay; people: People | null }) {
  const cites = useMemo(() => citationsBySection(day), [day])
  // Reading maps come from the population's current roster: only trust them
  // for the same population as the day.
  const roster = people && people.population === day.run.population_id ? people.people : null

  const stories: Story[] = useMemo(() => {
    const order = paperSections(paper.digest).map((s) => s.id)
    return order
      .filter((id) => id !== FRONT && paper.digest[id])
      .map((id) => ({
        id,
        text: paper.digest[id] as string,
        stored: paper.headlines?.[id] ?? null,
        cites: cites.get(id) ?? [],
        quoters: quoters(cites.get(id)),
      }))
      .sort((a, b) => b.quoters.length - a.quoters.length || order.indexOf(a.id) - order.indexOf(b.id))
  }, [paper, cites])

  const front = paper.digest[FRONT] ? frontPageItems(paper.digest[FRONT] as string) : []
  const [lead, ...rest] = stories
  const empty = Object.keys(paper.digest).filter((id) => !paper.digest[id])

  return (
    <>
      {/* section index */}
      <nav aria-label="Sections" className="num flex flex-wrap gap-x-6 gap-y-1 border-b border-hair py-2.5 text-[12px] uppercase tracking-[0.04em]">
        {[...(front.length ? [{ id: FRONT }] : []), ...stories].map((s) => (
          <a key={s.id} href={`#${s.id}`} className="py-1.5 text-ink hover:text-sea">
            {sectionLabel(s.id)}
            {roster && <span className="text-ink-faint"> · {roster.filter((p) => p.reads[s.id] === 'full').length}</span>}
          </a>
        ))}
      </nav>

      <div className="flex flex-wrap pt-6">
        {lead ? <LeadStory story={lead} roster={roster} /> : <p className="flex-[2_1_620px] text-ink-soft">This paper has no sections with text.</p>}
        {front.length > 0 && <FrontPage items={front} cites={cites.get(FRONT) ?? []} roster={roster} />}
      </div>

      {rest.length > 0 && (
        <div className="mt-8 grid gap-x-8 border-t-[3px] border-double border-ink sm:grid-cols-2 lg:grid-cols-3">
          {rest.map((s) => (
            <SecondaryStory key={s.id} story={s} roster={roster} />
          ))}
        </div>
      )}

      {empty.length > 0 && (
        <p className="num mt-4 text-xs text-ink-faint">
          Empty on the stored paper: {empty.map(sectionLabel).join(', ')}. Its readers saw a labelled empty page.
        </p>
      )}
      {paper.warnings.length > 0 && (
        <ul className="num mt-2 space-y-1 text-xs text-warn">
          {paper.warnings.map((w) => (
            <li key={w}>warning · {w}</li>
          ))}
        </ul>
      )}

      {roster ? <Legend /> : (
        <p className="num mt-6 text-xs text-ink-faint">
          Reading maps are shown only for the population on the current roster; this edition belongs to {day.run.population_id}.
        </p>
      )}

      <SaidVsDid day={day} />
    </>
  )
}

function Kicker({ id, extra }: { id: string; extra?: string }) {
  return (
    <p className="num text-[11px] font-semibold uppercase tracking-[0.08em] text-signature">
      {sectionLabel(id)}
      {extra && ` · ${extra}`}
    </p>
  )
}

function LeadStory({ story, roster }: { story: Story; roster: Person[] | null }) {
  const { headline, deck, body } = sectionLayout(story.text, story.stored)
  const dropAt = body.findIndex((p) => !isSubhead(p))
  const top = mostQuotedSentence(story.text, story.cites)
  const notes = marginNotes(story.cites, 3)
  const shown = body.slice(0, 3)
  const more = body.slice(3)
  const badge = top && (
    <span className="num whitespace-nowrap rounded-full bg-ink px-1.5 py-px align-[1px] text-[10.5px] text-paper">quoted by {top.codes.length}</span>
  )
  return (
    <article id={story.id} className="flex min-w-0 flex-[2_1_620px] scroll-mt-28 flex-col gap-3 border-hair pb-6 lg:border-r lg:pr-7">
      <Kicker id={story.id} extra={story.quoters.length > 0 ? 'the section the crowd quoted most' : undefined} />
      <h2
        className={`${headline.length > 90 ? 'text-[clamp(28px,3.2vw,42px)]' : 'text-[clamp(30px,4vw,52px)]'} font-[750] leading-[1.04] tracking-[-0.015em] [font-variation-settings:'opsz'_144]`}
      >
        <Inline text={headline} />
      </h2>
      {deck && <p className="font-display text-xl leading-snug text-ink sm:text-[22px]">{deck}</p>}
      {story.quoters.length > 0 && (
        <p className="font-display text-lg italic leading-snug text-ink-soft sm:text-xl">
          {story.quoters.length} {story.quoters.length === 1 ? 'reader' : 'readers'} quoted this section as a reason.{' '}
          {traded(story.cites)}
        </p>
      )}
      <div className="flex flex-wrap items-start gap-6">
        <div className="min-w-0 flex-[3_1_380px] font-display text-[15.5px] leading-[1.6] [font-variation-settings:'opsz'_12] md:columns-2 md:gap-6 md:[column-rule:1px_solid_var(--color-line)]">
          {shown.map((para, i) =>
            isSubhead(para) ? (
              <p key={i} className="mb-1.5 break-after-avoid font-semibold">
                <Inline text={para} />
              </p>
            ) : (
              <p key={i} className={`mb-2.5 hyphens-auto ${i === dropAt ? 'drop-cap' : ''}`}>
                <Marked text={para} sentence={top?.sentence ?? null} badge={badge} />
              </p>
            ),
          )}
          {more.length > 0 && (
            <details className="break-inside-avoid">
              <summary className="num cursor-pointer py-2 text-[11px] uppercase tracking-wider text-signature">
                Continue reading · {more.length} more paragraphs
              </summary>
              {more.map((para, i) => (
                <p key={i} className="mb-2.5 hyphens-auto">
                  <Marked text={para} sentence={top?.sentence ?? null} badge={badge} />
                </p>
              ))}
            </details>
          )}
        </div>
        {notes.length > 0 && (
          <aside aria-label="Readers’ margin notes" className="flex min-w-0 flex-[1_1_210px] flex-col gap-4 border-l-2 border-dotted border-terracotta-deep pl-4">
            <p className="num text-[10.5px] uppercase tracking-[0.08em] text-ink-faint">In the margin</p>
            {notes.map((n) => (
              <MarginNote key={n.code} c={n} />
            ))}
          </aside>
        )}
      </div>
      {roster && <ReadershipStrip id={story.id} roster={roster} quoted={story.quoters} size="lg" />}
    </article>
  )
}

/** "None of them traded." / "One of them sold." — counted, never written by hand. */
function traded(cites: Citation[]): string {
  const byCode = new Map(cites.map((c) => [c.code, c.action]))
  const sold = [...byCode.values()].filter((a) => a === 'SELL').length
  const bought = [...byCode.values()].filter((a) => a === 'BUY').length
  if (sold + bought === 0) return byCode.size === 1 ? 'They did not trade.' : 'None of them traded.'
  const parts = [sold && `${sold} sold`, bought && `${bought} bought`].filter(Boolean)
  return `Of them, ${parts.join(' and ')}.`
}

function MarginNote({ c }: { c: Citation }) {
  return (
    <div className="flex flex-col gap-1">
      {c.action !== 'HOLD' && (
        <span className="num self-start rounded bg-terracotta-deep px-1.5 py-0.5 text-[10px] font-semibold tracking-[0.06em] text-paper">
          {c.action === 'SELL' ? 'SOLD' : 'BOUGHT'}
          {c.orderSource !== 'decision' && ` · ${c.orderSource}`}
        </span>
      )}
      <p className="font-hand text-[20px] leading-[1.15]" style={{ color: noteInk(c.archetype) }}>
        “{c.note}”
      </p>
      <p className="num text-[11px] text-ink-soft">
        {c.code} · {archetypeLabel(c.archetype).toLowerCase()} · <b>{c.action === 'HOLD' ? 'held' : c.action === 'SELL' ? 'sold' : 'bought'}</b>
      </p>
    </div>
  )
}

function SecondaryStory({ story, roster }: { story: Story; roster: Person[] | null }) {
  const { headline, deck, body } = sectionLayout(story.text, story.stored)
  const preview = deck ?? body.find((p) => !isSubhead(p)) ?? null
  const [note] = marginNotes(story.cites, 1)
  return (
    <article id={story.id} className="flex min-w-0 scroll-mt-28 flex-col gap-2.5 border-b border-hair py-5">
      <Kicker id={story.id} extra={story.quoters.length > 0 ? `quoted by ${story.quoters.length}` : undefined} />
      <h3 className="text-[23px] font-bold leading-[1.1]">
        <Inline text={headline} />
      </h3>
      {preview && (
        <p className="line-clamp-4 font-display text-[15px] leading-normal">
          <Inline text={preview} />
        </p>
      )}
      {note && (
        <div className="border-l-2 border-dotted pl-3" style={{ borderColor: archetypeHex(note.archetype) }}>
          <MarginNote c={note} />
        </div>
      )}
      {body.length > 0 && (
        <details>
          <summary className="num cursor-pointer py-1.5 text-[11px] uppercase tracking-wider text-signature">Read the full section</summary>
          <div className="mt-2 space-y-2.5 font-display text-[15px] leading-relaxed">
            {body.map((para, i) => (
              <p key={i} className="whitespace-pre-line">
                <Inline text={para} />
              </p>
            ))}
          </div>
        </details>
      )}
      {roster && <ReadershipStrip id={story.id} roster={roster} quoted={story.quoters} />}
    </article>
  )
}

function FrontPage({ items, cites, roster }: { items: { headline: string; text: string }[]; cites: Citation[]; roster: Person[] | null }) {
  const top = items.slice(0, 6)
  const rest = items.slice(6)
  return (
    <aside id={FRONT} aria-label="Front page" className="flex min-w-0 flex-[1_1_320px] scroll-mt-28 flex-col gap-3 pt-6 lg:pl-7 lg:pt-0">
      <p className="num border-b-2 border-ink pb-1.5 text-[11px] font-semibold uppercase tracking-[0.08em]">Front page · {items.length} items</p>
      {top.map((it, i) => (
        <div key={i}>
          <p className="font-display text-[16.5px] font-light leading-tight">{it.headline}</p>
          <p className="mt-1 line-clamp-3 text-[13.5px] leading-snug text-ink-soft">{it.text}</p>
        </div>
      ))}
      {rest.length > 0 && (
        <details>
          <summary className="num cursor-pointer py-1.5 text-[11px] uppercase tracking-wider text-signature">All {items.length} front-page items</summary>
          <div className="mt-2 space-y-3">
            {rest.map((it, i) => (
              <div key={i}>
                <p className="font-display text-[15.5px] font-light leading-tight">{it.headline}</p>
                <p className="mt-1 text-[13.5px] leading-snug text-ink-soft">{it.text}</p>
              </div>
            ))}
          </div>
        </details>
      )}
      {roster && <ReadershipStrip id={FRONT} roster={roster} quoted={quoters(cites)} />}
    </aside>
  )
}

/* ---------- readers ---------- */

function ReadershipStrip({ id, roster, quoted, size = 'sm' }: { id: string; roster: Person[]; quoted: string[]; size?: 'sm' | 'lg' }) {
  const full = roster.filter((p) => p.reads[id] === 'full').length
  const heads = roster.filter((p) => p.reads[id] === 'headlines').length
  const dot = size === 'lg' ? 'size-[11px]' : 'size-2'
  const wrap = size === 'lg' ? 'rounded-none border border-hair bg-panel px-3.5 py-3' : 'pt-1'
  return (
    <div className={`flex flex-wrap items-center gap-x-4 gap-y-2 ${wrap}`}>
      <div className="flex max-w-[440px] flex-wrap gap-1" role="img" aria-label={`${full} read ${sectionLabel(id)} in full, ${heads} read the headlines, ${quoted.length} quoted it`}>
        {roster.map((p) => {
          const r = p.reads[id]
          const c = archetypeHex(p.archetype)
          const q = quoted.includes(p.code)
          return (
            <span
              key={p.code}
              title={`${p.code} · ${r === 'full' ? 'read it in full' : r === 'headlines' ? 'read the headlines' : 'not in their reading map'}${q ? ' · quoted it' : ''}`}
              className={`${dot} inline-block rounded-full border-2`}
              style={{
                background: r === 'full' ? c : r === 'headlines' ? 'transparent' : 'var(--color-panel-2)',
                borderColor: r ? c : 'var(--color-panel-2)',
                boxShadow: q ? '0 0 0 2px var(--color-bg), 0 0 0 3px var(--color-ink)' : undefined,
              }}
            />
          )
        })}
      </div>
      <span className="text-[12.5px] text-ink-soft">
        <b className="text-ink">{full}</b> in full · <b className="text-ink">{heads}</b> headlines only · <b className="text-ink">{quoted.length}</b> quoted it
      </span>
    </div>
  )
}

function Legend() {
  return (
    <div className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-hair pt-3 text-xs text-ink-soft">
      <span className="inline-flex items-center gap-1.5"><span className="inline-block size-2.5 rounded-full bg-sea" />read in full</span>
      <span className="inline-flex items-center gap-1.5"><span className="inline-block size-2.5 rounded-full border-2 border-sea" />headlines only</span>
      <span className="inline-flex items-center gap-1.5"><span className="inline-block size-2.5 rounded-full bg-sea shadow-[0_0_0_2px_var(--color-bg),0_0_0_3px_var(--color-ink)]" />quoted it as evidence</span>
      <span className="inline-flex items-center gap-1.5"><span className="inline-block size-2.5 rounded-full bg-panel-2" />not in their reading map</span>
      <span className="inline-flex flex-wrap items-center gap-x-3 gap-y-1">
        {ARCHETYPES.map((a) => (
          <span key={a.id} className="inline-flex items-center gap-1">
            <span className="inline-block size-2.5 rounded-full" style={{ background: archetypeHex(a.id) }} />
            {a.label}
          </span>
        ))}
      </span>
    </div>
  )
}

function SaidVsDid({ day }: { day: CrowdDay }) {
  const { href } = usePopulation()
  const r = readersSummary(day)
  const share = (k: number) => `${r.n ? (k / r.n) * 100 : 0}%`
  const lead =
    r.bearish >= r.bullish
      ? `${r.bearish} read the day bearish, ${r.bullish} bullish.`
      : `${r.bullish} read the day bullish, ${r.bearish} bearish.`
  const did =
    r.sold + r.bought === 0
      ? 'Nobody traded.'
      : `${r.sold} sold${r.soldByRule ? ` (${r.soldByRule} by a rule set beforehand)` : ''} and ${r.bought} bought${r.boughtByRule ? ` (${r.boughtByRule} by a rule)` : ''}.`
  return (
    <section aria-label="What the readers did" className="mt-8 flex flex-wrap items-center gap-6 bg-black p-6 text-paper sm:p-7">
      <div className="flex flex-[1_1_320px] flex-col gap-2">
        <p className="num text-[11px] uppercase tracking-[0.08em] text-sea-light">What {r.n} readers did with this paper</p>
        <p className="font-display text-[26px] font-light leading-tight sm:text-[30px]">
          {lead} {did}
        </p>
      </div>
      <div className="flex flex-[1_1_360px] flex-col gap-3">
        <div>
          <p className="text-[12.5px] text-paper-dim">
            What they said · bearish {r.bearish} · bullish {r.bullish} · unclear {r.unclear} · no read {r.noRead}
          </p>
          <span className="mt-1.5 flex h-3 overflow-hidden rounded-full bg-[#3a5d70]">
            <span className="bg-terracotta" style={{ width: share(r.bearish) }} />
            <span className="bg-paper" style={{ width: share(r.bullish) }} />
            <span className="bg-saffron" style={{ width: share(r.unclear) }} />
          </span>
        </div>
        <div>
          <p className="text-[12.5px] text-paper-dim">
            What they did · sold {r.sold} · bought {r.bought} · held {r.held} · asleep {r.asleep}
          </p>
          <span className="mt-1.5 flex h-3 overflow-hidden rounded-full bg-[#3a5d70]">
            <span className="bg-terracotta" style={{ width: share(r.sold) }} />
            <span className="bg-paper" style={{ width: share(r.bought) }} />
          </span>
        </div>
        <Link
          to={href('/today', { date: day.run.simulation_date })}
          className="mt-1 inline-flex min-h-11 items-center gap-2 self-start rounded-full bg-saffron px-5 text-sm font-semibold text-ink hover:bg-paper"
        >
          See the whole run <ArrowRight size={16} />
        </Link>
      </div>
    </section>
  )
}

/* ---------- a day before the paper ---------- */

function WireDay({ paper, day, people }: { paper: Paper; day: CrowdDay; people: People | null }) {
  const cites = useMemo(() => citationsBySection(day), [day])
  const roster = people && people.population === day.run.population_id ? people.people : null
  const order = paperSections(paper.digest).map((s) => s.id)
  const items = order
    .filter((id) => paper.digest[id])
    .map((id) => ({ id, text: paper.digest[id] as string, cites: cites.get(id) ?? [], quoters: quoters(cites.get(id)) }))
    .sort((a, b) => b.quoters.length - a.quoters.length || order.indexOf(a.id) - order.indexOf(b.id))
  const empty = order.filter((id) => !paper.digest[id])
  return (
    <>
      <p className="mt-6 max-w-3xl text-sm leading-relaxed text-ink-soft">
        Before {shortDate(MORNING_PAPER_SINCE)} there was no newspaper yet. Each reader got a wire briefing: short notes in up
        to six sections, printed here as stored, most-quoted first.
      </p>
      <div className="mt-5 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {items.map((it) => {
          const [note] = marginNotes(it.cites, 1)
          return (
            <article key={it.id} id={it.id} className="flex scroll-mt-28 flex-col gap-3 border-t-4 border-ink bg-panel px-4 pb-4 pt-3">
              <p className="num flex flex-wrap justify-between gap-2 text-[11px] font-semibold uppercase tracking-[0.08em]">
                <span className="text-signature">{sectionLabel(it.id)}</span>
                <span className="text-ink-faint">{it.quoters.length > 0 ? `quoted by ${it.quoters.length}` : 'not quoted'}</span>
              </p>
              <p className="num whitespace-pre-line text-[13.5px] leading-relaxed text-ink">{it.text.replace(/\*\*/g, '')}</p>
              {note && (
                <div className="border-l-2 border-dotted pl-3" style={{ borderColor: archetypeHex(note.archetype) }}>
                  <MarginNote c={note} />
                </div>
              )}
              {roster && <ReadershipStrip id={it.id} roster={roster} quoted={it.quoters} />}
            </article>
          )
        })}
      </div>
      {empty.length > 0 && (
        <p className="num mt-4 text-xs text-ink-faint">Empty that day: {empty.map(sectionLabel).join(', ')}.</p>
      )}
      {roster && <Legend />}
      <SaidVsDid day={day} />
    </>
  )
}

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
const VERDICT_BG: Record<string, string> = { bullish: 'var(--color-sea)', bearish: 'var(--color-terracotta-deep)', neutral: '#c9c2b6' }

/** Back issues by month, newest first: one row per month with the crowd's verdict for
 *  each day as a strip; the month of the selected issue opens to a calendar. */
function BackIssues({ dates, selected, verdicts }: { dates: string[]; selected: string | null; verdicts: Map<string, string> }) {
  const editions = useMemo(() => dates.filter((d) => !isWire(d)), [dates])
  const months = useMemo(() => {
    const by = new Map<string, string[]>()
    for (const d of dates) {
      const k = d.slice(0, 7)
      by.set(k, [...(by.get(k) ?? []), d])
    }
    return [...by.entries()].sort((a, b) => (a[0] < b[0] ? 1 : -1))
  }, [dates])
  const openKey = (selected ?? dates[dates.length - 1] ?? '').slice(0, 7)
  return (
    <section id="back-issues" aria-label="Back issues" className="mt-12 scroll-mt-28">
      <h2 className="border-b-2 border-ink pb-2 text-2xl">Back issues</h2>
      <p className="mt-2.5 flex flex-wrap gap-x-5 gap-y-1 text-[13px] text-ink-soft">
        {(['bullish', 'bearish', 'neutral'] as const).map((v) => (
          <span key={v} className="inline-flex items-center gap-1.5">
            <i className="inline-block h-3 w-2.5" style={{ background: VERDICT_BG[v] }} aria-hidden />
            {v}
          </span>
        ))}
        <span>· the crowd’s verdict on each day</span>
      </p>
      <div className="mt-1.5">
        {months.map(([k, ds]) => (
          <MonthRow key={k} monthKey={k} days={ds} open={k === openKey} selected={selected} verdicts={verdicts} editions={editions} />
        ))}
      </div>
    </section>
  )
}

function MonthRow({ monthKey, days, open, selected, verdicts, editions }: { monthKey: string; days: string[]; open: boolean; selected: string | null; verdicts: Map<string, string>; editions: string[] }) {
  const { href } = usePopulation()
  const y = Number(monthKey.slice(0, 4))
  const m = Number(monthKey.slice(5, 7))
  const count = (v: string) => days.filter((d) => verdicts.get(d) === v).length
  const wires = days.filter(isWire).length
  const lead = (new Date(Date.UTC(y, m - 1, 1)).getUTCDay() + 6) % 7
  const len = new Date(Date.UTC(y, m, 0)).getUTCDate()
  const stored = new Set(days)
  return (
    <details open={open} className="group border-b border-line">
      <summary className="grid min-h-16 cursor-pointer list-none grid-cols-[minmax(0,1fr)_auto] items-center gap-x-6 gap-y-1.5 py-2.5 sm:grid-cols-[200px_minmax(0,1fr)_auto]">
        <span className="font-display text-[22px]">
          {MONTHS[m - 1]} {y}
        </span>
        <span className="col-span-2 row-start-2 flex min-w-0 flex-col gap-1.5 sm:col-span-1 sm:row-start-auto">
          <span className="flex flex-wrap gap-0.5" aria-hidden>
            {days.map((d) => (
              <span key={d} className="h-4 w-2.5" style={{ background: VERDICT_BG[verdicts.get(d) ?? 'neutral'] }} />
            ))}
          </span>
          <span className="text-[13px] text-ink-soft">
            {days.length} papers · {count('bullish')} bullish · {count('bearish')} bearish{wires > 0 ? ` · ${wires === days.length ? '' : `${wires} `}wire briefings` : ''}
          </span>
        </span>
        <span className="label-caps inline-flex items-center gap-1.5 whitespace-nowrap text-sea">
          <span className="group-open:hidden">Open</span>
          <span className="hidden group-open:inline">Close</span>
          <ChevronDown size={14} aria-hidden className="transition-transform group-open:rotate-180" />
        </span>
      </summary>
      <div className="grid grid-cols-7 gap-1.5 pb-5 pt-1">
        {WEEKDAYS.map((w) => (
          <span key={w} className="num text-center text-[11px] text-ink-faint">
            {w}
          </span>
        ))}
        {Array.from({ length: lead }, (_, i) => (
          <span key={`lead-${i}`} />
        ))}
        {Array.from({ length: len }, (_, i) => {
          const d = `${monthKey}-${String(i + 1).padStart(2, '0')}`
          if (!stored.has(d)) return <span key={d} />
          const current = d === selected
          const no = editions.indexOf(d)
          return (
            <Link
              key={d}
              to={href('/newspaper', { date: d })}
              aria-current={current ? 'page' : undefined}
              aria-label={`${shortDate(d)}${no >= 0 ? `, No. ${no + 1}` : ', wire briefing'}`}
              className={`flex min-h-11 flex-col border px-2 py-1.5 transition-colors ${current ? 'border-ink bg-ink text-paper' : 'border-hair bg-panel hover:border-ink'}`}
              style={{ borderLeft: `4px solid ${VERDICT_BG[verdicts.get(d) ?? 'neutral']}` }}
            >
              <span className="font-display text-[15px] leading-tight">{i + 1}</span>
              <span className="num text-[10px] uppercase tracking-wider opacity-70">{no >= 0 ? `No. ${no + 1}` : 'wire'}</span>
            </Link>
          )
        })}
      </div>
    </details>
  )
}
