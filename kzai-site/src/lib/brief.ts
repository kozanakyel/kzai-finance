import { NEWSPAPER_SECTIONS, type CrowdDay, type CrowdRecord, type CrowdRun, type Newspaper } from './api.ts'
import { citationsBySection, coverStory, quoters } from './newspaper.ts'

/** The paper sections an edition may cite, as Kirke's editor receives them (SECTIONS in
 *  kirke/app/workflows/deterministic/daily_mail/field_notes.py). */
const EDITOR_SECTIONS = ['front_page','coin_news','markets','macro_economic','geopolitical_global']

export function citedSections(sections: unknown): Record<string,number> {
  return Object.fromEntries(Object.entries(sections ?? {}).filter(([s,n]) =>
    EDITOR_SECTIONS.includes(s) && Number.isSafeInteger(n) && n>=0))
}

export type Edition = { symbol: string; date: string; population: string; run_id: string; headline: string; dek: string; sections: Record<string,number> }
export type Close = Pick<CrowdRun,'symbol'|'simulation_date'|'population_id'|'run_id'|'heads_buy'|'heads_sell'|'heads_hold'|'heads_asleep'|'flow_ratio'|'verdict'|'verdict_margin'>
export type Activity = {
  run: Close
  people: Pick<CrowdDay['people'][number],'code'|'action'|'order_source'|'outlook_tomorrow'>[]
  messages: Pick<CrowdDay['messages'][number],'kind'|'from'|'to'>[]
  flow_split?: {own: {n_buys:number; n_sells:number}} | null
}
export type Series = { record: Pick<CrowdRecord['record'],'population_id'>; equity: Pick<CrowdRecord['equity'],'dates'|'flow_ratios'> }
/** The day's paper in short: stored headlines by section, and readers' own words.
 *  A reader cites a section, never one story, so a comment carries section ids only.
 *  `front` is the story the day's illustration is drawn from: null when the paper has none,
 *  absent on a projection stored before the site kept it. */
export type PaperBrief = {
  front?: string | null
  news: { section: string; headline: string; cited: number }[]
  comments: { code: string; sections: string[]; note: string }[]
}
export type Brief = { run: Close; data?: Activity; record?: Series; note?: Edition; paper?: PaperBrief }

export function matches(e: Edition | null | undefined, run?: Close) {
  return !!(e && run && e.symbol===run.symbol && e.date===run.simulation_date && e.population===run.population_id &&
    e.run_id && e.run_id===run.run_id && typeof e.headline==='string' && typeof e.dek==='string')
}

const MAX_COMMENTS = 3

/** The three most cited sections that have a stored headline, and the coin's own news when it is
 *  not among them. Comments follow one rule, never a hand pick: traders first, then person code,
 *  one person per temperament. Nothing is rewritten and a missing headline is left out. */
export function paperBrief(day: CrowdDay, paper: Newspaper): PaperBrief | undefined {
  if (paper.date !== day.run.simulation_date) return
  const cites = citationsBySection(day)
  const printed = NEWSPAPER_SECTIONS.map(s => s.id).filter(id => paper.digest[id])
  const ranked = printed.flatMap(section => {
    const headline = paper.headlines?.[section]?.headline
    return headline ? [{ section, headline, cited: quoters(cites.get(section)).length }] : []
  }).sort((a, b) => b.cited - a.cited)
  const news = ranked.filter((item, i) => i < 3 || item.section === 'coin_news')
  const rank = (action: string) => action === 'HOLD' ? 1 : 0
  const seen = new Set<string>()
  const comments = [...day.people]
    .sort((a, b) => rank(a.action) - rank(b.action) || a.code.localeCompare(b.code))
    .flatMap(({ code, archetype, read_note: note }) => {
      const sections = printed.filter(id => quoters(cites.get(id)).includes(code))
      if (!note || !sections.length || seen.has(archetype)) return []
      seen.add(archetype)
      return [{ code, sections, note }]
    }).slice(0, MAX_COMMENTS)
  const front = coverStory(paper)?.headline ?? null
  return front || news.length || comments.length ? { front, news, comments } : undefined
}

// Rebuild the paper field by field, like the rest of the projection.
function checkedPaper(paper: PaperBrief | undefined, codes: Set<string>): PaperBrief | undefined {
  if (!paper || !Array.isArray(paper.news) || !Array.isArray(paper.comments)) return
  const known = (id: unknown) => NEWSPAPER_SECTIONS.some(s => s.id === id)
  const news = paper.news.filter(n => known(n.section) && typeof n.headline === 'string' && n.headline.length <= 300 &&
    Number.isSafeInteger(n.cited) && n.cited >= 0).map(({ section, headline, cited }) => ({ section, headline, cited }))
  const comments = paper.comments.filter(c => codes.has(c.code) && typeof c.note === 'string' && c.note.length <= 1000 &&
    Array.isArray(c.sections) && c.sections.length > 0 && c.sections.every(known))
    .map(({ code, sections, note }) => ({ code, sections, note }))
  const front = paper.front === undefined || (typeof paper.front === 'string' && paper.front.length <= 300) ? paper.front : null
  return front || news.length || comments.length ? { front, news: news.slice(0, 4), comments: comments.slice(0, MAX_COMMENTS) } : undefined
}

// A small public projection. No message bodies, wallet rows, prompts or raw day payloads.
export function project(symbol:string, date:string, input?: Brief): Brief | undefined {
  try {
    if (!input) return
    const { run:r, data:d, record, note, paper } = input
    const { simulation_date,population_id,run_id,heads_buy,heads_sell,heads_hold,heads_asleep,flow_ratio,verdict,verdict_margin } = r
    if (r.symbol!==symbol || simulation_date!==date || !run_id || typeof run_id!=='string' ||
      typeof population_id!=='string' || ![flow_ratio,verdict_margin].every(Number.isFinite) ||
      ![heads_buy,heads_sell,heads_hold,heads_asleep].every(n=>Number.isSafeInteger(n)&&n>=0) ||
      !['bullish','bearish','neutral'].includes(verdict)) return
    const run = {symbol,simulation_date,population_id,run_id,heads_buy,heads_sell,heads_hold,heads_asleep,flow_ratio,verdict,verdict_margin}
    const result:Brief = {run}
    if (matches(note,run) && note) {
      const {headline,dek} = note
      result.note = {symbol,date,population:population_id,run_id,headline,dek,sections:citedSections(note.sections)}
    }
    if (d && d.run.symbol===symbol && d.run.simulation_date===date && d.run.run_id===run_id &&
        d.run.population_id===population_id && d.people.length===heads_buy+heads_sell+heads_hold && d.people.length<=100) {
      const own = d.flow_split?.own
      const people = d.people.map(({code,action,order_source,outlook_tomorrow})=>({code,action,order_source,outlook_tomorrow}))
      const codes = new Set(people.map(p=>p.code))
      const messages = d.messages.filter(m=>m.kind==='dm' && m.to && codes.has(m.to) && codes.has(m.from))
        .map(({kind,from,to})=>({kind,from,to}))
      if (people.every(p=>typeof p.code==='string' && ['HOLD','SELL','BUY'].includes(p.action) &&
          ['decision','asleep','schedule','reflex'].includes(p.order_source) &&
          (p.outlook_tomorrow==null || ['up','down','flat','unsure','not_my_horizon'].includes(p.outlook_tomorrow)))) {
        result.data = {run,people,messages,flow_split:own && Number.isInteger(own.n_buys) && Number.isInteger(own.n_sells)
          ? {own:{n_buys:own.n_buys,n_sells:own.n_sells}} : null}
        const page = checkedPaper(paper, codes)
        if (page) result.paper = page
      }
    }
    const eq = record?.equity
    if (record?.record.population_id===population_id && eq?.flow_ratios && eq.dates.length===eq.flow_ratios.length &&
        eq.dates.every(v=>typeof v==='string') && eq.flow_ratios.every(Number.isFinite)) {
      result.record={record:{population_id},equity:{dates:eq.dates.slice(-30),flow_ratios:eq.flow_ratios.slice(-30)}}
    }
    return result
  } catch { return }
}
