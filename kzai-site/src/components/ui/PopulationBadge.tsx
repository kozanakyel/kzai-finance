import { Link } from 'react-router-dom'
import { Badge } from './Badge'

/**
 * Says which population a page is showing — always from the response, never
 * from the request. When the URL pins one (`?population=`), the badge says
 * so and offers the way back to whatever the API serves by default.
 */
export function PopulationBadge({
  population,
  nPeople,
  requested,
  resetTo,
  className = '',
}: {
  population: string
  /** `people.length` or `run.n_personas`; omitted when the page has no people. */
  nPeople?: number
  /** The population the URL asked for, or null. */
  requested: string | null
  /** The same page without the pin. */
  resetTo: string
  className?: string
}) {
  return (
    <div className={`flex flex-wrap items-center gap-2 ${className}`}>
      <Badge tone={requested ? 'warn' : 'neutral'}>
        population {population}
        {nPeople !== undefined ? ` · ${nPeople} people` : ''}
      </Badge>
      {requested && (
        <span className="num text-[11px] text-ink-faint">
          pinned by the URL ·{' '}
          <Link to={resetTo} className="text-signature underline decoration-line underline-offset-4 hover:decoration-signature">
            show the current population
          </Link>
        </span>
      )}
    </div>
  )
}
