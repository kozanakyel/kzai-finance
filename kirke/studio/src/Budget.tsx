import type { Budget, Status } from './types';

export const MODE_TEXT: Record<Budget['mode'], string> = {
  normal: 'Normal',
  eco: 'Eco',
  deepseek: 'DeepSeek',
  stop: 'Budget spent',
};

export function BudgetChip({ budget, onClick }: { budget: Budget; onClick: () => void }) {
  const used = budget.spent.total / budget.budget_usd;
  return (
    <button className={`budget-chip ${budget.mode}`} onClick={onClick} title={`$${budget.spent.total.toFixed(2)} of $${budget.budget_usd.toFixed(0)} spent this month`}>
      <span className="row"><span>Budget</span><span className="mono">${budget.left_usd.toFixed(2)} left of ${budget.budget_usd.toFixed(0)}</span></span>
      <span className="bar"><i style={{ width: `${Math.min(100, used * 100)}%` }} /></span>
    </button>
  );
}

/** Where this month's money went, and when the model steps down. */
export function BudgetPanel({ status, onClose }: { status: Status; onClose: () => void }) {
  const b = status.budget;
  const rows: [string, number][] = [['Chat turns', b.spent.chat], ['Compaction', b.spent.compaction], ['Weekly issue and other runs', b.spent.runs]];
  const mark = (at: number) => ({ left: `${at * 100}%` });
  return (
    <aside className="drawer" aria-label="Budget">
      <header>
        <h2>Budget</h2>
        <button className="link" onClick={onClose}>Close</button>
      </header>
      <div className="meter">
        <i style={{ width: `${Math.min(100, (b.spent.total / b.budget_usd) * 100)}%` }} />
        <span className="tick" style={mark(b.eco_at)}>eco</span>
        <span className="tick" style={mark(b.deepseek_at)}>DS</span>
      </div>
      <p className="mono">${b.spent.total.toFixed(2)} spent · ${b.left_usd.toFixed(2)} left this month · now {b.model.split(':').pop()}</p>
      <p className="dim">
        Sonnet until {Math.round(b.eco_at * 100)}%, Haiku until {Math.round(b.deepseek_at * 100)}%, then DeepSeek. At 100% paid
        tools stop. One turn may cost at most ${b.turn_cap_usd.toFixed(2)}.
      </p>
      <table>
        <tbody>
          {rows.map(([k, v]) => <tr key={k}><td>{k}</td><td className="n mono">${v.toFixed(2)}</td></tr>)}
        </tbody>
      </table>
      <h3>Conversations</h3>
      <table>
        <tbody>
          {status.conversations.map((c) => (
            <tr key={c.id}><td>{c.title || `Conversation ${c.id}`}</td><td className="n mono">{c.turns}</td><td className="n mono">${c.usd.toFixed(2)}</td></tr>
          ))}
        </tbody>
      </table>
    </aside>
  );
}
