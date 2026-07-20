import { SITE } from '../../data/site'

/** Drawn in code — no image asset. Mono type with a teal signature block. */
export function Wordmark({ className = '' }: { className?: string }) {
  return (
    <span className={`num inline-flex items-center gap-2 ${className}`}>
      <span
        aria-hidden
        className="inline-block h-4 w-1.5 rounded-[1px] bg-signature"
      />
      <span className="text-[15px] font-bold tracking-[0.14em] text-ink">
        {SITE.wordmark}
        <span className="text-signature">.</span>
      </span>
    </span>
  )
}
