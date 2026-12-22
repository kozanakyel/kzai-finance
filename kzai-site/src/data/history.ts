/**
 * The History page's framing around the post-mortems: where each paper
 * sits in time, and what the v1 audit's five priorities became. Source:
 * juve/README.md ("History"), docs/plans/015-ledgered-crowd.md and
 * docs/paper/v2/main.typ.
 */

export type HistoryEvent = {
  id: string
  date: string
  title: string
  body: string
}

export const TIMELINE: HistoryEvent[] = [
  {
    id: 'v1',
    date: '2026-07-13 → 08-13',
    title: 'v1: six agents and a vote',
    body:
      'Six archetype agents, a language-model market maker and game theorist, a weighted vote. 31 runs scored 23.3% at one day against a 56.7% always-neutral baseline; confidence anti-calibrated. Published as the post-mortem below; the bolt-ons were removed on 2026-08-15.',
  },
  {
    id: 'second-window',
    date: '2026-08-15 → 09-15',
    title: 'The second window: a template verdict',
    body:
      'The reset chain ran 21 more days. Its verdict turned out to be a template: the crowd sells, the market maker calls it short, the game theorist calls a bear trap, the vote prints bullish 0.60 to 0.40. Eighteen of 21 days bullish through a +20% month; 16 of 126 archetype decisions were buys; the whale bought once. The structural cause: nothing in the chain had state or money.',
  },
  {
    id: 'plan-015',
    date: '2026-09-17',
    title: 'The ledgered crowd',
    body:
      'Thirty-six named people with wallets replaced the six-archetype chain in the daily pipeline. A 33-day replay of stored papers reproduced the ordering the behavioral literature predicts for a rally — FOMO first, speculators last — without anyone telling the crowd. The live record starts 2026-09-17 from fresh wallets.',
  },
  {
    id: 'plan-016',
    date: '2026-09-18',
    title: 'The old chain is deleted',
    body:
      'The six-archetype chain, its report and PDF renderers and their commands were removed from the codebase — about 2,800 lines. The 21 stored verdicts stay in the database and remain scoreable; the code lives in git history and its behaviour in the paper.',
  },
  {
    id: 'plan-019',
    date: '2026-10-04',
    title: 'From a rule table to people who decide',
    body:
      'A replay showed that 611 of 611 stored decisions of the ledgered crowd were reproduced by sixty lines of Python: the model had been executing a 22-predicate checklist, not judging. The crowd was rebuilt as written persona agents in 21 sub-types, each with a home folder: reflexes that run in code before any model call, an attention level that decides who looks, two rounds a day in which the early movers post and the rest read and reply, up to four read-only tools, a validator that checks every quote and number, weekly beliefs written on Sundays, and a checklist audit stored every day so the change stays measurable. The verdict is unchanged — pure dollar flow, no model votes — with the belief balance published beside it. Population the persona agents starts on the 2026-10-04 market day (run that night) from fresh wallets; the checklist crowd stays on record.',
  },
  {
    id: 'v2-paper',
    date: '2026-10-07',
    title: 'The v2 post-mortem',
    body:
      'The ledgered crowd’s live window (2026-09-17 → 10-03, the checklist crowd) was written up as a second paper: 611 of 611 decisions reproduced by the prompts’ own rule table on four model families, 33 of 33 risk trims sized at exactly the worked example’s 15%, 6 of 17 days frozen with all 36 people holding, and 6 of 17 verdicts correct against 11 of 17 for always-neutral. Published beside the first, below.',
  },
  {
    id: 'v3-live',
    date: '2026-11-09',
    title: 'The crowd becomes a society',
    body:
      'The 38 persona agents were replaced by a society of 38 people with written life histories: a first-person story for each person and no type label in any prompt, memory in layers (two weeks of journal, weekly and monthly notes, a notebook to open older days), follows that can change, a shared memory of notable days, and two wake-ups a day at 08:00 and 16:00 UTC in which a choice model decides who looks and a language model writes only when there is something to say. The newspaper became a global edition made once a day for every coin plus a desk per coin, with 10 to 15 searches a day. The verdict is unchanged.',
  },
  {
    id: 'v3-paper',
    date: '2026-11-09',
    title: 'The v3 report',
    body:
      'The persona agents’ 36 live days (2026-10-04 → 11-08) and the design that replaced them were written up as a third paper: the rule table now reproduces 61.8% of decisions rather than all of them, trading cohorts acted alike on 11 of 163 days against 20 of 26 before, and the written lives’ 36-day backfill, labelled as artificial, called direction 13 times and was right 8. Published beside the first two, below.',
  },
  {
    id: 'v4-paper',
    date: '2026-12-22',
    title: 'Who Called the Sell-Off?',
    body: 'The fourth report audits 43 live decisions by the written lives. Stop losses accounted for 83.9% of dollars sold. Four of five bearish calls preceded a decline, but only two of eleven declines of at least 3% received a warning.',
  },
]

export type AuditMapping = {
  id: string
  priority: string
  pointedTo: string
  shipped: string
  status: 'shipped' | 'open'
}

/** The five priorities the 2026-08-14 audit pointed to, and what each became. */
export const AUDIT_TO_CROWD: AuditMapping[] = [
  {
    id: 'unfreeze',
    priority: 'Priority 1',
    pointedTo: 'Unfreeze the heavy agents — the Methodical Investor held 31 of 31 runs, the Whale moved once.',
    shipped:
      'Wallets and caps. In the checklist crowd the whale was one person with the largest wallet, a loss tolerance and a patience; the persona agents splits the same capital across three. They accumulate and distribute on their own rules, and their action is public to everyone else the next morning.',
    status: 'shipped',
  },
  {
    id: 'no-signal',
    priority: 'Priority 2',
    pointedTo: 'A real "no signal" branch — the vote had no structural way to say nothing is happening.',
    shipped:
      'Verdict by flow with a margin. Unless net order flow clears a fixed share of crowd equity, the day is neutral. On the first live day of the checklist crowd everyone held and the verdict was neutral.',
    status: 'shipped',
  },
  {
    id: 'fidelity',
    priority: 'Priority 3',
    pointedTo: 'The fidelity experiment — swap one newspaper section and measure which archetypes move.',
    shipped:
      'Per-person reading maps. Each person receives only their sections at their own depth, and the input to every call is hashed and stored, so the experiment is a query over rows.',
    status: 'shipped',
  },
  {
    id: 'chain-memory',
    priority: 'Priority 4',
    pointedTo: 'Chain memory across days — each day stood alone; nobody held a position overnight.',
    shipped:
      'State carried day to day. Yesterday’s wallet is marked to today’s close; drawdown, losing streak, regret and mood are computed and handed to the person with their own last journal lines.',
    status: 'shipped',
  },
  {
    id: 'grounded-fractions',
    priority: 'Priority 5',
    pointedTo: 'Grounded population and capital fractions from on-chain wealth cohorts.',
    shipped:
      'Still open. Head counts and wallet totals follow reasoned population and capital shares; on-chain cohort data would turn them into measured quantities.',
    status: 'open',
  },
]
