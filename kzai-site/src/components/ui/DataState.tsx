import type { ReactNode } from 'react'
import type { ApiState } from '../../hooks/useApi'

/**
 * The three states every live surface can be in. Degraded beats fake: an
 * error prints the upstream reason in plain words where the numbers would
 * have been, and a skeleton never outlives its request.
 */

export function Loading({ lines = 3, className = '' }: { lines?: number; className?: string }) {
  return (
    <div className={`animate-pulse space-y-3 ${className}`} aria-busy="true" aria-live="polite">
      <span className="sr-only">Loading from the record…</span>
      {Array.from({ length: lines }).map((_, i) => (
        <div
          key={i}
          className="h-3 bg-panel-2"
          style={{ width: `${[82, 64, 74, 58, 70][i % 5]}%` }}
        />
      ))}
    </div>
  )
}

export function ErrorNote({
  what,
  detail,
  httpStatus,
  className = '',
}: {
  /** What would have been here, e.g. "the newest run". */
  what: string
  detail: string
  httpStatus?: number | null
  className?: string
}) {
  return (
    <div
      role="status"
      className={`border border-warn/40 bg-panel-2/60 px-4 py-3 text-sm leading-relaxed text-ink ${className}`}
    >
      <span className="num mr-2 text-[10px] uppercase tracking-wider text-warn">
        not available{httpStatus ? ` · ${httpStatus}` : ''}
      </span>
      <span className="text-ink-soft">
        {what[0].toUpperCase() + what.slice(1)} could not be shown: {detail}
      </span>
    </div>
  )
}

/**
 * Render a live surface from an ApiState. `children` receives the data and
 * whether it is a stale cache hit still being refreshed.
 */
export function ApiBoundary<T>({
  state,
  what,
  lines = 3,
  children,
}: {
  state: ApiState<T>
  what: string
  lines?: number
  children: (data: T, stale: boolean) => ReactNode
}) {
  if (state.status === 'idle') return null
  if (state.status === 'loading') return <Loading lines={lines} />
  if (state.status === 'error') {
    return <ErrorNote what={what} detail={state.detail} httpStatus={state.httpStatus} />
  }
  return <>{children(state.data, state.stale)}</>
}

/** A muted caption under a table, chart or card. */
export function Caption({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <p className={`num mt-3 text-xs leading-relaxed text-ink-faint ${className}`}>{children}</p>
}
