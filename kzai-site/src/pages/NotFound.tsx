import { Link } from 'react-router-dom'
import { Container } from '../components/layout/Container'

export function NotFound() {
  return (
    <Container>
      <div className="flex min-h-[60vh] flex-col items-start justify-center">
        <p className="num text-xs uppercase tracking-[0.2em] text-signature">404</p>
        <h1 className="mt-3 text-3xl font-semibold text-ink sm:text-4xl">
          No such page
        </h1>
        <p className="mt-4 max-w-md text-ink-dim">
          That route does not exist. Head back to the overview.
        </p>
        <Link
          to="/"
          className="num mt-7 rounded-md border border-signature bg-signature px-4 py-2.5 text-sm font-medium text-on-signature transition-colors hover:bg-signature-soft"
        >
          Back to overview
        </Link>
      </div>
    </Container>
  )
}
