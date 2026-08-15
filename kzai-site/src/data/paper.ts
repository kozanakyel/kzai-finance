/**
 * The v1 post-mortem paper — the single source of truth for its title,
 * links and headline numbers, so they cannot drift between the pages that
 * cite them. Source: juve/docs/paper/main.typ and
 * juve/docs/notes/2026-08-14-reality-audit.md.
 *
 * The PDF is served by this site from public/paper/ — same origin, no
 * dependency on GitHub being up.
 */

export const PAPER = {
  title:
    'When Six Agents Always Have an Opinion: an Honest Negative Result from an LLM-Based Behavioral Market Simulation',
  shortTitle: 'The v1 post-mortem',
  author: 'Uğur Akyel',
  affiliation: 'KZAI Finance — independent research',
  version: 'report v1.0',
  publishedOn: '2026-08-15',
  window: '2026-07-13 → 2026-08-13',
  /** Served from public/, so Netlify matches the real file before the SPA fallback. */
  pdfPath: '/paper/kzai-v1-postmortem-v1.0.pdf',
  githubUrl:
    'https://github.com/kozanakyel/kzai-finance/blob/main/docs/paper/kzai-v1-postmortem-v1.0.pdf',
} as const

/**
 * The headline numbers, exactly as the audit measured them. Every one keeps
 * its denominator — that rule is the reason these numbers exist at all.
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
