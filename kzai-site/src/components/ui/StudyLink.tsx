import { ArrowRight } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { publications } from '../../data/publications'

/** A claim's evidence: one link to the part of the study that measured it, with the study named beside it. */
export function StudyLink({ id, at, dark = false, children }: { id: string; at: string; dark?: boolean; children: ReactNode }) {
  const study = publications.find((p) => p.id === id)!
  return (
    <Link
      to={study.path + at}
      className={`group inline-flex min-h-11 max-w-full flex-wrap items-center gap-x-2.5 text-[14.5px] leading-snug sm:min-h-0 ${dark ? 'text-paper' : 'text-ink'}`}
    >
      <span className={`num shrink-0 text-[11.5px] uppercase tracking-[0.06em] ${dark ? 'text-sea-light' : 'text-sea'}`}>{study.label}</span>
      <span className="min-w-0 underline underline-offset-4">
        {children}&nbsp;
        <ArrowRight size={14} aria-hidden className="inline align-[-2px] transition-transform group-hover:translate-x-0.5" />
      </span>
    </Link>
  )
}
