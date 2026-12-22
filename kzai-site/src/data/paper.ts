/** Published reports in the public kzai-papers R2 bucket. Sources live in kzai/docs/paper/. */

export type PaperStat = {
  stat: string
  /** What the number counts, denominator included. */
  label: string
}

export type Paper = {
  id: 'v1' | 'v2' | 'v3' | 'v4'
  /** The system the paper takes apart. */
  system: string
  title: string
  shortTitle: string
  author: string
  affiliation: string
  version: string
  publishedOn: string
  window: string
  pdfUrl: string
  /** One paragraph for the paper's card. */
  summary: string
  /** Two sentences for a card; the PDF has the rest. */
  brief: string
  headline: readonly PaperStat[]
}

/**
 * The v1 headline numbers, exactly as the audit measured them. Every one
 * keeps its denominator — that rule is the reason these numbers exist at all.
 */
export const PAPER_NUMBERS = {
  runs: 31,
  hitRate: '23.3%',
  hitRateDetail: '7 of 30 one-day calls correct',
  neutralBaseline: '56.7%',
  correlations: '0 of 21',
  correlationsDetail:
    'signal-to-forward-return correlations significant (best p = 0.092 — exactly what zero signal looks like)',
  confidenceInversion: '0 of 16',
  confidenceInversionDetail:
    'calls with stated confidence above 0.2 were correct',
} as const

export const PAPER_V1: Paper = {
  id: 'v1',
  system: 'KZAI v1',
  title:
    'When Six Agents Always Have an Opinion: an Honest Negative Result from an LLM-Based Behavioral Market Simulation',
  shortTitle: 'The v1 post-mortem',
  author: 'Uğur Akyel',
  affiliation: 'KZAI Finance — independent research',
  version: 'report v1.0',
  publishedOn: '2026-08-15',
  window: '2026-07-13 → 2026-08-13',
  pdfUrl:
    'https://papers.kzai.org/kzai-v1-postmortem-v1.0.pdf',
  summary:
    `Six capital-weighted LLM investor archetypes, an adversarial market maker and a game theorist, reasoning daily over a curated six-source newspaper — audited against realized closes after ${PAPER_NUMBERS.runs} runs. ` +
    `Directional accuracy ${PAPER_NUMBERS.hitRate} at one day against ${PAPER_NUMBERS.neutralBaseline} for an always-NEUTRAL baseline, ${PAPER_NUMBERS.correlations} signal correlations significant, confidence anti-calibrated. ` +
    'The paper argues the honestly instrumented negative result is the actual contribution: the apparatus that falsified the product’s central claim is the only component that unambiguously worked.',
  brief:
    'Six LLM investor archetypes, a market maker and a game theorist, voting daily over a curated newspaper. It finished last against doing nothing; the apparatus that measured it was the one part that worked.',
  headline: [
    { stat: PAPER_NUMBERS.hitRate, label: `${PAPER_NUMBERS.hitRateDetail}, against ${PAPER_NUMBERS.neutralBaseline} for always-NEUTRAL` },
    { stat: PAPER_NUMBERS.correlations, label: 'signal-to-forward-return correlations significant' },
    { stat: PAPER_NUMBERS.confidenceInversion, label: PAPER_NUMBERS.confidenceInversionDetail },
  ],
}

export const PAPER_V2: Paper = {
  id: 'v2',
  system: 'KZAI v2',
  title: 'Thirty-Six Personas, Six If-Statements: a Second Negative Result from an LLM-Based Market Crowd',
  shortTitle: 'The v2 post-mortem',
  author: 'Uğur Akyel',
  affiliation: 'KZAI Finance — independent research',
  version: 'report v1.0',
  publishedOn: '2026-10-07',
  window: '2026-09-17 → 2026-10-03',
  pdfUrl:
    'https://papers.kzai.org/kzai-v2-postmortem-v1.0.pdf',
  summary:
    'The ledgered crowd that replaced v1: 36 named personas with wallets, each returning one order a day from an ordered list of numeric triggers, every order filled by an arithmetic ledger and the verdict computed from dollar flow with no model voting — audited over 17 live days. ' +
    'It again lost to always-NEUTRAL (6 of 17 against 11 of 17), and a plain transcription of its prompts reproduced every decision it made: the models were executing a checklist, not deciding. ' +
    'The paper separates making people different from letting them decide, and is why the crowd that runs today keeps risk mechanics in code and leaves the judgement to the person.',
  brief:
    'Thirty-six personas with wallets and a verdict from dollar flow, audited over 17 live days. A plain transcription of their prompts reproduced every decision: the models were running a checklist, not deciding.',
  headline: [
    { stat: '611 of 611', label: 'decisions reproduced by the prompts’ own rule table, on four model families' },
    { stat: '33 of 33', label: 'risk trims sized at exactly the worked example’s 15%' },
    { stat: '6 of 17', label: 'days on which all 36 people held' },
  ],
}

export const PAPER_V3: Paper = {
  id: 'v3',
  system: 'KZAI v3',
  title: 'A Society Layer for LLM Market Agents: Life Histories, Memory and Changing Social Ties in an Agent-Based Simulation of a Crypto Crowd',
  shortTitle: 'The v3 report',
  author: 'Uğur Akyel',
  affiliation: 'KZAI Finance — independent research',
  version: 'report v1.0',
  publishedOn: '2026-11-09',
  window: '2026-10-04 → 2026-11-08',
  pdfUrl:
    'https://papers.kzai.org/kzai-v3-postmortem-v1.0.pdf',
  summary:
    'The 38 persona agents ran live for 36 days while Bitcoin fell 12.5%. The rule table that reproduced every decision of the checklist crowd now reproduces 61.8% of theirs, and when a cohort traded its members almost never acted as one. But the people still read as cards, their follows never changed, they existed once a day, and the newspaper copied a Bitcoin example for months and missed a story that moved the whole market. ' +
    'The paper describes the society layer that replaced them: 38 people with written life histories and no type label, memory in layers, a follow ledger, two wake-ups a day decided by a choice model and voiced only when words are needed, and a newspaper split into a global edition and a coin desk. ' +
    'Its 36-day backfill is labelled as artificial; the society went live on these mechanics on 2026-11-09.',
  brief:
    'The persona agents ran 36 live days while Bitcoin fell 12.5%; their decisions no longer followed a rule table, but they still read as cards and their follows never changed. The paper sets out the society layer that replaced them.',
  headline: [
    { stat: '8 of 13', label: 'directional calls on the right side of the next close (written lives, 36-day backfill)' },
    { stat: '11 of 163', label: 'trading cohort-days on which everyone acted alike, against 20 of 26 for the checklist crowd' },
    { stat: '$0.38', label: 'one full live day: the paper, two wake-ups, sentiment and the close' },
  ],
}

export const PAPER_V4: Paper = {
  id: 'v4',
  system: 'KZAI Report IV',
  title: 'Who Called the Sell-Off? Order Attribution and Selective Exposure in a Society of LLM Market Agents',
  shortTitle: 'The v4 report',
  author: 'Uğur Akyel',
  affiliation: 'KZAI Finance — independent research',
  version: 'report v1.0',
  publishedOn: '2026-12-22',
  window: '2026-11-08 → 2026-12-21',
  pdfUrl: 'https://papers.kzai.org/kzai-v4-postmortem-v1.0.pdf',
  summary: 'We reconstructed 43 live Bitcoin verdicts from 1,634 investor-days. Removing stop losses from the recorded orders while keeping equity and other fills fixed turned all five bearish calls neutral. We also tested every possible placement of four invested days.',
  brief: 'Which orders drove the sell signals? All five bearish calls turned neutral when we removed stop losses from the ledger and held everything else fixed.',
  headline: [
    { stat: '4 of 5', label: 'bearish calls preceded a fall in Bitcoin' },
    { stat: '2 of 11', label: 'declines of at least 3% had a bearish warning' },
    { stat: '44,444 of 123,410', label: 'four-day schedules matched or beat the up-only rule' },
  ],
}

/** Newest first: the order the History page and the footer list them in. */
export const PAPERS: readonly Paper[] = [PAPER_V4, PAPER_V3, PAPER_V2, PAPER_V1]
