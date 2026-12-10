import type { Copy } from '../copy';

// The home page's "how it works" picture: the inside of a red-figure cup, after the Kirke mark.
// Centre: the editor. Inner ring: KZAI's 38 simulated investors. Outer ring: the seven desks,
// turning slowly, inside a meander border. The words live in the steps beside it; the cup is decoration.

const C = 175;
const ORANGE = '#E2623A';
const BONE = '#F2E9D8';
const GROUND = '#0A0A0A';
const HAIR = 'rgba(242,233,216,.28)';
const HOT = 13;

function at(r: number, a: number): string {
  return `${(C + r * Math.cos(a)).toFixed(1)},${(C + r * Math.sin(a)).toFixed(1)}`;
}

function Meander() {
  const n = 48;
  const s = (2 * Math.PI) / n;
  return (
    <g className="k-cup-spin">
      <circle cx={C} cy={C} r="172" fill="none" stroke={HAIR} />
      <circle cx={C} cy={C} r="156" fill={GROUND} stroke={HAIR} />
      {Array.from({ length: n }, (_, i) => {
        const a = s * i;
        const pts = [at(170, a), at(160, a), at(160, a + s * 0.6), at(166, a + s * 0.6), at(166, a + s * 0.3)];
        return <polyline key={i} points={pts.join(' ')} fill="none" stroke={HAIR} strokeWidth="1.2" />;
      })}
    </g>
  );
}

function DeskRing({ desks }: { desks: string[] }) {
  const len = 2 * Math.PI * 139;
  return (
    <g className="k-cup-spin-back">
      <defs>
        <path id="k-cup-ring" d={`M${C},${C} m-139,0 a139,139 0 1,1 278,0 a139,139 0 1,1 -278,0`} />
      </defs>
      {desks.map((_, i) => {
        const a = (2 * Math.PI * i) / desks.length - Math.PI / 2;
        const [x1, y1] = at(150, a).split(',');
        const [x2, y2] = at(128, a).split(',');
        return <line key={i} x1={x1} y1={y1} x2={x2} y2={y2} stroke={ORANGE} strokeWidth="1" opacity=".7" />;
      })}
      <text fontFamily="IBM Plex Mono, monospace" fontSize="9" letterSpacing="1.5" fill={BONE}>
        {desks.map((desk, i) => (
          <textPath key={desk} href="#k-cup-ring" startOffset={((len * (i + 0.5)) / desks.length).toFixed(0)} textAnchor="middle">
            {desk}
          </textPath>
        ))}
      </text>
    </g>
  );
}

function Crowd() {
  return (
    <>
      {Array.from({ length: 38 }, (_, i) => {
        const a = (2 * Math.PI * i) / 38 - Math.PI / 2;
        const [x, y] = at(104, a).split(',');
        const fill = i === HOT ? ORANGE : BONE;
        return (
          <g key={i} transform={`translate(${x},${y}) rotate(${((a * 180) / Math.PI + 90).toFixed(1)})`}>
            <g className={i % 3 === 0 ? 'k-cup-nod' : undefined} style={{ animationDelay: `${((i * 0.11) % 4).toFixed(2)}s` }}>
              <circle cx="0" cy="-6" r="2.6" fill={fill} />
              <path d="M-3.6,6 L0,-2.8 L3.6,6 Z" fill={fill} />
            </g>
          </g>
        );
      })}
    </>
  );
}

export function KirkeCup({ t }: { t: Copy }) {
  return (
    <div className="k-cup" aria-hidden="true">
      <svg viewBox="0 0 350 350">
        <Meander />
        <DeskRing desks={t.cupRing} />
        <circle cx={C} cy={C} r="126" fill="none" stroke={HAIR} strokeWidth="1" />
        <Crowd />
        <circle cx={C} cy={C} r="84" fill="none" stroke={HAIR} strokeWidth="1" strokeDasharray="2 5" />
        <circle cx={C} cy={C} r="64" fill={GROUND} stroke={HAIR} />
      </svg>
      <img src="/brand/kirke-medallion.svg" alt="" width={172} height={172} />
    </div>
  );
}

type Step = Copy['cupSteps'][number];

export function CupSteps({ steps, label, logo }: { steps: Step[]; label: string; logo: string }) {
  return (
    <div className="k-cup-col">
      <div className="k-cup-label">
        <img src={logo} alt="" width={30} height={30} />
        <span>{label}</span>
      </div>
      <ol className="k-cup-steps">
        {steps.map((step) => (
          <li key={step.mark}>
            <span className={`k-cup-mark k-cup-mark-${step.kind}`} aria-hidden="true">{step.mark}</span>
            <span>
              <b>{step.title}</b>
              <small>{step.note}</small>
              {step.chips && (
                <span className="k-cup-chips">{step.chips.map((chip) => <i key={chip}>{chip}</i>)}</span>
              )}
            </span>
          </li>
        ))}
      </ol>
    </div>
  );
}
