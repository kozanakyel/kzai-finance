import { Link } from 'react-router-dom'
import { Badge } from './Badge'

/**
 * How many people a page is showing. When the URL pins an archived crowd
 * (`?population=`), the badge says so and offers the way back to the current one.
 */
export function PopulationBadge({
  nPeople,
  requested,
  resetTo,
  className = '',
}: {
  /** `people.length` or `run.n_personas`; omitted when the page has no people. */
  nPeople?: number
  /** The population the URL asked for, or null. */
  requested: string | null
  /** The same page without the pin. */
  resetTo: string
  className?: string
}) {
  if (nPeople === undefined && !requested) return null
  return (
    <div className={`flex flex-wrap items-center gap-2 ${className}`}>
      <Badge tone={requested ? 'warn' : 'neutral'}>
        {requested ? 'archived crowd' : 'the crowd'}
        {nPeople !== undefined ? ` · ${nPeople} people` : ''}
      </Badge>
      {requested && (
        <span className="num text-[11px] text-ink-faint">
          <Link to={resetTo} className="text-signature underline decoration-line underline-offset-4 hover:decoration-signature">
            show the current crowd
          </Link>
        </span>
      )}
    </div>
  )
}
