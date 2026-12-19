import { useCallback } from 'react'
import { useSearchParams } from 'react-router-dom'

/**
 * Which population a page reads. Without `?population=` in the URL every
 * request goes up bare and the API resolves it to the newest population
 * with stored runs — the site never names a default. With it, the value is
 * threaded onto every API path the page builds, so `/record?population=crowd-v1`
 * is the archived record and `/today?population=crowd-v1&date=…` one of its
 * days. Every response says which population it came from; pages print that,
 * not the request.
 */
export function usePopulation(): {
  /** The population pinned in the URL, or null for the API's default. */
  requested: string | null
  /** Append the pinned population to an API path, if there is one. */
  withPop: (path: string) => string
  /** Keep the pin on an in-site link: `href('/today')`. */
  href: (path: string, extra?: Record<string, string>) => string
} {
  const [params] = useSearchParams()
  const requested = params.get('population')
  const coin = (params.get('coin') ?? '').toLowerCase() || null

  const withPop = useCallback(
    (path: string) => {
      if (!requested) return path
      return `${path}${path.includes('?') ? '&' : '?'}population=${encodeURIComponent(requested)}`
    },
    [requested],
  )

  const href = useCallback(
    (path: string, extra: Record<string, string> = {}) => {
      const q = new URLSearchParams(extra)
      if (requested) q.set('population', requested)
      // the arena travels with every in-site link; Bitcoin (the default) stays out of the address
      if (coin && coin !== 'btc' && !q.has('coin')) q.set('coin', coin)
      const s = q.toString()
      return s ? `${path}?${s}` : path
    },
    [requested, coin],
  )

  return { requested, withPop, href }
}
