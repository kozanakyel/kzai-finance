import { Hero } from '../components/sections/Hero'
import { Problem } from '../components/sections/Problem'
import { HowItWorks } from '../components/sections/HowItWorks'
import { Archetypes } from '../components/sections/Archetypes'
import { Metrics } from '../components/sections/Metrics'
import { DailyOutput } from '../components/sections/DailyOutput'
import { TrackRecord } from '../components/sections/TrackRecord'

export function Home() {
  return (
    <>
      <Hero />
      <Problem />
      <HowItWorks />
      <Archetypes />
      <Metrics />
      <DailyOutput />
      <TrackRecord />
    </>
  )
}
