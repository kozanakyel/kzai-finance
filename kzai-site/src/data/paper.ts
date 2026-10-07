/**
 * The post-mortem papers — the single source of truth for their titles,
 * links, summaries and headline numbers, so they cannot drift between the
 * pages that cite them. Sources: juve/docs/paper/main.typ with
 * juve/docs/notes/2026-08-14-reality-audit.md (v1), and
 * juve/docs/paper/v2/main.typ with juve/docs/paper/v2/figures/metrics.json (v2).
 *
 * The PDFs are hosted on Supabase public storage — the GitHub repo is
 * private, so there is no public GitHub link to offer.
 */

export type PaperStat = {
  stat: string
  /** What the number counts, denominator included. */
  label: string
}

export type Paper = {
  id: 'v1' | 'v2'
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
    'https://gumcnueyyxpmruwymehz.supabase.co/storage/v1/object/public/articles/kzai-v1-postmortem-v1.0.pdf',
  summary:
    `Six capital-weighted LLM investor archetypes, an adversarial market maker and a game theorist, reasoning daily over a curated six-source newspaper — audited against realized closes after ${PAPER_NUMBERS.runs} runs. ` +
    `Directional accuracy ${PAPER_NUMBERS.hitRate} at one day against ${PAPER_NUMBERS.neutralBaseline} for an always-NEUTRAL baseline, ${PAPER_NUMBERS.correlations} signal correlations significant, confidence anti-calibrated. ` +
    'The paper argues the honestly instrumented negative result is the actual contribution: the apparatus that falsified the product’s central claim is the only component that unambiguously worked.',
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
    'https://gumcnueyyxpmruwymehz.supabase.co/storage/v1/object/public/articles/kzai-v2-postmortem-v1.0.pdf',
  summary:
    'The ledgered crowd that replaced v1: 36 named personas with wallets, each returning one order a day from an ordered list of numeric triggers, every order filled by an arithmetic ledger and the verdict computed from dollar flow with no model voting — audited over 17 live days. ' +
    'It again lost to always-NEUTRAL (6 of 17 against 11 of 17), and a plain transcription of its prompts reproduced every decision it made: the models were executing a checklist, not deciding. ' +
    'The paper separates making people different from letting them decide, and is why the crowd that runs today keeps risk mechanics in code and leaves the judgement to the person.',
  headline: [
    { stat: '611 of 611', label: 'decisions reproduced by the prompts’ own rule table, on four model families' },
    { stat: '33 of 33', label: 'risk trims sized at exactly the worked example’s 15%' },
    { stat: '6 of 17', label: 'days on which all 36 people held' },
  ],
}

/** Newest first: the order the History page and the footer list them in. */
export const PAPERS: readonly Paper[] = [PAPER_V2, PAPER_V1]
