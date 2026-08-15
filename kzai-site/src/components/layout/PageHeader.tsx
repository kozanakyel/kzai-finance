import type { ReactNode } from 'react'
import { Container } from './Container'

export function PageHeader({
  eyebrow,
  title,
  lede,
}: {
  eyebrow: string
  title: string
  lede: ReactNode
}) {
  return (
    <section className="relative overflow-hidden border-b border-line/60">
      <div className="grid-bg pointer-events-none absolute inset-0 opacity-30" />
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(60%_70%_at_30%_0%,rgba(194,118,79,0.08),transparent_70%)]" />
      <Container className="relative">
        <div className="max-w-3xl py-16 sm:py-24">
          <p className="num mb-3 text-xs uppercase tracking-[0.2em] text-signature">
            {eyebrow}
          </p>
          <h1 className="text-3xl font-semibold leading-tight text-ink sm:text-5xl">
            {title}
          </h1>
          <p className="mt-5 text-base leading-relaxed text-ink-dim sm:text-lg">
            {lede}
          </p>
        </div>
      </Container>
    </section>
  )
}
