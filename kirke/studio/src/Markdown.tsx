import { EvChip } from './EvChip';
import { Fragment, type ReactNode } from 'react';

// A small Markdown reader for Kirke's answers: paragraphs, - and 1. lists, **bold**, *italic*, `code`,
// [links](https://...), evidence ids (E12) and memory ids (M3) as chips, and simple | tables |.
// Text is never set as HTML.

function inline(text: string, key: string): ReactNode[] {
  const out: ReactNode[] = [];
  const re = /(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|`[^`]+`|\[[^\]]+\]\(https?:\/\/[^)\s]+\)|\b[EM]\d{1,5}\b)/g;
  let last = 0;
  let m: RegExpExecArray | null;
  let i = 0;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(text.slice(last, m.index));
    const t = m[0];
    const k = `${key}-${i++}`;
    if (t.startsWith('**')) out.push(<strong key={k}>{t.slice(2, -2)}</strong>);
    else if (t.startsWith('`')) out.push(<code key={k}>{t.slice(1, -1)}</code>);
    else if (t.startsWith('[')) {
      const mm = /^\[([^\]]+)\]\((.+)\)$/.exec(t)!;
      out.push(<a key={k} href={mm[2]} target="_blank" rel="noreferrer noopener">{mm[1]}</a>);
    } else if (t.startsWith('*')) out.push(<em key={k}>{t.slice(1, -1)}</em>);
    else out.push(t[0] === 'E' ? <EvChip key={k} id={t} /> : <span key={k} className="chip mem">{t}</span>);
    last = m.index + t.length;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

export function Markdown({ text }: { text: string }) {
  // A heading or sentence followed straight by list lines ("**Notes:**\n- a\n- b") is two blocks: split it there.
  const kind = (l: string) => (/^\s*[-*•]\s+/.test(l) ? 'ul' : /^\s*\d+[.)]\s+/.test(l) ? 'ol' : /^\s*\|/.test(l) ? 'table' : 'p');
  const lines = text.replace(/\r/g, '').split('\n');
  const joined = lines.map((l, i) => (i > 0 && l.trim() && lines[i - 1].trim() && kind(l) !== kind(lines[i - 1]) ? `\n${l}` : l)).join('\n');
  const blocks = joined.split(/\n{2,}/);
  return (
    <div className="md">
      {blocks.map((block, b) => {
        const lines = block.split('\n').filter((l) => l.trim());
        if (!lines.length) return null;
        if (lines.every((l) => /^\s*[-*•]\s+/.test(l)))
          return <ul key={b}>{lines.map((l, i) => <li key={i}>{inline(l.replace(/^\s*[-*•]\s+/, ''), `${b}-${i}`)}</li>)}</ul>;
        if (lines.every((l) => /^\s*\d+[.)]\s+/.test(l)))
          // Items split by blank lines arrive one per block: keep the model's own number, not 1 every time.
          return <ol key={b} start={Number(/^\s*(\d+)/.exec(lines[0])![1])}>{lines.map((l, i) => <li key={i}>{inline(l.replace(/^\s*\d+[.)]\s+/, ''), `${b}-${i}`)}</li>)}</ol>;
        if (lines.length >= 2 && lines.every((l) => l.trim().startsWith('|'))) {
          const rows = lines.filter((l) => !/^\s*\|[\s:|-]+\|\s*$/.test(l)).map((l) => l.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim()));
          return (
            <div className="scroll" key={b}>
              <table>
                <thead><tr>{rows[0].map((c, i) => <th key={i}>{inline(c, `${b}-h${i}`)}</th>)}</tr></thead>
                <tbody>{rows.slice(1).map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j}>{inline(c, `${b}-${i}-${j}`)}</td>)}</tr>)}</tbody>
              </table>
            </div>
          );
        }
        const heading = /^#{1,4}\s+(.*)$/.exec(lines[0]);
        if (heading && lines.length === 1) return <h4 key={b}>{inline(heading[1], `${b}`)}</h4>;
        return (
          <p key={b}>
            {lines.map((l, i) => <Fragment key={i}>{i > 0 && <br />}{inline(l.replace(/^#{1,4}\s+/, ''), `${b}-${i}`)}</Fragment>)}
          </p>
        );
      })}
    </div>
  );
}
