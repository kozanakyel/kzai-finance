import type { ReactNode } from 'react'
import { Container } from './Container'

export function PageHeader({
  eyebrow,
  title,
  lede,
  aside,
}: {
  eyebrow: ReactNode
  title: string
  lede: ReactNode
  /** Art beside the title, such as a brand mark. */
  aside?: ReactNode
}) {
  return (
    <section data-page-header>
      <Container>
        <div className="flex flex-wrap items-center gap-10 pb-6 pt-14 sm:pb-8 sm:pt-20">
          <div className="max-w-4xl flex-[1_1_560px]">
            <p className="eyebrow mb-4 flex flex-wrap items-center gap-2">{eyebrow}</p>
            <h1 className="text-[38px] leading-[1.04] text-ink sm:text-6xl lg:text-[76px]">{title}</h1>
            <div className="mt-6 max-w-3xl text-lg leading-relaxed text-ink-soft sm:text-xl">{lede}</div>
          </div>
          {aside && <div className="flex-[0_1_300px]">{aside}</div>}
        </div>
      </Container>
    </section>
  )
}
