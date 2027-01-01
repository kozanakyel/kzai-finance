import type { CSSProperties } from 'react';
import type { Copy } from '../copy';

// /how-it-works: the method, told the way a paper tells it. Figure 1 is the procedure, step by step, with who
// does each one; the table is the sceptic agent's own list; Figure 2 is one real week put to one of those
// tests; the last part is what the method cannot show. The steps are the ones in kirke/agents/letter,
// kirke/agents/sceptic, kirke/app/crowd and kirke/app/agents/guards/letter.py: change them together.
// The Kirke README shows Figure 1 as a picture (docs/readme/kirke-method.png).

type Who = 'code' | 'agent' | 'person';

// KZAI's stored sales, 8 to 14 November 2026, in dollars: by decision, by orders set in advance, and how many
// of those orders fired. From kzai.org/api/crowd/days/BTCUSDT/<date>, split by each sale's order_source.
const WEEK: [string, number, number, number][] = [
  ['8', 12241, 0, 0],
  ['9', 7384, 170311, 4],
  ['10', 5228, 314126, 6],
  ['11', 3374, 0, 0],
  ['12', 2916, 219875, 10],
  ['13', 8638, 0, 0],
  ['14', 2168, 0, 0],
];
const PEAK = Math.max(...WEEK.map(([, chosen, orders]) => chosen + orders));
const usd = (n: number) => `$${n.toLocaleString('en-US')}`;
const short = (n: number) => `$${Math.round(n / 1000)}K`;

const wrap: CSSProperties = { maxWidth: 1040, margin: '0 auto' };

function Mark({ who }: { who: Who }) {
  return <i className={`k-m-mark k-m-${who}`} aria-hidden="true" />;
}

function Procedure({ t }: { t: Copy }) {
  const step = (i: number) => {
    const s = t.methodSteps[i];
    return (
      <li className="k-m-step" key={s.title}>
        <span className="k-m-n">{i + 1}</span>
        <div>
          <span className="k-m-who"><Mark who={s.who} />{s.by}</span>
          <h3>{s.title}</h3>
          <p>{s.text}</p>
          {i === 1 && <p className="k-m-formula">{t.methodFormula}<span>{t.methodFormulaNote}</span></p>}
          {i === 3 && (
            <dl className="k-m-out">
              {t.methodOutcomes.map(([name, what]) => <div key={name}><dt>{name}</dt><dd>{what}</dd></div>)}
            </dl>
          )}
        </div>
      </li>
    );
  };
  return (
    <figure className="k-m-fig" id="figure-1">
      <div className="k-m-sources">
        {t.methodSources.map((s) => (
          <div key={s.kind}>
            <span className="k-m-who">{s.kind}</span>
            <h3>{s.name}</h3>
            <ul>{s.items.map((item) => <li key={item}>{item}</li>)}</ul>
          </div>
        ))}
      </div>
      <div className="k-m-join" aria-hidden="true" />
      <ol className="k-m-steps">
        {step(0)}
        {step(1)}
        <li className="k-m-loop">
          <ol>{step(2)}{step(3)}</ol>
          <span className="k-m-back">{t.methodBack}</span>
        </li>
        {step(4)}
        {step(5)}
      </ol>
      <figcaption><b>{t.methodFig1}</b> {t.methodFig1Text}</figcaption>
    </figure>
  );
}

function Example({ t }: { t: Copy }) {
  return (
    <figure className="k-m-fig">
      <ul className="k-m-legend">
        <li><i style={{ background: 'var(--kirke)' }} />{t.exampleOrders}</li>
        <li><i style={{ background: '#3D94C0' }} />{t.exampleChosen}</li>
      </ul>
      <div className="k-m-bars" role="img" aria-label={t.exampleAlt}>
        {WEEK.map(([day, chosen, orders]) => (
          <div key={day} title={`${day} November: ${usd(orders)} ${t.exampleOrders}, ${usd(chosen)} ${t.exampleChosen}`}>
            <span>{short(chosen + orders)}</span>
            {orders > 0 && <i style={{ height: `${(orders / PEAK) * 200}px`, background: 'var(--kirke)' }} />}
            <i style={{ height: `${Math.max((chosen / PEAK) * 200, 2)}px`, background: '#3D94C0' }} />
            <b>{day}</b>
          </div>
        ))}
      </div>
      <figcaption><b>{t.methodFig2}</b> {t.methodFig2Text}</figcaption>
      <details className="k-m-data">
        <summary>{t.exampleTable}</summary>
        <table>
          <thead><tr>{t.exampleHead.map((h) => <th key={h} scope="col">{h}</th>)}</tr></thead>
          <tbody>{WEEK.map(([day, chosen, orders, n]) => <tr key={day}><th scope="row">{day}</th><td>{usd(chosen)}</td><td>{usd(orders)}</td><td>{n}</td></tr>)}</tbody>
        </table>
      </details>
    </figure>
  );
}

export function HowKirkeWorks({ t }: { t: Copy }) {
  return (
    <main className="k-m">
      <header style={wrap}>
        <div className="k-eyebrow-v2">{t.methodEyebrow}</div>
        <h1>{t.methodTitle}</h1>
        <p className="k-m-lede">{t.methodLede}</p>
      </header>

      <section style={wrap} aria-labelledby="m-1">
        <h2 id="m-1"><span>1</span>{t.methodProcedure}</h2>
        <Procedure t={t} />
      </section>

      <section style={wrap} aria-labelledby="m-2">
        <h2 id="m-2"><span>2</span>{t.methodTests}</h2>
        <p className="k-m-text">{t.methodTestsText}</p>
        <dl className="k-m-tests">
          {t.methodTestList.map(([dull, test]) => <div key={dull}><dt>{dull}</dt><dd>{test}</dd></div>)}
        </dl>
      </section>

      <section style={wrap} aria-labelledby="m-3">
        <h2 id="m-3"><span>3</span>{t.exampleTitle}</h2>
        <div className="k-m-example">
          <dl className="k-m-claim">
            {t.exampleSteps.map(([name, what]) => <div key={name}><dt>{name}</dt><dd>{what}</dd></div>)}
          </dl>
          <Example t={t} />
        </div>
      </section>

      <section style={wrap} aria-labelledby="m-4">
        <h2 id="m-4"><span>4</span>{t.methodLimits}</h2>
        <ul className="k-m-limits">
          {t.methodLimitList.map(([what, why]) => <li key={what}><b>{what}</b> {why}</li>)}
        </ul>
      </section>

      <section style={wrap} aria-labelledby="m-5">
        <h2 id="m-5"><span>5</span>{t.methodQuestions}</h2>
        <p className="k-m-text">{t.methodQuestionsText}</p>
        <p className="k-m-links">
          <a href="https://github.com/kozanakyel/kzai-finance/tree/main/kirke">{t.methodCode}</a>
          <a href="https://kzai.org/how-it-works">{t.methodKzai}</a>
          <a href="/weekly">{t.allIssues}</a>
        </p>
      </section>
    </main>
  );
}
