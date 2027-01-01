import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Container } from '../components/layout/Container'
import { Questions } from '../components/ui/Questions'
import { StudyLink } from '../components/ui/StudyLink'
import { OneDay, Procedure } from '../components/diagrams/HowItWorksArt'
import { CHANNELS, KNOWS, LIMITS, NOT_TOLD, PAPER_SECTIONS, QUESTIONS } from '../data/howItWorks'
import { SITE } from '../data/site'
import { usePageMeta } from '../hooks/usePageMeta'

const PARTS = [
  ['day', 'Procedure'],
  ['person', 'What a person knows'],
  ['feed', 'How influence can travel'],
  ['paper', 'The paper'],
  ['money', 'From decisions to a verdict'],
  ['measure', 'What it is measured against'],
  ['record', 'How a day becomes a record'],
  ['limits', 'What this cannot show'],
  ['questions', 'Questions'],
] as const

/** One numbered part; the number and the title come from PARTS. */
function Part({ id, children }: { id: (typeof PARTS)[number][0]; children: ReactNode }) {
  const i = PARTS.findIndex(([p]) => p === id)
  return (
    <section id={id} className="scroll-mt-24 pt-16 sm:pt-20">
      <h2 className="mb-7 flex gap-4 border-t border-ink pt-5 text-[30px] leading-[1.12] text-ink sm:text-[40px]">
        <span className="text-sea">{i + 1}</span>
        {PARTS[i][1]}
      </h2>
      {children}
    </section>
  )
}

const Text = ({ children }: { children: ReactNode }) => <p className="mb-7 max-w-2xl text-[17px] leading-relaxed text-ink-soft">{children}</p>

/** A two-column list in hairlines; the columns stack on a phone. */
function Pairs({ rows }: { rows: readonly (readonly [string, ReactNode])[] }) {
  return (
    <dl className="m-0 max-w-4xl border-b border-hair">
      {rows.map(([term, what]) => (
        <div key={term} className="grid gap-x-8 gap-y-1 border-t border-hair py-3.5 sm:grid-cols-[5fr_8fr]">
          <dt className="font-[Georgia,serif] text-[19px] leading-snug text-ink">{term}</dt>
          <dd className="m-0 text-base leading-relaxed text-ink-soft">{what}</dd>
        </div>
      ))}
    </dl>
  )
}

const Sub = ({ children }: { children: ReactNode }) => <h3 className="mb-3 mt-10 text-[23px] text-ink">{children}</h3>
const Studies = ({ children }: { children: ReactNode }) => <div className="mt-7 flex flex-col items-start gap-2">{children}</div>
const link = 'text-ink underline underline-offset-4'

export function HowItWorks() {
  usePageMeta(
    'Method',
    'The design of the KZAI simulation: what 38 AI investors know, how a day runs, how influence can travel, how single decisions become one verdict, what it is measured against and what it cannot show.',
  )

  return (
    <Container className="pb-20 pt-14 sm:pb-28 sm:pt-20">
      <header>
        <p className="eyebrow">Method</p>
        <h1 className="mt-4 max-w-4xl text-[38px] leading-[1.04] text-ink sm:text-6xl lg:text-[76px]">How the experiment is built.</h1>
        <p className="mt-6 max-w-3xl font-[Georgia,serif] text-[22px] leading-snug text-ink">{SITE.question}</p>
        <p className="mt-5 max-w-2xl text-lg leading-relaxed text-ink-soft">
          KZAI puts 38 AI investors in front of the same real market every day. Each decides alone, and some of them read each other first.
          Everything they saw, wrote and ordered is stored, so a move of the whole crowd can be traced back to the people who made it.
        </p>
        <nav aria-label="On this page" className="mt-8">
          <ol className="m-0 grid list-none gap-x-8 p-0 sm:grid-cols-2 lg:grid-cols-3">
            {PARTS.map(([id, title], i) => (
              <li key={id}>
                <a href={`#${id}`} className="flex min-h-11 items-center gap-3 border-t border-hair text-[15px] text-ink hover:underline">
                  <span className="num text-[13px] text-sea">{i + 1}</span>
                  {title}
                </a>
              </li>
            ))}
          </ol>
        </nav>
      </header>

      <Part id="day">
        <Procedure />
      </Part>

      <Part id="person">
        <Text>A person is a set of written files, a wallet and a memory. On a night they look, this is what is in front of them.</Text>
        <Pairs rows={KNOWS} />
        <Sub>What they are not told</Sub>
        <Pairs rows={NOT_TOLD} />
        <Studies>
          <StudyLink id="v41" at="#biography-and-context">How much of a choice comes from the written life</StudyLink>
        </Studies>
      </Part>

      <Part id="feed">
        <Text>Words travel between people. Money does not: nothing a person writes changes anyone’s wallet.</Text>
        <div className="max-w-4xl border-b border-hair">
          {CHANNELS.map(([name, who, when]) => (
            <dl key={name} className="m-0 grid gap-x-8 gap-y-1 border-t border-hair py-3.5 sm:grid-cols-[4fr_5fr_6fr]">
              <dt className="font-[Georgia,serif] text-[19px] leading-snug text-ink">{name}</dt>
              <dd className="m-0 text-base leading-relaxed text-ink">{who}</dd>
              <dd className="m-0 text-base leading-relaxed text-ink-soft">{when}</dd>
            </dl>
          ))}
        </div>
        <p className="mt-7 max-w-2xl text-[17px] leading-relaxed text-ink-soft">
          The record shows who had read what before deciding. That is exposure. Whether it changed the decision needs a test in which the post is taken away.
        </p>
        <Studies>
          <StudyLink id="v41" at="#finding">What changed for readers when one trader’s posts were hidden</StudyLink>
          <StudyLink id="v3" at="#sec-follows">How people came to follow each other</StudyLink>
        </Studies>
      </Part>

      <Part id="paper">
        <Text>The news is the one thing that changes for everyone at once, so it is written the same way every day.</Text>
        <Pairs rows={PAPER_SECTIONS} />
        <p className="mt-7"><Link to="/newspaper" className={link}>Read the latest paper</Link></p>
        <Studies>
          <StudyLink id="v3" at="#sec-newspaper">Why the paper is no longer written around one coin</StudyLink>
        </Studies>
      </Part>

      <Part id="money">
        <Text>No model votes on the verdict. It is arithmetic on filled orders.</Text>
        <p className="num mb-2 max-w-3xl text-[15px] leading-relaxed text-ink">net flow = (bought − sold) / the crowd’s cash and coins</p>
        <p className="mb-10 max-w-2xl text-[15.5px] leading-relaxed text-ink-soft">Above +1% the day is bullish, below −1% bearish, and neutral in between.</p>
        <OneDay />
        <Studies>
          <StudyLink id="v4" at="#how-the-ledger-forms-a-verdict">How the ledger forms a verdict</StudyLink>
          <StudyLink id="v4" at="#stops-explain-the-sign-of-all-five-sales">What standing stops did in the sell-off</StudyLink>
        </Studies>
      </Part>

      <Part id="measure">
        <Text>A result means little alone. Each question has a simpler explanation that has to be beaten first.</Text>
        <Pairs
          rows={[
            ['Do they decide, or follow a checklist?', 'A fixed rule table runs on every stored day. We count how many decisions it would have made the same way.'],
            ['Was the crowd’s call right?', 'Compared with always saying “down” on the same days, and with always saying “neutral” on all days.'],
            ['Did the crowd do well with its money?', 'Compared with holding the coin, and with a passive wallet that holds the same average share of it.'],
            ['Who moved the verdict?', 'Decisions of the day and orders set in advance are counted apart, as in Figure 2.'],
            ['Would they decide the same again?', 'In our studies the same person is asked about the same night more than once, to see how much answers vary by themselves.'],
          ]}
        />
        <p className="mt-7"><Link to="/record#simple-rules" className={link}>The crowd next to simple rules, on the record</Link></p>
        <Studies>
          <StudyLink id="v2" at="#sec-agency-audit">The audit that matched 611 of 611 decisions to the old rules</StudyLink>
          <StudyLink id="v41" at="#a-change-in-repeatability">How often the same person changes their answer</StudyLink>
        </Studies>
      </Part>

      <Part id="record">
        <Pairs
          rows={[
            ['One run a day', 'Each day is added once and never rewritten. Days the crowd got wrong stay.'],
            ['Scored by the next close', 'A call is judged by the price that came after it.'],
            ['Live and replayed days kept apart', 'The Bitcoin days from 4 October to 7 November 2026 were run later from stored inputs. They are labelled and are not a track record.'],
            ['Sealed', 'Each day’s fingerprint includes the one before it. Since 14 November 2026 every day has its own Bitcoin timestamp, so a later edit would show.'],
          ]}
        />
        <p className="mt-7 flex flex-wrap gap-x-7 gap-y-3">
          <Link to="/record" className={link}>The record</Link>
          <Link to="/today" className={link}>One stored day, person by person</Link>
        </p>
      </Part>

      <Part id="limits">
        <dl className="m-0 grid max-w-4xl gap-x-14 gap-y-7 sm:grid-cols-2">
          {LIMITS.map(([what, why]) => (
            <div key={what}>
              <dt className="font-[Georgia,serif] text-[20px] leading-snug text-ink">{what}</dt>
              <dd className="m-0 mt-1 text-base leading-relaxed text-ink-soft">{why}</dd>
            </div>
          ))}
        </dl>
      </Part>

      <Part id="questions">
        <Questions items={QUESTIONS} />
      </Part>
    </Container>
  )
}
