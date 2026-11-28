import { SITE } from '../../data/site'

/**
 * The nav seal (the approved crew galley, compact, in a sea circle) beside
 * the KZAI wordmark in Marcellus. The seal is the brand kit's SVG as is:
 * never redrawn or recoloured here.
 */
export function Wordmark({
  className = '',
  /** Set when the wordmark sits on a dark surface (the footer). */
  onDark = false,
  size = 48,
}: {
  className?: string
  onDark?: boolean
  size?: number
}) {
  return (
    <span className={`inline-flex items-center gap-3.5 ${className}`}>
      <img
        src="/brand/crew-compact-icon-circle-sea.svg"
        alt=""
        width={size}
        height={size}
        className="shrink-0"
        style={{ width: size, height: size }}
      />
      <span className={`wordmark text-[28px] leading-none sm:text-[30px] ${onDark ? 'text-paper' : 'text-ink'}`}>
        {SITE.wordmark}
      </span>
    </span>
  )
}
