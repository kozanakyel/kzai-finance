import { useMemo, useState } from 'react';
import { Html, Vega } from './Vega';
import type { BoardCard, ChartCard, FileCard, KzaiCard, ResearchCard, StatsCard, TableCard } from '../types';
import { Markdown } from '../Markdown';
import { Plot } from './Plot';

function Stats({ card }: { card: StatsCard }) {
  return (
    <div className="stats">
      {card.title && <h3>{card.title}</h3>}
      <div className="stat-row">
        {card.items.map((s, i) => (
          <div className="stat" key={i}>
            <span className="label">{s.label}</span>
            <span className="value">{s.value}</span>
            {(s.note || s.evidence) && <span className="note">{s.note}{s.evidence && <span className="chip ev">{s.evidence}</span>}</span>}
          </div>
        ))}
      </div>
    </div>
  );
}

const num = (s: string) => {
  const n = Number(s.replace(/[+$,%\s]|[KMB]$/g, ''));
  return Number.isFinite(n) ? n : null;
};

function csv(card: TableCard): string {
  const cell = (c: string) => (/[",\n]/.test(c) ? `"${c.replace(/"/g, '""')}"` : c);
  return [card.columns, ...card.rows].map((r) => r.map(cell).join(',')).join('\n');
}

function Table({ card }: { card: TableCard }) {
  const [sort, setSort] = useState<{ col: number; dir: 1 | -1 } | null>(null);
  const rows = useMemo(() => {
    if (!sort) return card.rows;
    return [...card.rows].sort((a, b) => {
      const x = num(a[sort.col]), y = num(b[sort.col]);
      const c = x !== null && y !== null ? x - y : a[sort.col].localeCompare(b[sort.col]);
      return c * sort.dir;
    });
  }, [card.rows, sort]);
  const download = () => {
    const url = URL.createObjectURL(new Blob([csv(card)], { type: 'text/csv' }));
    const a = document.createElement('a');
    a.href = url;
    a.download = `${card.title.replace(/[^\w-]+/g, '-').toLowerCase() || 'table'}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };
  return (
    <div className="tablecard">
      <h3>{card.title}</h3>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {card.columns.map((c, i) => (
                <th key={i} onClick={() => setSort(sort?.col === i ? { col: i, dir: sort.dir === 1 ? -1 : 1 } : { col: i, dir: 1 })}>
                  {c}{sort?.col === i ? (sort.dir === 1 ? ' ↑' : ' ↓') : ''}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j} className={num(c) !== null ? 'n' : ''}>{c}</td>)}</tr>)}</tbody>
        </table>
      </div>
      <div className="foot">
        {card.source && <span className="mono dim">{card.source}</span>}
        <button className="link" onClick={download}>CSV</button>
      </div>
    </div>
  );
}

function Chart({ card }: { card: ChartCard }) {
  return (
    <figure className="chart">
      <figcaption>{card.title}</figcaption>
      <img src={card.svg} alt={card.title} loading="lazy" />
      <p>{card.reading} <span className="chip ev">{card.evidence}</span></p>
      <div className="foot"><a className="link" href={card.png} download>PNG</a><a className="link" href={card.svg} download>SVG</a></div>
    </figure>
  );
}

const size = (b: number) => (b > 1e6 ? `${(b / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1e3))} KB`);

function File({ card }: { card: FileCard }) {
  return (
    <a className="file" href={card.url} download={card.name}>
      <span className="ext">{card.name.split('.').pop()}</span>
      <span><strong>{card.name}</strong><br /><span className="dim">{size(card.bytes)}{card.note ? ` · ${card.note}` : ''}</span></span>
    </a>
  );
}

function Kzai({ card }: { card: KzaiCard }) {
  return (
    <div className="desk kzai">
      <h3>KZAI crowd</h3>
      <Markdown text={card.answer} />
      {card.evidence.length > 0 && <div className="chips">{card.evidence.map((e) => <span key={e} className="chip ev">{e}</span>)}</div>}
      <div className="foot mono dim">${card.cost_usd.toFixed(3)}</div>
    </div>
  );
}

function Research({ card }: { card: ResearchCard }) {
  return (
    <div className="desk research">
      <h3>Research</h3>
      <Markdown text={card.answer} />
      {card.sources.length > 0 && (
        <ol className="sources">
          {card.sources.map((s, i) => (
            <li key={i}><a href={s.url} target="_blank" rel="noreferrer noopener">{s.title || new URL(s.url).hostname}</a></li>
          ))}
        </ol>
      )}
      <div className="foot mono dim">${card.cost_usd.toFixed(3)}</div>
    </div>
  );
}

export function CardBody({ card }: { card: BoardCard }) {
  switch (card.card) {
    case 'plot': return <Plot card={card} />;
    case 'stats': return <Stats card={card} />;
    case 'table': return <Table card={card} />;
    case 'chart': return <Chart card={card} />;
    case 'file': return <File card={card} />;
    case 'kzai': return <Kzai card={card} />;
    case 'research': return <Research card={card} />;
    case 'vega': return <Vega card={card} />;
    case 'html': return <Html card={card} />;
  }
}

export function cardLabel(card: BoardCard): string {
  switch (card.card) {
    case 'chart': return card.chart;
    case 'kzai': return 'KZAI';
    case 'research': return 'Research';
    default: return card.id;
  }
}
