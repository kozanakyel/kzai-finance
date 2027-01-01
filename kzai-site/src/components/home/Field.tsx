import { useMemo } from 'react'
import { useNavigate } from 'react-router-dom'
import type { CrowdDay, CrowdRecord, CrowdRun, Newspaper } from '../../lib/api'
import type { Coin } from '../../lib/coins'
import { matches, paperBrief, project, type Brief, type Edition } from '../../lib/brief'
import { useApi, type ApiState } from '../../hooks/useApi'
import { FieldView } from './FieldView'

function seed(symbol:string) {
  if (typeof document==='undefined') return
  const raw=document.getElementById('root')?.dataset.brief
  if (!raw) return
  const brief:Brief=JSON.parse(decodeURIComponent(raw))[symbol]
  if (!brief) return
  return project(symbol,brief.run.simulation_date,brief)
}

export function Field({coin, run:latest, day, record}: {coin:Coin; run?:CrowdRun; day:ApiState<CrowdDay>; record?:CrowdRecord}) {
  const navigate=useNavigate()
  const previous=useMemo(()=>seed(coin.symbol),[coin.symbol])
  const run=previous && (!latest || previous.run.simulation_date>latest.simulation_date) ? previous.run : latest
  const date=run?.simulation_date
  const reply=useApi<Edition>(date && !matches(previous?.note,run) ? '/field-notes/'+coin.symbol+'/'+date : null)
  const e=reply.status==='ok'?reply.data:undefined
  const note=matches(e,run)?e:matches(previous?.note,run)?previous?.note:undefined
  const cached=previous && previous.run.run_id===run?.run_id ? previous : undefined
  const fresh=day.status==='ok' && day.data.run.simulation_date===date && day.data.run.population_id===run?.population_id &&
    day.data.run.run_id===run?.run_id && day.data.people.length ? day.data : undefined
  const issue=useApi<Newspaper>(date && !cached?.paper ? `/newspaper/${coin.symbol}/${date}` : null)
  const printed=issue.status==='ok'?issue.data:undefined
  const paper=useMemo(()=>cached?.paper ?? (fresh && printed ? paperBrief(fresh,printed) : undefined),[cached,fresh,printed])
  const waiting=issue.status==='loading' || issue.status==='idle' || (!!printed && day.status==='loading')
  const data=fresh ?? cached?.data
  const notice=day.status==='error' || (day.status==='ok' && day.refreshFailed) ? 'Investor detail refresh failed.' :
    day.status==='ok' && !data ? 'No matching activity for this close.' : undefined
  return <FieldView coin={coin} run={run} data={data} notice={notice} note={note} paper={paper}
    paperNotice={waiting ? 'Loading the paper…' : 'The paper for this close is not available.'}
    record={record?.equity.flow_ratios ? record : cached?.record}
    choose={id=>{void navigate('/?coin='+id);window.dispatchEvent(new Event('arena-change'))}}/>
}
