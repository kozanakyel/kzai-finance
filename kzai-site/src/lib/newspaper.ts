/**
 * How the Newspaper page lays out a stored paper. Nothing here writes or
 * rewrites paper text: headlines are the first line or sentence of a stored
 * section, the order comes from how many people quoted each section as
 * evidence for their own decision, and margin notes are the people's own
 * stored reasons, picked by a fixed rule.
 */
import type { Action, CrowdDay, Newspaper, PersonDay, SectionHeadline } from './api'

const PAGE_PREFIX = 'my_pages.'
/** Things a person's pages hold that are not the paper. */
const NOT_THE_PAPER = new Set(['my_day_so_far'])

/** One person quoting one section of the paper as evidence. */
export type Citation = {
  code: string
  archetype: string
  action: Action
  orderSource: PersonDay['order_source']
  quote: string
  /** Their own stored reason for the day's read. */
  note: string | null
}

/** Every quote from the paper on a day, grouped by section id. */
export function citationsBySection(day: CrowdDay): Map<string, Citation[]> {
  const out = new Map<string, Citation[]>()
  for (const p of day.people) {
    for (const e of p.evidence ?? []) {
      if (!e.source?.startsWith(PAGE_PREFIX) || !e.quote) continue
      const section = e.source.slice(PAGE_PREFIX.length)
      if (NOT_THE_PAPER.has(section)) continue
      const list = out.get(section) ?? []
      list.push({
        code: p.code,
        archetype: p.archetype,
        action: p.action,
        orderSource: p.order_source,
        quote: e.quote,
        note: p.read_note || p.journal || null,
      })
      out.set(section, list)
    }
  }
  return out
}

/** How many different people quoted a section. */
export function quoters(cites: Citation[] | undefined): string[] {
  return [...new Set((cites ?? []).map((c) => c.code))]
}

/**
 * Margin notes for a section, at most `max`, one per person. The rule:
 * people who traded come first (sells, then buys), then everyone else who
 * quoted the section; ties keep the person-code order. Never picked by hand.
 */
export function marginNotes(cites: Citation[] | undefined, max: number): Citation[] {
  const rank = (a: Action) => (a === 'SELL' ? 0 : a === 'BUY' ? 1 : 2)
  const seen = new Set<string>()
  return [...(cites ?? [])]
    .filter((c) => c.note)
    .sort((a, b) => rank(a.action) - rank(b.action) || a.code.localeCompare(b.code))
    .filter((c) => (seen.has(c.code) ? false : (seen.add(c.code), true)))
    .slice(0, max)
}

/* ---------- reading the stored text ---------- */

/** Short words that end in a full stop without ending the sentence. */
const ABBREVIATIONS = new Set([
  'u.s', 'u.k', 'e.u', 'sen', 'rep', 'gov', 'mr', 'mrs', 'ms', 'dr', 'st', 'no', 'vs', 'e.g', 'i.e', 'inc', 'corp', 'co', 'ltd', 'jr',
  'jan', 'feb', 'mar', 'apr', 'jun', 'jul', 'aug', 'sep', 'sept', 'oct', 'nov', 'dec',
])

/** Split one paragraph into sentences without breaking "U.S." or "Nov. 9". */
export function sentences(paragraph: string): string[] {
  const out: string[] = []
  let start = 0
  const re = /[.!?]["”’)\]]*\s+(?=["“([]?[A-Z0-9$])/g
  let m: RegExpExecArray | null
  while ((m = re.exec(paragraph))) {
    const before = paragraph.slice(start, m.index).split(/\s+/).pop()?.toLowerCase().replace(/^["“(]/, '') ?? ''
    if (ABBREVIATIONS.has(before) || /^[a-z]$/.test(before)) continue
    const end = m.index + m[0].trimEnd().length
    out.push(paragraph.slice(start, end).trim())
    start = m.index + m[0].length
  }
  const rest = paragraph.slice(start).trim()
  if (rest) out.push(rest)
  return out
}

export function paragraphs(text: string): string[] {
  return text
    .split(/\n\s*\n/)
    .map((p) => p.trim())
    .filter(Boolean)
}

const BOLD_LINE = /^\*\*(.+)\*\*$/

/**
 * A section's headline and the text under it. A section that opens with a
 * bold line uses that line; otherwise the headline is the first sentence.
 * The body is everything after it, unchanged.
 */
export function splitSection(text: string): { headline: string; body: string[] } {
  const paras = paragraphs(text)
  if (paras.length === 0) return { headline: '', body: [] }
  const first = paras[0]
  const bold = first.match(BOLD_LINE)
  if (bold) return { headline: bold[1].trim(), body: paras.slice(1) }
  const [lead, ...rest] = sentences(first)
  const remainder = rest.join(' ').trim()
  return { headline: lead, body: remainder ? [remainder, ...paras.slice(1)] : paras.slice(1) }
}

/**
 * What a section prints as: its stored headline and deck when the paper has
 * one, with the whole text under it; otherwise its own first line or
 * sentence as the headline (splitSection) and no deck.
 */
export function sectionLayout(
  text: string,
  stored: SectionHeadline | null | undefined,
): { headline: string; deck: string | null; body: string[]; stored: boolean } {
  if (stored?.headline) return { headline: stored.headline, deck: stored.deck, body: paragraphs(text), stored: true }
  const { headline, body } = splitSection(text)
  return { headline, deck: null, body, stored: false }
}

/** The front-page story the day's illustration is drawn from: the stored headline, or the first
 *  item when the headline check failed. Same rule as .github/scripts/morning_cover.py. */
export function coverStory({ headlines, digest }: Pick<Newspaper, 'headlines' | 'digest'>): SectionHeadline | null {
  if (headlines?.front_page?.headline) return headlines.front_page
  const first = digest.front_page?.trim().split('\n\n')[0].split(' [')[0].replaceAll('**', '').trim()
  if (!first) return null
  const end = first.indexOf('. ')
  return end < 0 ? { headline: first, deck: null } : { headline: first.slice(0, end), deck: first.slice(end + 2) }
}

/** Front-page items: a headline line, then its text, one item per block. */
export function frontPageItems(text: string): { headline: string; text: string }[] {
  return paragraphs(text).map((block) => {
    const [head, ...rest] = block.split('\n')
    return { headline: head.replace(/\*\*/g, '').trim(), text: rest.join(' ').trim() }
  })
}

const norm = (s: string) =>
  s
    .toLowerCase()
    .replace(/[“”"’']/g, '')
    .replace(/[–—]/g, '-')
    .replace(/\s+/g, ' ')
    .replace(/[.,;:!?\s]+$/, '')
    .trim()

/**
 * The sentence of a section that the most people quoted, if two or more
 * did. A quote counts for a sentence when one holds the other, so a quote
 * of half a sentence still counts for the whole one.
 */
export function mostQuotedSentence(text: string, cites: Citation[] | undefined): { sentence: string; codes: string[] } | null {
  if (!cites || cites.length === 0) return null
  let best: { sentence: string; codes: string[] } | null = null
  for (const para of paragraphs(text)) {
    for (const s of sentences(para.replace(/\*\*/g, ''))) {
      const ns = norm(s)
      if (ns.length < 12) continue
      const codes = [
        ...new Set(cites.filter((c) => {
          const nq = norm(c.quote)
          return nq.length >= 12 && (ns.includes(nq) || nq.includes(ns))
        }).map((c) => c.code)),
      ]
      if (codes.length >= 2 && (!best || codes.length > best.codes.length)) best = { sentence: s, codes }
    }
  }
  return best
}

/* ---------- what the readers did ---------- */

export function readersSummary(day: CrowdDay) {
  const people = day.people
  const awake = people.filter((p) => !p.asleep)
  const sold = people.filter((p) => p.action === 'SELL')
  const bought = people.filter((p) => p.action === 'BUY')
  return {
    n: people.length,
    awake: awake.length,
    asleep: people.length - awake.length,
    spoke: new Set(day.messages.map((m) => m.from)).size,
    bearish: people.filter((p) => p.read === 'bearish').length,
    bullish: people.filter((p) => p.read === 'bullish').length,
    unclear: people.filter((p) => p.read === 'unclear').length,
    noRead: people.filter((p) => !p.read).length,
    sold: sold.length,
    soldByRule: sold.filter((p) => p.order_source !== 'decision').length,
    bought: bought.length,
    boughtByRule: bought.filter((p) => p.order_source !== 'decision').length,
    held: awake.filter((p) => p.action === 'HOLD').length,
  }
}
