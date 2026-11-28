/**
 * Shown above everything on any surface that scores the record while the
 * sample is below the credibility floor. The wording is the rule:
 * "plumbing, not proof".
 */
export function CredibilityBanner({
  nScored,
  floor,
  className = '',
}: {
  nScored: number
  floor: number
  className?: string
}) {
  return (
    <div
      role="note"
      className={`border border-warn/50 bg-panel-2/70 px-5 py-4 ${className}`}
    >
      <p className="num text-[10px] uppercase tracking-[0.18em] text-warn">not yet a track record</p>
      <p className="mt-1.5 text-sm leading-relaxed text-ink">
        <span className="num font-bold">{nScored}</span> scored{' '}
        {nScored === 1 ? 'day' : 'days'} is below the {floor}-day floor; plumbing, not proof.
        Every number below is published for auditability, not as evidence of skill.
      </p>
    </div>
  )
}
