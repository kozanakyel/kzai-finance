import * as React from 'react'
import { COINS, type Coin } from '../../lib/coins'
import { counts, reading } from '../../lib/field'
import type { Brief, Activity, Series, Close } from '../../lib/brief'

const red = '#af4025', sea = '#00746b', gray = '#a6b6aa'
const pct = (n: number) => (n > 0 ? '+' : '') + (100*n).toFixed(3) + '%'
const tone = (view: string | null | undefined) => view === 'down' ? red : view === 'up' ? sea : view ? gray : '#fff6ea'

function Circle({ day }: { day: Activity }) {
  const [selected, select] = React.useState('')
  const points = day.people.map((p, i) => {
    const a = i * 2 * Math.PI / day.people.length
    return { ...p, x: 150 + 133*Math.sin(a), y: 150 - 133*Math.cos(a) }
  })
  const edges = day.messages.filter(m => m.kind === 'dm').flatMap(m => {
    const a = points.find(p => p.code === m.from), b = points.find(p => p.code === m.to)
    return a && b ? [{a,b}] : []
  })
  const person = points.find(p => p.code === selected)
  const links = edges.filter(({a,b}) => a === person || b === person)
  return <figure>
    <svg viewBox="0 0 300 300" aria-label="Simulated investors and their direct messages">
      {[75,110,133].map(r => <circle key={r} cx="150" cy="150" r={r} stroke="#d9cdbd" strokeDasharray="2 4" fill="none"/>)}
      {edges.map(({a,b},i) => <path key={i} d={`M${a.x} ${a.y} Q150 150 ${b.x} ${b.y}`} fill="none" stroke={sea} opacity={!person || a===person || b===person ? .7 : .07}/>)}
      <circle cx="150" cy="150" r="52" stroke="#dacbb9" fill="#fff6ea"/>
      <text x="150" y="154" textAnchor="middle" fontFamily="Georgia,serif" fontSize={person ? 16 : 40}>{person?.code ?? points.length}</text>
      <text x="150" y="174" textAnchor="middle" fontSize="10">{person ? person.action : 'INVESTORS'}</text>
      {points.map(p => <circle key={p.code} role="button" tabIndex={0} aria-label={p.code} aria-pressed={person===p}
        onClick={() => select(person===p ? '' : p.code)}
        onKeyDown={e => { if (['Enter',' '].includes(e.key)) { e.preventDefault(); select(person===p ? '' : p.code) } }}
        cx={p.x} cy={p.y} r="9" fill={tone(p.outlook_tomorrow)} stroke="#173936" strokeWidth={person===p ? 3 : .5}/>)}
    </svg>
    <div className="fn-key"><span style={{color:red}}>● Down</span> · <span style={{color:sea}}>● Up</span> · <span>◉ Other</span> · ○ Unavailable</div>
    <figcaption aria-live="polite">{person ? <>{person.outlook_tomorrow?.replaceAll('_',' ') ?? 'No outlook'} · {links.map(({a,b}) => a===person ? 'To '+b.code : 'From '+a.code).join(' · ') || 'No direct messages'}</>
      : <>{edges.length} direct messages · Select a dot to follow an investor.</>}</figcaption>
  </figure>
}

function Bar({ values }: { values: number[] }) {
  return <div className="fn-bar" aria-hidden>{values.map((v,i) => v > 0 && <span key={i} style={{flex:v, background:[red,sea,gray,'#efe0d1'][i]}}/>)}</div>
}

function Behavior({ day }: { day: Activity }) {
  const { people, run, flow_split: split } = day
  const n = (v: string) => people.filter(p => p.outlook_tomorrow === v).length
  const down = n('down'), up = n('up'), other = n('flat') + n('unsure') + n('not_my_horizon')
  const missing = people.length - down - up - other
  const held = people.filter(p => p.action === 'HOLD' && p.order_source === 'decision').length
  const automatic = people.filter(p => ['reflex','schedule'].includes(p.order_source) && p.action !== 'HOLD').length
  return <div className="fn-pair">
    <div><b>01 / Tomorrow’s outlook</b><h2>{down} down, {up} up</h2>
      <Bar values={[down,up,other,missing]}/>
      <small>{n('unsure')} unsure · {n('flat')} flat · {n('not_my_horizon')} outside horizon · {missing} unavailable</small></div>
    <div><b>02 / Executed at the close</b><h2>{run.heads_buy} bought, {run.heads_sell} sold</h2>
      <Bar values={[run.heads_sell,run.heads_buy,held,run.heads_hold-held]}/>
      <small>{held} chose to hold · {run.heads_asleep} asleep · {automatic} automatic trades{split && <> · {split.own.n_buys} voluntary buys, {split.own.n_sells} voluntary sales</>}</small></div>
  </div>
}

function Flow({ run, record }: { run: Close; record?: Series }) {
  const [picked, pick] = React.useState('')
  const series = record?.record.population_id === run.population_id ? record.equity : undefined
  const ratios = series?.flow_ratios
  const history = series && ratios && ratios.length === series.dates.length ? series.dates.flatMap((date,i) =>
    date < run.simulation_date && Number.isFinite(ratios[i]) ? [{date, ratio:ratios[i]}] : []).slice(-29) : []
  const rows = [...history, {date:run.simulation_date, ratio:run.flow_ratio}]
  const current = rows.find(r => r.date === picked) ?? rows[rows.length-1]
  const peak = Math.max(...rows.map(r => Math.abs(r.ratio)), .000001)
  return <section className="fn-flow"><b>03 / Net capital flow</b>
    <h2>{pct(current.ratio)} of equity <small>{current.date} UTC</small></h2>
    {history.length > 0 && <><div className="fn-chart">{rows.map(({date,ratio}) =>
      <button key={date} aria-pressed={date===current.date} aria-label={date+' '+pct(ratio)} onClick={()=>pick(date)}>
        <span style={{height:Math.abs(ratio)/peak*49+'%', [ratio<0?'top':'bottom']:'50%', background:ratio<0?red:sea}}/>
      </button>)}</div>
      <small>{rows[0].date} · {rows.length} recorded closes · Teal for net buying, rust for net selling. Select a bar.</small></>}
    <details><summary>How sensitive is the label to the threshold?</summary>
      <p>Same recorded net flow, different thresholds. Values on the boundary stay neutral. No decisions are replayed.</p>
      {[.0025,.005,.01].map(m => {
        const c = counts(rows.map(r=>r.ratio),m)
        return <p key={m}><strong>±{100*m}% · {reading(current.ratio,m)}</strong> · Across {rows.length} closes, {c.bullish} bullish / {c.neutral} neutral / {c.bearish} bearish</p>
      })}
      <p>Official record for {run.simulation_date} · {run.verdict} at ±{run.verdict_margin*100}%.</p>
    </details>
  </section>
}

export function FieldView({coin,run,data,record,note,notice,choose}:Partial<Brief> & {coin:Coin;notice?:string;choose?:(id:string)=>void}) {
  const date=run?.simulation_date
  return <article className="fn">
    <nav aria-label="Field notes markets">{COINS.map(c=><a key={c.id} onClick={event=>{
        if (choose && !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) { event.preventDefault(); choose(c.id) }
      }} aria-current={coin.id===c.id?'page':undefined} href={'/?coin='+c.id}>{c.tick}</a>)}<i>Field Notes</i></nav>
    <div className="fn-lead"><div>
      <b>{coin.name} {date && ' / '+date+' UTC'}</b>
      <h1>{note?.headline ?? 'Inside the '+coin.name+' simulation'}</h1>
      <p>{note?.dek ?? (run ? 'At the close, '+run.heads_buy+' bought and '+run.heads_sell+' sold. These counts include automatic trades.' : 'Explore how simulated investors form beliefs, exchange information and trade under uncertainty.')}</p>
      {run && <aside>Each dot is a simulated investor. Colour shows tomorrow’s outlook. Lines trace direct messages.</aside>}
      {note && Object.entries(note.sections).map(([s,n])=><small key={s}>{n} cited the {s.replaceAll('_',' ')} section. </small>)}
      {date && <p className="fn-links"><a href={`/newspaper?coin=${coin.id}&date=${date}`}>Read the paper ↗</a> · <a href={`/today?coin=${coin.id}&date=${date}`}>Daily record ↗</a></p>}
    </div>
    {data ? <Circle key={date} day={data}/> : <i>{notice ?? (run ? 'Loading investors…' : 'A behavioral finance lab')}</i>}</div>
    {data && notice && <p role="status">{notice}</p>}
    {data && <Behavior day={data}/>}
    {run && Number.isFinite(run.flow_ratio) && <Flow key={date} run={run} record={record}/>}
  </article>
}
