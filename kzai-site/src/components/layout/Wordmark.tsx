import { SITE } from '../../data/site'

/** Drawn in code — no image asset. A KZ agent-node monogram beside the KZAI
    wordmark; the Z's four nodes read as the simulated agents behind the model. */
export function Wordmark({ className = '' }: { className?: string }) {
  return (
    <span className={`num inline-flex items-center gap-2 ${className}`}>
      <svg
        aria-hidden
        viewBox="0 0 100 100"
        className="h-5 w-5 shrink-0 text-signature"
      >
        <g
          fill="none"
          stroke="currentColor"
          strokeWidth={11}
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M22 22 V78" />
          <path d="M22 50 L44 22" />
          <path d="M22 50 L44 78" />
          <polyline points="58,24 78,24 58,76 78,76" strokeWidth={9} />
        </g>
        <g fill="currentColor">
          <circle cx="58" cy="24" r="6.2" />
          <circle cx="78" cy="24" r="6.2" />
          <circle cx="58" cy="76" r="6.2" />
          <circle cx="78" cy="76" r="6.2" />
        </g>
      </svg>
      <span className="text-[15px] font-bold tracking-[0.14em] text-ink">
        {SITE.wordmark}
        <span className="text-signature">.</span>
      </span>
    </span>
  )
}
