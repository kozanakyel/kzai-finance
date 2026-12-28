import { Link } from 'react-router-dom'
import { Container } from './layout/Container'
import { latest, publications, publicationDate, type Publication } from '../data/publications'

export function Cover({ paper, lazy = false }: { paper: Publication; lazy?: boolean }) {
  return <img src={paper.cover} alt="" width={540} height={401} loading={lazy ? 'lazy' : 'eager'}
    className="block h-auto w-full max-w-[540px] border border-hair" />
}

export function LatestResearch() {
  return (
    <section aria-label="Latest research" className="border-t border-hair bg-[#e6e9e6]">
      <Container className="grid items-center gap-4 py-5 md:grid-cols-[1fr_auto] md:gap-8">
        <Link to={latest.path} className="group grid grid-cols-[34%_1fr] items-center gap-4 md:grid-cols-[min(22vw,240px)_1fr] md:gap-9">
          <Cover paper={latest} />
          <div>
            <span className="pub-label">Latest research · {latest.label.split(' · ').pop()}</span>
            <h2 className="pub-heading my-2 text-[28px] group-hover:underline md:text-[42px]">{latest.headline}</h2>
            <p className="hidden max-w-lg leading-relaxed text-ink-dim md:block">{latest.brief}</p>
          </div>
        </Link>
        <div className="flex items-center gap-5 md:flex-col">
          <Link className="pub-button" to={latest.path}>Read the study →</Link>
          <Link className="pub-meta hover:underline" to="/research">All research →</Link>
        </div>
        {latest.finding && (
          <Link to={latest.path + '#finding'} className="group border-t border-hair pt-4 text-[15px] leading-relaxed text-ink-dim md:col-span-2">
            {latest.finding.short} <span className="pub-meta whitespace-nowrap group-hover:underline">Finding &amp; data →</span>
          </Link>
        )}
      </Container>
    </section>
  )
}

export function ResearchShelf() {
  return (
    <Container className="py-6 sm:py-9">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b-2 pb-5">
        <h1 className="pub-heading text-6xl sm:text-[76px]">Research</h1>
        <p className="max-w-md text-ink-dim">How do 38 simulated investors make decisions? Explore the experiments, the market record and the versions that failed.</p>
      </div>
      <section className="grid items-center gap-5 border-b-2 py-6 md:grid-cols-[42%_1fr] md:gap-12 md:py-8">
        <Link to={latest.path} aria-label={latest.headline}><Cover paper={latest} /></Link>
        <div>
          <span className="pub-label">{latest.label} · {publicationDate(latest.publishedOn)}</span>
          <h2 className="pub-heading my-4 max-w-[13ch] text-[44px] sm:text-[64px]">
            <Link className="hover:underline" to={latest.path}>{latest.headline}</Link>
          </h2>
          <p className="max-w-lg leading-relaxed text-ink-dim sm:text-lg">{latest.brief}</p>
          <div className="mt-6 flex items-center gap-6">
            <Link className="pub-button" to={latest.path}>Read the study →</Link>
            <a className="pub-meta border-b py-3" href={latest.pdfUrl}>Open PDF ↗</a>
          </div>
        </div>
      </section>
      <section id="papers" className="scroll-mt-24 pt-6">
        <h2 className="pub-heading text-4xl">Previous publications</h2>
        <div className="mt-6 grid grid-cols-2 gap-x-4 gap-y-8 lg:grid-cols-4 lg:gap-6">
          {publications.slice(1).map(p => (
            <div key={p.id}>
              <Link to={p.path} className="group block">
                <Cover paper={p} lazy />
                <div className="pub-meta mt-3 flex flex-wrap justify-between gap-1">{p.label}<time dateTime={p.publishedOn}>{publicationDate(p.publishedOn)}</time></div>
                <h3 className="pub-heading mt-2 text-xl group-hover:underline sm:text-[26px]">{p.headline}</h3>
              </Link>
              <a href={p.pdfUrl} className="pub-meta inline-block py-3 hover:underline" aria-label={p.label + ' PDF'}>Open PDF ↗</a>
            </div>
          ))}
        </div>
        <div className="pub-meta mt-4 flex flex-wrap gap-5 border-t border-hair pt-5">
          <a href="#versions">Compare versions ↓</a><a href="#log">Research log ↓</a><Link to="/how-it-works">Methodology →</Link>
        </div>
      </section>
    </Container>
  )
}
