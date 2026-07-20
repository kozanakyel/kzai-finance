import type { ReactNode } from 'react'
import { Container } from './Container'
import { Reveal } from '../ui/Reveal'

type SectionProps = {
  id?: string
  eyebrow?: string
  title?: ReactNode
  lede?: ReactNode
  children: ReactNode
  className?: string
  /** Wider inner column for diagrams that need the room. */
  wide?: boolean
}

export function Section({
  id,
  eyebrow,
  title,
  lede,
  children,
  className = '',
  wide = false,
}: SectionProps) {
  return (
    <section
      id={id}
      className={`scroll-mt-20 border-t border-line/60 py-20 sm:py-28 ${className}`}
    >
      <Container className={wide ? 'max-w-7xl' : ''}>
        {(eyebrow || title || lede) && (
          <Reveal>
            <header className="mb-12 max-w-3xl">
              {eyebrow && (
                <p className="num mb-3 text-xs uppercase tracking-[0.2em] text-signature">
                  {eyebrow}
                </p>
              )}
              {title && (
                <h2 className="text-3xl font-semibold leading-tight text-ink sm:text-4xl">
                  {title}
                </h2>
              )}
              {lede && (
                <p className="mt-4 text-base leading-relaxed text-ink-dim sm:text-lg">
                  {lede}
                </p>
              )}
            </header>
          </Reveal>
        )}
        {children}
      </Container>
    </section>
  )
}
