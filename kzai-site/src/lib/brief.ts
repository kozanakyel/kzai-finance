import type { CrowdDay, CrowdRecord, CrowdRun } from './api'

export type Edition = { symbol: string; date: string; population: string; run_id: string; headline: string; dek: string; sections: Record<string,number> }
export type Close = Pick<CrowdRun,'symbol'|'simulation_date'|'population_id'|'run_id'|'heads_buy'|'heads_sell'|'heads_hold'|'heads_asleep'|'flow_ratio'|'verdict'|'verdict_margin'>
export type Activity = {
  run: Close
  people: Pick<CrowdDay['people'][number],'code'|'action'|'order_source'|'outlook_tomorrow'>[]
  messages: Pick<CrowdDay['messages'][number],'kind'|'from'|'to'>[]
  flow_split?: {own: {n_buys:number; n_sells:number}} | null
}
export type Series = { record: Pick<CrowdRecord['record'],'population_id'>; equity: Pick<CrowdRecord['equity'],'dates'|'flow_ratios'> }
export type Brief = { run: Close; data?: Activity; record?: Series; note?: Edition }

export function matches(e: Edition | null | undefined, run?: Close) {
  return !!(e && run && e.symbol===run.symbol && e.date===run.simulation_date && e.population===run.population_id &&
    e.run_id && e.run_id===run.run_id && typeof e.headline==='string' && typeof e.dek==='string')
}

// A small public projection. No message bodies, wallet rows, prompts or raw day payloads.
export function project(symbol:string, date:string, input?: Brief): Brief | undefined {
  try {
    if (!input) return
    const { run:r, data:d, record, note } = input
    const { simulation_date,population_id,run_id,heads_buy,heads_sell,heads_hold,heads_asleep,flow_ratio,verdict,verdict_margin } = r
    if (r.symbol!==symbol || simulation_date!==date || !run_id || typeof run_id!=='string' ||
      typeof population_id!=='string' || ![flow_ratio,verdict_margin].every(Number.isFinite) ||
      ![heads_buy,heads_sell,heads_hold,heads_asleep].every(n=>Number.isSafeInteger(n)&&n>=0) ||
      !['bullish','bearish','neutral'].includes(verdict)) return
    const run = {symbol,simulation_date,population_id,run_id,heads_buy,heads_sell,heads_hold,heads_asleep,flow_ratio,verdict,verdict_margin}
    const result:Brief = {run}
    if (matches(note,run) && note) {
      const {headline,dek} = note
      const sections = Object.fromEntries(Object.entries(note.sections ?? {}).filter(([s,n]) =>
        ['coin_news','markets','macro_economic','geopolitical_global'].includes(s) && Number.isSafeInteger(n) && n>=0))
      result.note = {symbol,date,population:population_id,run_id,headline,dek,sections}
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
