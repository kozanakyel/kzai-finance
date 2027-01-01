import { useMemo } from 'react'
import { useNavigate } from 'react-router-dom'
import type { CrowdDay, CrowdRecord, CrowdRun } from '../../lib/api'
import type { Coin } from '../../lib/coins'
import { matches, project, type Brief, type Edition } from '../../lib/brief'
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
  const data=day.status==='ok' && day.data.run.simulation_date===date && day.data.run.population_id===run?.population_id &&
    day.data.run.run_id===run?.run_id && day.data.people.length ? day.data : cached?.data
  const notice=day.status==='error' || (day.status==='ok' && day.refreshFailed) ? 'Investor detail refresh failed.' :
    day.status==='ok' && !data ? 'No matching activity for this close.' : undefined
  return <FieldView coin={coin} run={run} data={data} notice={notice} note={note}
    record={record?.equity.flow_ratios ? record : cached?.record}
    choose={id=>{void navigate('/?coin='+id);window.dispatchEvent(new Event('arena-change'))}}/>
}
