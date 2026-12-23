import { PAPERS } from './paper'

export const REPOSITORY = 'https://github.com/kozanakyel/kzai-finance'
const snapshot = REPOSITORY + '/tree/e3835cd3abde0c3970707e0e6a8c79a7d424e331'
const reports = {
  v1: ['when-six-agents-always-have-an-opinion', 'Report I'],
  v2: ['thirty-six-personas-six-if-statements', 'Report II'],
  v3: ['a-society-layer', 'Report III'],
  v4: ['who-called-the-sell-off', 'Report IV'],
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
