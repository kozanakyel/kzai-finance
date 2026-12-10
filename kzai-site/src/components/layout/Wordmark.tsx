import { SITE } from '../../data/site'

/**
 * The crew's flat mark (brand v2: the ship in KZAI's light sea on the black
 * disc) beside the KZAI wordmark in Oswald Light. The mark comes from
 * brand/dist; it is never redrawn or recoloured here.
 */
export function Wordmark({
  className = '',
  /** Kept for callers; the wordmark sits on the black header and footer. */
  onDark = true,
  size = 44,
}: {
  className?: string
  onDark?: boolean
  size?: number
}) {
  return (
    <span className={`inline-flex items-center gap-3.5 ${className}`}>
      <img
        src="/brand/kzai-mark.svg"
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
