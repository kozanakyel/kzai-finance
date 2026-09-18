import { Hero } from '../components/sections/Hero'
import { Problem } from '../components/sections/Problem'
import { HowItWorks } from '../components/sections/HowItWorks'
import { PeopleTeaser } from '../components/sections/PeopleTeaser'
import { RecordTeaser } from '../components/sections/RecordTeaser'
import { HonestyRules } from '../components/sections/HonestyRules'

export function Home() {
  return (
    <>
      <Hero />
      <Problem />
      <HowItWorks />
      <PeopleTeaser />
      <RecordTeaser />
      <HonestyRules />
    </>
  )
}
