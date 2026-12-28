import { PAPERS } from './paper'

export const REPOSITORY = 'https://github.com/kozanakyel/kzai-finance'
const snapshot = REPOSITORY + '/tree/e3835cd3abde0c3970707e0e6a8c79a7d424e331'
const reports = {
  v1: ['when-six-agents-always-have-an-opinion', 'Report I'],
  v2: ['thirty-six-personas-six-if-statements', 'Report II'],
  v3: ['a-society-layer', 'Report III'],
  v4: ['who-called-the-sell-off', 'Report IV'],
}

// One result in short, with its scope and interval, and the way to check it.
export type Finding = { short: string; text: string; limits: string; method: string; result: string }

const finding: Finding = {
  short: 'On ten replayed nights, hiding one simulated trader’s posts changed exposed readers’ choices by 21.1 points beyond repeat noise (95% interval 6.8 to 35.4).',
  text: 'When FOMO-03’s posts were hidden, the readers exposed to them chose differently between buy, hold and sell: 21.1 percentage points beyond the disagreement between repeated answers (95% interval 6.8 to 35.4).',
  limits: 'Ten replayed Bitcoin nights in a falling market, 100 person-nights, exposed readers only, all simulated. This measures a difference in choices, not money moved or a chain reaction.',
  method: '#estimating-change-above-noise',
  // Pinned to the study's commit, so the line numbers stay right.
  result: REPOSITORY + '/blob/e3835cd3abde0c3970707e0e6a8c79a7d424e331/research/society-exam/results/pilot_c.json#L24-L34',
}

const note = {
  id: 'v41',
  label: 'Research Note I · V4.1',
  slug: '38-voices-how-many-minds',
  author: 'Uğur Akyel',
  title: '38 Voices, How Many Minds? Biography, Social Influence and Repeatability in a Society of Language-Model Investors',
  headline: '38 Voices, How Many Minds?',
  brief: 'We removed trading instructions from 16 biographies. The investors’ choices looked similar, but their answers became harder to reproduce.',
  publishedOn: '2026-12-23',
  pdfUrl: 'https://papers.kzai.org/kzai-v4.1-research-note-1.pdf',
  source: REPOSITORY + '/tree/main/kzai/docs/paper/v4.1',
  study: snapshot + '/research/society-exam',
  finding: finding as Finding | null,
}

// The homepage, archive, article navigation and static routes share one chronology.
export const publications = [
  note,
  ...PAPERS.map(({id, title, author, publishedOn, pdfUrl, brief}) => ({
    id, title, author, publishedOn, pdfUrl, brief,
    headline: title.split(':')[0].split('? ')[0] + (title.includes('? ') ? '?' : ''),
    slug: reports[id][0],
    label: reports[id][1],
    source: snapshot + '/kzai/docs/paper' + (id === 'v1' ? '' : '/' + id),
    study: '',
    finding: null,
  })),
].map(p => ({ ...p, path: '/research/' + p.slug, cover: '/research/' + p.id + '.webp' }))
  .sort((a, b) => b.publishedOn.localeCompare(a.publishedOn))

export type Publication = (typeof publications)[number]
export const latest = publications[0]
export function publicationDate(date: string) {
  return new Date(date).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })
}

export function citationTags(paper: Publication, url: string) {
  return {
    citation_title: paper.title,
    citation_author: paper.author,
    citation_publication_date: paper.publishedOn.replaceAll('-', '/'),
    citation_pdf_url: paper.pdfUrl,
    citation_abstract_html_url: url,
    citation_technical_report_institution: 'KZAI Finance',
  }
}
