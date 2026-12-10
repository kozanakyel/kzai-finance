import type { Copy } from '../copy';

// Bitcoin close, 4 October to 13 November, one point per day.
const POINTS =
  '34.0,372.8 43.0,377.3 52.1,378.5 61.1,391.9 70.2,401.3 79.2,396.2 88.3,394.1 97.3,389.5 106.4,401.0 115.5,392.9 124.5,402.0 133.6,398.7 142.6,402.4 151.7,403.1 160.7,399.4 169.8,400.4 178.8,393.9 187.8,387.5 196.9,403.6 205.9,404.9 215.0,406.7 224.1,411.0 233.1,411.2 242.2,406.5 251.2,403.9 260.2,424.3 269.3,427.9 278.4,426.5 287.4,421.8 296.4,430.9 305.5,427.0 314.6,408.7 323.6,435.1 332.6,436.5 341.7,436.4 350.8,436.8 359.8,440.6 368.9,448.4 377.9,444.3 386.9,461.8 396.0,482.9';

// The crowd's daily verdicts as [x, y, animation delay in seconds].
type Mark = [x: number, y: number, delay: number];

const BULLISH: Mark[] = [
  [43.0, 357.2, 0.2], [79.2, 366.7, 1.0], [97.3, 363.3, 1.4], [178.8, 365.5, 3.2],
  [187.8, 362.3, 3.4], [242.2, 371.8, 4.6], [278.4, 381.8, 5.4], [287.4, 379.5, 5.6],
];

const BEARISH: Mark[] = [
  [61.1, 386.6, 0.6], [70.2, 391.3, 0.8], [224.1, 396.1, 4.2], [260.2, 402.8, 5.0],
  [323.6, 408.2, 6.4], [359.8, 410.9, 7.2], [368.9, 414.8, 7.4], [386.9, 421.5, 7.8],
];

const marks = (list: Mark[], rise: number) =>
  list.map(([x, y, delay]) => (
    <path key={x} className="k-mark" style={{ animationDelay: `${delay}s` }} d={`M${x},${y} l3.2,${rise} h-6.4 z`} />
  ));

export function PriceLine({ t }: { t: Copy }) {
  return (
    <section aria-labelledby="price-title" style={{ maxWidth: 1280, margin: '0 auto', padding: '96px 28px 72px' }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'end', justifyContent: 'space-between', gap: '16px 40px', marginBottom: 28 }}>
        <h2 id="price-title" className="k-h2">{t.priceTitle}</h2>
        <span className="k-legend k-label" style={{ color: 'var(--bone-dim)' }}>
          <span><span style={{ color: 'var(--kirke)' }}>▲</span> {t.legendUp}</span>
          <span>△ {t.legendDown}</span>
        </span>
      </div>
      <svg viewBox="30 350 372 80" role="img" aria-label={t.chartAlt} style={{ display: 'block', width: '100%', height: 'auto', overflow: 'visible' }}>
        <line x1="34" y1="367.5" x2="396" y2="367.5" stroke="rgba(242,233,216,.16)" strokeWidth="1" vectorEffect="non-scaling-stroke" />
        <line x1="34" y1="420.7" x2="396" y2="420.7" stroke="rgba(242,233,216,.16)" strokeWidth="1" vectorEffect="non-scaling-stroke" />
        <g className="k-line">
          <polyline
            transform="translate(0 179.6) scale(1 0.5)"
            points={POINTS}
            fill="none"
            stroke="#F2E9D8"
            strokeWidth="1.5"
            strokeLinejoin="round"
            strokeLinecap="round"
            vectorEffect="non-scaling-stroke"
          />
        </g>
        <g fill="#E2623A">{marks(BULLISH, 5.4)}</g>
        <g fill="none" stroke="#F2E9D8" strokeWidth="1" vectorEffect="non-scaling-stroke">{marks(BEARISH, -5.4)}</g>
      </svg>
      <div className="k-axis">
        <span>{t.chartFrom}</span>
        <span>{t.chartTo}</span>
      </div>
      <p style={{ margin: '6px 0 0', fontSize: 13, color: 'var(--bone-dim)' }}>{t.priceNote}</p>
    </section>
  );
}
