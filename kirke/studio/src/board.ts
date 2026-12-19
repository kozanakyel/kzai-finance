import type { BoardCard, Msg } from './types';

const BOARD = new Set(['plot', 'stats', 'table', 'chart', 'file', 'kzai', 'research', 'vega', 'html']);

/** Every card the turns made, oldest first. Plots and files inside a KZAI or research answer get their own cards. */
export function boardCards(msgs: Msg[]): BoardCard[] {
  const out: BoardCard[] = [];
  let turn = 0;
  for (const m of msgs) {
    if (m.role === 'user') { turn += 1; continue; }
    for (const p of m.parts) {
      if (p.kind !== 'tool' || p.state !== 'done') continue;
      const o = p.output;
      if (!o || o.ok === false || !BOARD.has(o.card)) continue;
      out.push({ ...o, key: `${p.id}`, turn });
      if (o.card === 'kzai' || o.card === 'research') {
        (o.plots || []).forEach((pl: any, i: number) => out.push({ ...pl, card: 'plot', key: `${p.id}-p${i}`, turn }));
        (o.files || []).forEach((f: any, i: number) => out.push({ ...f, card: 'file', key: `${p.id}-f${i}`, turn }));
      }
    }
  }
  return out;
}

/** Which cards the owner hid or pinned in a conversation, kept in this browser. */
export type Marks = { hidden: string[]; pinned: string[] };
export function loadMarks(chat: number): Marks {
  try {
    return { hidden: [], pinned: [], ...JSON.parse(localStorage.getItem(`studio.marks.${chat}`) || '{}') };
  } catch {
    return { hidden: [], pinned: [] };
  }
}
export function saveMarks(chat: number, marks: Marks) {
  localStorage.setItem(`studio.marks.${chat}`, JSON.stringify(marks));
}
