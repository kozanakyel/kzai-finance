import { SITE } from '../../data/site'

/**
 * The header lockup as drawn on the canvas: the crew's flat mark (bone on
 * black) inside a 1px bone ring, beside KZAI in Oswald Light, tracked 8px.
 * The mark comes from brand/dist; it is never redrawn here.
 */
export function Wordmark({
  className = '',
  /** Kept for callers; the wordmark sits on the black header and footer. */
  onDark = true,
  size = 46,
}: {
  className?: string
  onDark?: boolean
  size?: number
}) {
  return (
    <span className={`inline-flex items-center gap-3 ${className}`}>
      <span
        className={`flex shrink-0 items-center justify-center rounded-full border ${onDark ? 'border-paper' : 'border-ink'}`}
        style={{ width: size, height: size }}
      >
        <img src="/brand/kzai-mark.svg" alt="" width={size - 8} height={size - 8} style={{ width: size - 8, height: size - 8 }} />
      </span>
      <span className={`font-display text-[26px] font-light leading-none tracking-[8px] sm:text-[30px] ${onDark ? 'text-paper' : 'text-ink'}`}>
        {SITE.wordmark}
      </span>
    </span>
  )
}
