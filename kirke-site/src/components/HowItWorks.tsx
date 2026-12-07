import type { Copy } from '../copy';
import { CupSteps, KirkeCup } from './KirkeCup';

// The home page's one "how it works": the cup in the middle, KZAI's day on the left, Kirke's Sunday on the right.
// Narrow screens put the cup first and stack the steps under it. The full graph is on /how-it-works.

const ISSUE_HREF = '/weekly/1';

export function HowItWorks({ t }: { t: Copy }) {
  return (
    <section id="how" className="k-hiw" aria-labelledby="how-title">
      <div className="k-hiw-wrap">
        <div className="k-hiw-head">
          <div>
            <p className="k-eyebrow">{t.homeHowEyebrow}</p>
            <h2 id="how-title">{t.homeHowBefore}<em>{t.homeHowEm}</em>{t.homeHowAfter}</h2>
          </div>
          <div>
            <p className="k-hiw-sub">{t.homeHowBody}</p>
            <div className="k-hiw-ctas">
              <a className="k-hiw-btn" href="/how-it-works">{t.homeHowCta} <span aria-hidden="true">→</span></a>
              <a className="k-hiw-btn k-hiw-ghost" href={ISSUE_HREF}>{t.homeHowIssue}</a>
            </div>
          </div>
        </div>

        <div className="k-cup-grid">
          <CupSteps steps={t.cupSteps.slice(0, 3)} label={t.cupCrowdLabel} logo="/brand/kzai.svg" />
          <KirkeCup t={t} />
          <CupSteps steps={t.cupSteps.slice(3)} label={t.cupRoomLabel} logo="/brand/kirke.svg" />
        </div>

        <div className="k-cup-foot">
          <span>{t.disclaimer}</span>
          <span className="k-cup-key"><span aria-hidden="true">▲</span> {t.cupKey}</span>
        </div>
      </div>
    </section>
  );
}
