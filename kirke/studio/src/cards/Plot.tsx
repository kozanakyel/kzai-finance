import { EvChip } from '../EvChip';
import { useEffect, useRef, useState } from 'react';
import type { PlotCard } from '../types';

// An interactive chart drawn by the browser: line or bars, up to four series, the value under the pointer.
const COLORS = ['#E2623A', '#F2E9D8', '#7FB2CC', '#E8A93B'];

function fmt(v: number): string {
  const a = Math.abs(v);
  if (a >= 1e9) return `${(v / 1e9).toFixed(2)}B`;
  if (a >= 1e6) return `${(v / 1e6).toFixed(2)}M`;
  if (a >= 1e3) return `${(v / 1e3).toFixed(1)}K`;
  return a >= 10 ? v.toFixed(0) : v.toFixed(2);
}

export function Plot({ card }: { card: PlotCard }) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(480);
  const [hover, setHover] = useState<number | null>(null);
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setWidth(Math.max(260, el.clientWidth)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const xs = Array.from(new Set(card.series.flatMap((s) => s.points.map((p) => p.x))));
  const ys = card.series.flatMap((s) => s.points.map((p) => p.y));
  if (!xs.length || !ys.length) return null;
  let lo = Math.min(0, ...ys);
  let hi = Math.max(0, ...ys);
  if (card.kind === 'line') { lo = Math.min(...ys); hi = Math.max(...ys); }
  if (hi === lo) { hi += 1; lo -= 1; }
  const pad = (hi - lo) * 0.08;
  lo -= card.kind === 'line' ? pad : 0;
  hi += pad;
  const H = 220, L = 60, R = 10, T = 10, B = 26;
  const w = width - L - R, h = H - T - B;
  const X = (i: number) => L + (xs.length === 1 ? w / 2 : (i / (xs.length - 1)) * w);
  const Y = (v: number) => T + h - ((v - lo) / (hi - lo)) * h;
  const ticks = [lo, lo + (hi - lo) / 2, hi];
  const bw = Math.max(2, (w / xs.length) * 0.8 / card.series.length);
  const onMove = (e: React.PointerEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - r.left - L;
    setHover(Math.max(0, Math.min(xs.length - 1, Math.round((x / w) * (xs.length - 1)))));
  };
  return (
    <figure className="plot" ref={box}>
      <figcaption>{card.title}</figcaption>
      <svg width={width} height={H} role="img" aria-label={card.title} onPointerMove={onMove} onPointerLeave={() => setHover(null)}>
        {ticks.map((t, i) => (
          <g key={i}>
            <line x1={L} x2={L + w} y1={Y(t)} y2={Y(t)} className="grid" />
            <text x={L - 6} y={Y(t) + 4} textAnchor="end" className="tick">{fmt(t)}</text>
          </g>
        ))}
        {lo < 0 && hi > 0 && <line x1={L} x2={L + w} y1={Y(0)} y2={Y(0)} className="zero" />}
        {card.series.map((s, si) => {
          const pts = s.points.map((p) => [xs.indexOf(p.x), p.y] as const);
          if (card.kind === 'bar')
            return pts.map(([i, v]) => (
              <rect key={`${si}-${i}`} x={X(i) - (bw * card.series.length) / 2 + si * bw} width={bw} y={Math.min(Y(v), Y(0))}
                height={Math.abs(Y(v) - Y(0))} fill={COLORS[si]} opacity={hover === null || hover === i ? 1 : 0.55} />
            ));
          return <polyline key={si} fill="none" stroke={COLORS[si]} strokeWidth={1.8} points={pts.map(([i, v]) => `${X(i)},${Y(v)}`).join(' ')} />;
        })}
        <text x={L} y={H - 6} className="tick">{xs[0]}</text>
        <text x={L + w} y={H - 6} textAnchor="end" className="tick">{xs[xs.length - 1]}</text>
        {hover !== null && <line x1={X(hover)} x2={X(hover)} y1={T} y2={T + h} className="cursor" />}
      </svg>
      <div className="legend">
        {hover !== null ? <span className="mono">{xs[hover]}</span> : card.y_label && <span className="mono">{card.y_label}</span>}
        {card.series.map((s, si) => {
          const p = hover !== null ? s.points.find((q) => q.x === xs[hover]) : null;
          return (
            <span key={si}>
              <i style={{ background: COLORS[si] }} />
              {s.name}{p ? `: ${fmt(p.y)}` : ''}{s.evidence ? <EvChip id={s.evidence} /> : null}
            </span>
          );
        })}
      </div>
    </figure>
  );
}
