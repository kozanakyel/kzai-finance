import { temporary, usable } from '../lib/homeRead'
import { useEffect, useState } from 'react'

/**
 * One data hook for the six read-only endpoints, called through the
 * same-origin proxy (`/api/...`). Stale-while-revalidate: a path seen
 * before renders its cached body immediately (marked `stale`) while a fresh
 * request is in flight. Errors carry the upstream `detail` string so the
 * page can print it where the numbers would have been — never a blank.
 */

export type ApiState<T> =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'error'; detail: string; httpStatus: number | null }
  | { status: 'ok'; data: T; stale: boolean; refreshFailed?: boolean }

const cache = new Map<string, unknown>()

export class ApiError extends Error {
  httpStatus: number
  constructor(detail: string, httpStatus: number) {
    super(detail)
    this.httpStatus = httpStatus
  }
}

/** Pull the plain-words reason out of an error body, whatever its shape. */
function detailOf(body: unknown, status: number): string {
  if (body && typeof body === 'object' && 'detail' in body) {
    const d = (body as { detail: unknown }).detail
    if (typeof d === 'string') return d
    if (Array.isArray(d)) {
      return d
        .map((e) =>
          e && typeof e === 'object' && 'msg' in e ? String((e as { msg: unknown }).msg) : String(e),
        )
        .join('; ')
    }
  }
  return `the record API answered ${status} without a reason`
}

export async function fetchApi<T>(path: string, home = false, signal?: AbortSignal): Promise<T> {
  const res = await fetch(`/api${path}`, { signal, headers: { Accept: 'application/json' } })
  const text = await res.text()
  let body: unknown = null
  try {
    body = text ? JSON.parse(text) : null
  } catch {
    body = null
  }
  if (!res.ok) {
    throw new ApiError(detailOf(body, res.status), res.status)
  }
  if (home && !usable(path, body)) throw new ApiError('Invalid record response', 502)
  cache.set(path, body)
  return body as T
}

function initial<T>(path: string | null, home: boolean): ApiState<T> {
  if (path === null) return { status: 'idle' }
  const hit = cache.get(path)
  return hit === undefined || (home && !usable(path, hit)) ? { status: 'loading' } : { status: 'ok', data: hit as T, stale: true }
}

export function useApi<T>(path: string | null, home = false): ApiState<T> {
  const [state, setState] = useState<ApiState<T>>(() => initial<T>(path, home))

  useEffect(() => {
    let cancelled = false
    setState(initial<T>(path, home))
    if (path === null) return

    const controller = new AbortController()
    const read = () => fetchApi<T>(path, home, home
      ? AbortSignal.any([controller.signal, AbortSignal.timeout(12000)]) : undefined)
    read().catch(async (error: unknown) => {
      if (!home || cancelled || (error instanceof ApiError && !temporary(error.httpStatus))) throw error
      await new Promise(resolve => setTimeout(resolve, 400))
      if (cancelled) throw error
      return read()
    })
      .then((data) => {
        if (!cancelled) setState({ status: 'ok', data, stale: false })
      })
      .catch((err: unknown) => {
        if (cancelled) return
        const previous = initial<T>(path, home)
        if (home && previous.status === 'ok' &&
            temporary(err instanceof ApiError ? err.httpStatus : null)) {
          setState({ ...previous, refreshFailed: true })
          return
        }
        if (err instanceof ApiError) {
          setState({ status: 'error', detail: err.message, httpStatus: err.httpStatus })
        } else {
          setState({
            status: 'error',
            detail: 'the record could not be reached from your browser (network error)',
            httpStatus: null,
          })
        }
      })

    return () => {
      cancelled = true
      controller.abort()
    }
  }, [path, home])

  return state
}
