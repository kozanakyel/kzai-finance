import type { ApiState } from '../hooks/useApi'

export function temporary(status: number | null) {
  return status === null || [408, 500, 502, 503, 504].includes(status)
}

export function empty(state: ApiState<unknown>) {
  return state.status === 'error' && state.httpStatus === 404 &&
    /^no (personas|crowd runs?|scored crowd days) stored for /i.test(state.detail)
}

/** Why a section has no fresh data, in words, or nothing when it has. */
export function problem(state: ApiState<unknown>) {
  if (empty(state)) return 'No records yet'
  if (state.status === 'error' || (state.status === 'ok' && state.refreshFailed)) return 'Refresh failed'
  if (state.status === 'loading' || (state.status === 'ok' && state.stale)) return 'Loading…'
}

// Only admit data for this resource into the homepage cache.
export function usable(path: string, body: unknown) {
  if (!body || typeof body !== 'object') return false
  const [, , kind, symbol, date] = path.split('/')
  const data = body as Record<string, unknown>
  const run = data.run as { symbol?: string; simulation_date?: string } | undefined
  if (kind === 'latest' || kind === 'days') {
    return run?.symbol === symbol && !!run?.simulation_date &&
      (kind === 'latest' || (run.simulation_date === date && Array.isArray(data.people) && Array.isArray(data.messages)))
  }
  if (kind === 'record') {
    const equity = data.equity as Record<string, unknown> | undefined
    return (data.record as { symbol?: string })?.symbol === symbol &&
      ['dates', 'crowd_equity', 'buy_and_hold_equity'].every(k => Array.isArray(equity?.[k]))
  }
  return data.symbol === symbol && Array.isArray(kind === 'people' ? data.people : data.crowds)
}
