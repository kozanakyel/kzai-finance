import { Cover } from '../Cover'
import * as React from 'react'
import { COINS, type Coin } from '../../lib/coins'
import { SECTION_LABEL } from '../../lib/api'
import { counts, flowOf, outlookOf, percent, reading, tradesOf } from '../../lib/field'
import type { Brief, Activity, Series, Close, PaperBrief } from '../../lib/brief'

const red = '#af4025', sea = '#00746b', gray = '#a6b6aa'
const section = (id: string) => SECTION_LABEL[id] ?? id.replaceAll('_',' ')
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

/** Three separate questions: what they expect, what they did, where the money went. */
function Today({ run, day, notice }: { run: Close; day?: Activity; notice?: string }) {
  const outlook = day && outlookOf(day.people), trades = tradesOf(run, day), flow = flowOf(run)
  return <section className="fn-pair" aria-label="The close in three parts">
    <div><b>Tomorrow’s outlook</b><h2>{outlook?.title ?? 'Not available'}</h2>
      {outlook ? <><Bar values={outlook.bar}/><small>{outlook.detail}</small></> : <small>{notice ?? 'Loading the investors’ answers…'}</small>}</div>
    <div><b>Today’s trades</b><h2>{trades.title}</h2>{trades.bar && <Bar values={trades.bar}/>}<small>{trades.detail}</small></div>
    <div><b>Net capital flow</b><h2>{flow.title}</h2><small>{flow.detail}</small></div>
  </section>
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
  return <section className="fn-flow"><b>Net flow, {history.length ? `last ${rows.length} closes` : 'recent closes'}</b>
    {history.length > 0 ? <>
      <p className="fn-pick" aria-live="polite">{percent(current.ratio)} of equity <small>{current.date} UTC</small></p>
      <div className="fn-chart">{rows.map(({date,ratio}) =>
      <button key={date} aria-pressed={date===current.date} aria-label={date+' '+percent(ratio)} onClick={()=>pick(date)}>
        <span style={{height:Math.abs(ratio)/peak*49+'%', [ratio<0?'top':'bottom']:'50%', background:ratio<0?red:sea}}/>
      </button>)}</div>
      <small>From {rows[0].date}. Teal is net buying, rust is net selling. Select a bar.</small></>
      : <p><small>Earlier closes are not available right now.</small></p>}
    <details><summary>How sensitive is the label to the threshold?</summary>
      <p>The official threshold is ±{run.verdict_margin*100}%. The other two only compare the same recorded flow after the fact. Values on the boundary stay neutral.</p>
      {[.0025,.005,.01].map(m => {
        const c = counts(rows.map(r=>r.ratio),m)
        return <p key={m}><strong>±{100*m}% · {reading(current.ratio,m)}</strong> · Across {rows.length} {rows.length === 1 ? 'close' : 'closes'}, {c.bullish} bullish / {c.neutral} neutral / {c.bearish} bearish</p>
      })}
      <p>Official record for {run.simulation_date} · {run.verdict} at ±{run.verdict_margin*100}%.</p>
    </details>
  </section>
}

const DID = { BUY: 'bought', SELL: 'sold', HOLD: 'held' }

/** Headlines on one side, readers' own words on the other. A reader cites a section, so a
 *  comment names its sections and is never set under one story. */
function Paper({ paper, day, query, notice }: { paper?: PaperBrief; day?: Activity; query: string; notice?: string }) {
  return <section className="fn-paper"><b>From the day’s paper</b>
    {!paper ? <p role="status"><small>{notice ?? 'The paper for this close is not available.'}</small></p> : <div>
      {paper.news.length > 0 && <div><h2>In the paper</h2><ul>{paper.news.map(n => <li key={n.section}>
        <small>{section(n.section)} · {n.cited ? 'section cited by '+n.cited : 'section not cited'}</small><h3>{n.headline}</h3></li>)}</ul></div>}
      {paper.comments.length > 0 && <div><h2>In their own words</h2>{paper.comments.map(c => {
        const person = day?.people.find(p => p.code === c.code)
        return <figure key={c.code}><blockquote>“{c.note}”</blockquote><figcaption><a href={`/today${query}&person=${c.code}`}>{c.code}</a>
          {person && ' · '+DID[person.action]}{person && person.action !== 'HOLD' && person.order_source !== 'decision' && ' automatically'}
          {' · cites '+c.sections.map(section).join(', ')}</figcaption></figure>
      })}</div>}
    </div>}
    <p className="fn-links"><a href={`/newspaper${query}`}>Read the whole paper ↗</a></p>
  </section>
}

export function FieldView({coin,run,data,record,note,paper,notice,paperNotice,choose}:Partial<Brief> & {coin:Coin;notice?:string;paperNotice?:string;choose?:(id:string)=>void}) {
  const date=run?.simulation_date
  const query=`?coin=${coin.id}&date=${date}`
  return <article className="fn">
    <nav aria-label="Field notes markets">{COINS.map(c=><a key={c.id} onClick={event=>{
        if (choose && !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) { event.preventDefault(); choose(c.id) }
      }} aria-current={coin.id===c.id?'page':undefined} href={'/?coin='+c.id}>{c.tick}</a>)}<i>Field Notes</i></nav>
    <div className="fn-lead"><div>
      <p className="fn-about">KZAI follows 38 simulated investors.</p>
      <b>{coin.name} {date && ' / '+date+' UTC'}</b>
      <h1>{note?.headline ?? 'Inside the '+coin.name+' simulation'}</h1>
      <p>{note?.dek ?? (!run ? 'Explore how simulated investors form beliefs, exchange information and trade under uncertainty.'
        : run.heads_buy+run.heads_sell === 0 ? 'Nobody traded at this close. Their views for tomorrow are below.'
        : 'At the close, '+run.heads_buy+' bought and '+run.heads_sell+' sold. These counts include automatic trades.')}</p>
      {note && Object.entries(note.sections).map(([s,n])=><small key={s}>{n} cited the {section(s)} section. </small>)}
      {date && <p className="fn-links"><a href={`/today${query}`}>Daily record ↗</a></p>}
    </div>
    {date && <Cover key={date} date={date} href={'/newspaper'+query} story={paper?.front}/>}</div>
    <div className="fn-lead fn-network"><div>
      <b>Investor network</b>
      {run && <aside>Each dot is a simulated investor. Colour shows tomorrow’s outlook. Lines trace direct messages.</aside>}
    </div>
    {data ? <Circle key={date} day={data}/> : <i>{notice ?? (run ? 'Loading investors…' : 'A behavioural finance lab')}</i>}</div>
    {data && notice && <p role="status">{notice}</p>}
    {run && <Today run={run} day={data} notice={notice}/>}
    {run && Number.isFinite(run.flow_ratio) && <Flow key={date} run={run} record={record}/>}
    {run && <Paper paper={paper} day={data} query={query} notice={paperNotice}/>}
  </article>
}
