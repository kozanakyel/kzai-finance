import 'katex/dist/katex.min.css'
import { useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { Container } from '../components/layout/Container'
import { Cover } from '../components/ResearchShelf'
import { publicationDate, publications, type Publication } from '../data/publications'
import { usePageMeta } from '../hooks/usePageMeta'

export function Reader({ paper, html }: { paper: Publication; html: string }) {
  usePageMeta(paper.title, paper.brief)
  const index = publications.indexOf(paper)
  const contents = useRef<HTMLDetailsElement>(null)
  const progress = useRef<HTMLProgressElement>(null)
  const chart = useRef<HTMLDialogElement>(null)
  const sections = [...html.matchAll(/<h2[^>]* id="([^"]+)"[^>]*>(.*?)<\/h2>/gs)]
  const citation = [
    '@techreport{akyel' + paper.id + ',',
    '  author = {Akyel, Uğur},',
    '  title = {' + paper.title + '},',
    '  institution = {KZAI Finance},',
    '  number = {' + paper.label + '},',
    '  year = {' + paper.publishedOn.slice(0, 4) + '},',
    '  url = {' + paper.pdfUrl + '}',
    '}',
  ].join('\n')

  useEffect(() => {
    const menu = contents.current!
    const media = window.matchMedia('(min-width: 1024px)')
    function resize() { menu.open = media.matches }
    function scroll() {
      if (progress.current) progress.current.value = window.scrollY / Math.max(1, document.documentElement.scrollHeight - window.innerHeight)
    }
    resize()
    scroll()
    media.addEventListener('change', resize)
    window.addEventListener('scroll', scroll, { passive: true })
    return () => {
      media.removeEventListener('change', resize)
      window.removeEventListener('scroll', scroll)
    }
  }, [])

  return (
    <Container className="py-7">
      <progress className="reading-progress" ref={progress} max={1} aria-label="Reading progress" />
      <Link to="/research" className="pub-meta">← All research</Link>
      <article itemScope itemType="https://schema.org/ScholarlyArticle">
        <div className="grid grid-cols-1 items-center gap-6 border-b-2 py-8 lg:grid-cols-[1fr_320px]">
          <div>
            <span className="pub-label">{paper.label}</span>
            <h1 itemProp="headline" className="pub-heading my-4 text-[clamp(34px,10vw,68px)] wrap-anywhere">{paper.headline}
              <span className="mt-4 block font-sans text-xl leading-snug tracking-normal text-ink-dim">{paper.title.slice(paper.headline.length).replace(/^:\s*/, '')}</span>
            </h1>
            <span itemProp="author">{paper.author}</span> · <time itemProp="datePublished" dateTime={paper.publishedOn}>{publicationDate(paper.publishedOn)}</time>
            <div className="mt-6 flex flex-wrap items-center gap-5">
              <a className="pub-button" itemProp="url" href={paper.pdfUrl}>Open PDF ↗</a>
              <a className="pub-meta" href={paper.source}>Source &amp; data ↗</a>
              {paper.study && <a className="pub-meta" href={paper.study}>Study archive ↗</a>}
              <a className="pub-meta" href="#citation">Cite ↓</a>
            </div>
          </div>
          <div className="hidden lg:block"><Cover paper={paper} /></div>
        </div>
        {paper.finding && (
          <section id="finding" aria-label="Finding in short" className="scroll-mt-28 border-b border-hair py-6">
            <span className="pub-label">Finding in short</span>
            <p className="my-3 max-w-3xl text-lg leading-relaxed">{paper.finding.text}</p>
            <p className="max-w-3xl text-[15px] leading-relaxed text-ink-dim">{paper.finding.limits}</p>
            <div className="mt-2 flex flex-wrap gap-x-6">
              <a className="pub-meta py-3" href={paper.finding.method}>Method ↓</a>
              <a className="pub-meta py-3" href={paper.finding.result}>Result file, lines 24–34 ↗</a>
            </div>
          </section>
        )}
        <div className="grid grid-cols-1 items-start gap-6 py-6 lg:grid-cols-[260px_minmax(0,740px)] lg:gap-20">
          <details ref={contents} className="lg:sticky lg:top-28 lg:max-h-[calc(100vh-8rem)] lg:overflow-auto">
            <summary className="pub-meta cursor-pointer border-b border-hair pb-3">Contents</summary>
            {sections.map(([, id, title]) => (
              <a className="block py-2 text-sm text-ink-soft hover:underline" href={'#' + id} key={id}
                onClick={() => { if (innerWidth < 1024) contents.current!.open = false }}>
                {title.replace(/<[^>]*>/g, '').replaceAll('&amp;', '&')}
              </a>
            ))}
          </details>
          <div className="min-w-0">
            {/* Static, reviewed HTML from the published papers. No runtime content or API input. */}
            <div className="paper-body" itemProp="articleBody" dangerouslySetInnerHTML={{ __html: html }}
              onClick={event => {
                const target = (event.target as Element).closest('a[data-chart]')?.querySelector('img')
                if (!target || !chart.current) return
                event.preventDefault()
                const img = chart.current.querySelector('img')!
                img.src = target.src
                img.alt = target.alt
                chart.current.showModal()
              }} />
            <section className="mt-10 scroll-mt-28 border-t border-hair py-6" id="citation">
              <h2 className="pub-heading text-3xl">Cite this study</h2>
              <pre className="my-4 bg-panel-2 p-4 text-sm whitespace-pre-wrap wrap-anywhere select-all">{citation}</pre>
              <a className="pub-button" href={paper.pdfUrl}>Open PDF ↗</a>
            </section>
          </div>
        </div>
      </article>
      <dialog ref={chart} className="fixed inset-0 m-auto max-h-[92vh] max-w-[95vw] overflow-auto bg-white p-4 backdrop:bg-black/75">
        <button type="button" className="pub-button sticky top-0 left-0" onClick={() => chart.current?.close()}>Close ×</button>
        <img alt="" className="w-[max(900px,88vw)] max-w-none" />
      </dialog>
      <nav className="grid gap-6 border-t border-hair py-6 sm:grid-cols-2" aria-label="Other publications">
        {[index + 1, index - 1].map((i, n) => publications[i] && (
          <Link key={i} to={publications[i].path} className="pub-heading text-2xl hover:underline">
            <span className="pub-meta mb-2 block">{n ? 'Newer →' : '← Older'}</span>{publications[i].headline}
          </Link>
        ))}
      </nav>
    </Container>
  )
}
