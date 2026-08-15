import { SITE } from '../../data/site'

/** Drawn in code — no image asset. The origami-bird mark from the KZAI
    design template beside the serif wordmark: a folded-paper bird for a
    project that writes itself a newspaper every day. */
export function Bird({
  className = '',
  /** The bird's eye is a hole punched through the beak — it must match the
      surface the mark sits on. */
  eyeClassName = 'fill-bg',
}: {
  className?: string
  eyeClassName?: string
}) {
  return (
    <svg aria-hidden viewBox="0 0 64 64" className={`shrink-0 overflow-visible ${className}`}>
      <g stroke="currentColor" fill="none" strokeLinecap="round">
        <path
          d="M50,57 C36,58 29,50 31.5,41.5 C34,33 41,30 41,24 C41,17 34,13.5 26,16"
          strokeWidth={3.2}
        />
        <path d="M27,12.6 C30.5,7 34,4.5 39,4.6" strokeWidth={2.4} />
        <path d="M12.5,18.6 C8.5,22 8.5,27.5 11.5,30.5" strokeWidth={1.6} />
        <path d="M39.5,25 L45.5,20.5 M35,36.5 L41.5,35.5" strokeWidth={2} />
        <path d="M50,57 C55.5,56 58.5,52 58,47.5" strokeWidth={2} />
      </g>
      <path d="M26.5,11.6 L9.5,16.8 L26.5,21.4 Z" fill="currentColor" />
      <circle cx="22.2" cy="16.4" r="1.5" className={eyeClassName} />
    </svg>
  )
}

export function Wordmark({
  className = '',
  /** Set when the wordmark sits on an ink-dark surface (the header). */
  onDark = false,
}: {
  className?: string
  onDark?: boolean
}) {
  return (
    <span className={`inline-flex items-center gap-2.5 ${className}`}>
      <Bird
        className={`h-[30px] w-[30px] ${onDark ? 'text-signature-soft' : 'text-signature'}`}
        eyeClassName={onDark ? 'fill-ink' : 'fill-bg'}
      />
      <span
        className={`font-display text-[21px] tracking-[0.06em] ${
          onDark ? 'text-signature-soft' : 'text-ink'
        }`}
      >
        {SITE.wordmark}
      </span>
    </span>
  )
}
