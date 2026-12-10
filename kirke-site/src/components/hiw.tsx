import type { CSSProperties, ReactNode } from 'react';

// Shared pieces of the two "how it works" diagrams. The lines are decorative: the words live in HTML.
// `prefers-reduced-motion` stops the dashes and hides the travelling dots (styles.css).

export type Kind = 'a' | 'r' | 'h';

export function pos(left: number, top: number, width?: number, height?: number): CSSProperties {
  return { left, top, width, height };
}

export function boardStyle(w: number, h: number): CSSProperties {
  return { '--board-w': w, '--board-h': h } as CSSProperties;
}

export function Dot({ kind }: { kind: Kind }) {
  return <span className={`k-mdot k-mdot-${kind}`} aria-hidden="true" />;
}

export function Key({ items }: { items: { kind: Kind; label: string }[] }) {
  return (
    <ul className="k-key">
      {items.map((item) => (
        <li key={item.label}>
          <i className={`k-lg k-lg-${item.kind}`} aria-hidden="true" />
          {item.label}
        </li>
      ))}
    </ul>
  );
}

export type Wire = {
  d: string;
  stroke: string;
  w?: number;
  /** Opacity of the resting stroke. */
  ghost: number;
  /** Opacity of the moving dash. Omit it and the stroke stays still. */
  flow?: number;
  marker?: Kind;
  /** A dash pattern that does not move, for the "sent back" loops. */
  staticDash?: string;
  dots?: { dur: string; begin?: string; r?: number }[];
};

const MARKER: Record<Kind, string> = { a: '#F2E9D8', r: '#7FB2CC', h: '#E2623A' };

export function Wires({ id, wires, width, height, className, children }: {
  id: string;
  wires: Wire[];
  width: number;
  height: number;
  className?: string;
  children?: ReactNode;
}) {
  return (
    <svg className={className ?? 'k-wires'} width={width} height={height} viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
      <defs>
        <filter id={`${id}-glow`} x="-200%" y="-200%" width="500%" height="500%">
          <feGaussianBlur stdDeviation="2.5" result="b" />
          <feMerge>
            <feMergeNode in="b" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
        {(Object.keys(MARKER) as Kind[]).map((kind) => (
          <marker key={kind} id={`${id}-${kind}`} viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M1 1 L9 5 L1 9" fill="none" stroke={MARKER[kind]} strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
          </marker>
        ))}
      </defs>
      {wires.map((wire, i) => (
        <g key={i}>
          <path
            d={wire.d}
            fill="none"
            stroke={wire.stroke}
            strokeWidth={wire.w ?? 1.5}
            strokeOpacity={wire.ghost}
            strokeLinecap="round"
            strokeDasharray={wire.staticDash}
            markerEnd={wire.marker ? `url(#${id}-${wire.marker})` : undefined}
          />
          {wire.flow !== undefined && (
            <path className="k-dash" d={wire.d} fill="none" stroke={wire.stroke} strokeWidth={wire.w ?? 1.5} strokeOpacity={wire.flow} strokeLinecap="round" />
          )}
          {wire.dots?.map((dot, j) => (
            <circle key={j} className="k-flowdot" r={dot.r ?? 2.5} fill={wire.stroke} filter={`url(#${id}-glow)`}>
              <animateMotion dur={dot.dur} begin={dot.begin ?? '0s'} repeatCount="indefinite" path={wire.d} />
            </circle>
          ))}
        </g>
      ))}
      {children}
    </svg>
  );
}
