/**
 * The daily simulation pipeline, in plain language, for the homepage
 * "How it works" stepper. Mirrors the Phase 1 → Phase 2 chain described in
 * the juve backend docs (price → news → sentiment → agents → pressure →
 * game theory → SimulationResult).
 */

export type PipelineStep = {
  id: string
  title: string
  /** One-sentence plain-language summary, shown prominently. */
  plain: string
  /** Supporting detail, shown smaller. */
  detail: string
}

export const PIPELINE: PipelineStep[] = [
  {
    id: 'ingest',
    title: 'The market goes in',
    plain:
      'Price history, news from six independent sources, and social sentiment are collected for the day.',
    detail:
      'No single feed decides the narrative — prices come through a multi-provider layer and news is triangulated across outlets.',
  },
  {
    id: 'agents',
    title: 'Six agents read it',
    plain:
      'Six simulated market participants — from the FOMO trader to the Whale — each react to the same data in character.',
    detail:
      'Each archetype has its own risk tolerance and its own sensitivity to news, charts and sentiment, based on documented behavioral-finance biases.',
  },
  {
    id: 'pressure',
    title: 'Their votes are weighted by money',
    plain:
      'Each agent’s decision is weighted by the capital it controls — not by headcount — and aggregated into a single pressure index.',
    detail:
      'A thousand small accounts buying matters less than one whale selling. That is why crowd mood and market direction so often disagree.',
  },
  {
    id: 'game-theory',
    title: 'Game theory asks who profits',
    plain:
      'A game-theory layer asks: if the crowd is positioned one way, who makes money by pushing the other way?',
    detail:
      'This is where traps are detected — the setups where a market-maker is incentivized to hunt the crowd’s stop-losses before the real move.',
  },
  {
    id: 'result',
    title: 'One verdict comes out',
    plain:
      'The result is a directional bias with a confidence score, a trap probability, and — always — the condition that would prove it wrong.',
    detail:
      'Every run is logged to an append-only record and scored later against honest baselines. Nothing is quietly deleted.',
  },
]
