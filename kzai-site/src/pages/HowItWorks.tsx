import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { BeliefFigure, BeliefKey } from '../components/diagrams/BeliefFigure'
import { Container } from '../components/layout/Container'
import { Questions } from '../components/ui/Questions'
import { StudyLink } from '../components/ui/StudyLink'
import { QUESTIONS, STEPS } from '../data/howItWorks'
import { usePageMeta } from '../hooks/usePageMeta'

/** The study behind each step, in the order of STEPS. */
const STUDIES = [
  <StudyLink id="v41" at="#biography-and-context" key="life">How much of a choice comes from the written life</StudyLink>,
  <StudyLink id="v3" at="#sec-newspaper" key="paper">How the shared paper is written</StudyLink>,
  <StudyLink id="v3" at="#sec-follows" key="follows">How people came to follow each other</StudyLink>,
  <StudyLink id="v41" at="#finding" key="voice">What changed when one voice was hidden</StudyLink>,
  <StudyLink id="v41" at="#a-change-in-repeatability" key="chance">How often an answer changes by itself</StudyLink>,
]

function Step({ n }: { n: number }) {
  const { figure, title, text, label } = STEPS[n]
  const wide = figure === 'trace'
  return (
    <section className={`border-t border-ink pt-4 ${wide ? 'lg:col-span-2' : ''}`}>
      <div className={wide ? 'lg:grid lg:grid-cols-2 lg:gap-x-16' : 'lg:min-h-[118px]'}>
        <h2 className="text-[26px] leading-[1.1] text-ink sm:text-[30px]">{n + 1}. {title}</h2>
        <p className={`mt-1.5 max-w-[34em] text-base leading-normal text-ink sm:text-[17px] sm:leading-relaxed ${wide ? 'lg:mt-0' : ''}`}>{text}</p>
      </div>
      <BeliefFigure name={figure} label={label} className={`mt-4 ${wide ? 'h-[398px] sm:h-[426px]' : figure === 'twice' || figure === 'answers' ? 'h-[256px] sm:h-[344px]' : 'h-[318px] sm:h-[350px]'}`} />
      <div className="mt-4">{STUDIES[n]}</div>
    </section>
  )
}

const link = 'inline-flex min-h-11 items-center text-ink underline underline-offset-4 sm:min-h-0'
const End = ({ id, title, children }: { id: string; title: string; children: ReactNode }) => (
  <section id={id} className="scroll-mt-24 border-t border-ink pt-4">
    <h2 className="text-[26px] leading-[1.1] text-ink sm:text-[30px]">{title}</h2>
    <div className="mt-2 max-w-[36em] text-base leading-normal text-ink sm:text-[17px] sm:leading-relaxed">{children}</div>
  </section>
)

export function HowItWorks() {
  usePageMeta(
    'How it works',
    'KZAI is a laboratory for behavioural finance: an artificial society of AI investors in which a belief can be followed from one person to a crowd, and the same moment can be lived again with one thing changed.',
  )

  return (
    <Container className="pb-20 pt-4 sm:pb-28 sm:pt-7">
      <header className="grid gap-x-14 gap-y-2 lg:grid-cols-2 lg:items-end">
        <h1 className="text-[32px] leading-[1.06] text-ink sm:text-5xl lg:text-[clamp(44px,4.3vw,60px)]">
          How a belief <br />becomes a crowd
        </h1>
        <p className="text-base leading-normal text-ink sm:text-[17px] sm:leading-relaxed">
          In a real market nobody can see a belief form, follow it between people, or live the same day twice. KZAI is a laboratory for behavioural finance where we can: an artificial society of AI investors.
        </p>
      </header>
      <BeliefFigure
        name="opening"
        label="A belief forms in one person, becomes a decision, is read by others, some of whom take it on, and ends as a pattern in a crowd that nobody decided. One real world, the same for everyone, runs under all of them."
        className="mt-3 h-[522px] sm:mt-5 sm:h-[clamp(400px,calc(100vh-345px),490px)]"
      />
      <div className="mt-3 flex flex-wrap items-center justify-between gap-x-8 gap-y-1 text-[14px] text-ink-soft">
        <BeliefKey />
        <p className="italic">All drawings on this page are illustrations, not data.</p>
      </div>

      <div className="mt-12 grid gap-x-16 gap-y-12 sm:mt-14 sm:gap-y-16 lg:grid-cols-2">
        {STEPS.map(({ figure }, n) => <Step key={figure} n={n} />)}
        <End id="limits" title="What it cannot tell us">
          <p>AI investors are not people, and one language model answers for all of them. What we find here is a question to ask of real investors, not an answer about them.</p>
        </End>
        <End id="record" title="Where the numbers are">
          <p>Every live day is stored and sealed, so a later change would show.</p>
          <p className="mt-2 flex flex-wrap gap-x-6">
            <Link to="/population" className={link}>The society today</Link>
            <Link to="/record" className={link}>What it did</Link>
            <Link to="/research" className={link}>What we found</Link>
          </p>
        </End>
      </div>

      <section id="questions" className="mt-12 scroll-mt-24 sm:mt-16">
        <Questions items={QUESTIONS} />
      </section>
    </Container>
  )
}
