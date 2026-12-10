import { Container } from '../components/layout/Container'
import { RouteButton } from '../components/ui/Button'
import { usePageMeta } from '../hooks/usePageMeta'

export function NotFound() {
  usePageMeta('Page not found')
  return (
    <Container>
      <div className="flex min-h-[60vh] flex-col items-start justify-center gap-4 py-16">
        <p className="eyebrow">404</p>
        <h1 className="text-4xl text-ink sm:text-6xl">Off the map.</h1>
        <p className="max-w-md text-lg text-ink-soft">That route does not exist. Head back home.</p>
        <RouteButton to="/" className="mt-3">
          Back home
        </RouteButton>
      </div>
    </Container>
  )
}
