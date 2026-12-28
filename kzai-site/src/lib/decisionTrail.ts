import type { PersonDay } from './api'
import { SECTION_LABEL } from './api.ts'
import { ruleName } from './flowSplit.ts'
import { pct, pctSigned, price, usd } from './format.ts'

/** From this close on, everyone who decides is asked what they expect for tomorrow. */
export const TOMORROW_ASKED_SINCE = '2026-11-22'
/** Before this close an empty answer about tomorrow was stored as `unsure`. */
export const UNSURE_NAMED_SINCE = '2026-12-23'

/** One step of a person's day. `known` is false where the record has no answer. */
export type Step = { label: string; word: string; note: string; known: boolean }

export type DecisionTrail = {
  /** The day in one sentence. */
  headline: string
  saw: Step
  expected: Step
  wanted: Step
  happened: Step
  /** Who placed the trade; null when there was none. */
  source: { kind: 'own' | 'automatic' | 'unknown'; label: string } | null
}

const NOT_ASKED = 'Not asked'
const isAutomatic = (p: PersonDay) => p.order_source === 'reflex' || p.order_source === 'schedule'

const listed = (xs: string[]) => (xs.length > 1 ? `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}` : (xs[0] ?? ''))
const capital = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

/** What the person named as evidence, in words. A source the page does not know is left out of
 *  the sentence, never guessed. */
function namedInputs(p: PersonDay): string {
  const names = p.evidence.map((e) => e.source ?? '')
  const has = (prefix: string) => names.some((n) => n.startsWith(prefix))
  const number = (source: string) => {
    const v = p.evidence.find((e) => e.source === source)?.value
    return typeof v === 'number' ? v : null
  }
  const posts = new Set(names.filter((n) => n.startsWith('feed'))).size
  const pages = [...new Set(names.map((n) => n.replace(/^my_pages\./, '')))].flatMap((n) => SECTION_LABEL[n] ?? [])
  const close = number('market.close')
  const day = number('market.price_change_24h_pct')
  const week = number('market.price_change_7d_pct')
  const rsi = number('market.rsi')
  return capital(listed([
    ...(posts ? [`${posts} ${posts === 1 ? 'post' : 'posts'} from their feed`] : []),
    ...(pages.length ? [`the paper’s ${listed(pages)} ${pages.length === 1 ? 'page' : 'pages'}`] : []),
    ...(close !== null ? [`the close at ${price(close)}`] : []),
    ...(day !== null ? [`the day’s ${pctSigned(day, 1)}`] : []),
    ...(week !== null ? [`the week’s ${pctSigned(week, 1)}`] : []),
    ...(rsi !== null ? [`the RSI at ${Math.round(rsi)}`] : []),
    ...(has('sentiment') ? ['the paper’s mood scores'] : []),
    ...(has('wallet') ? ['their own wallet'] : []),
    ...(has('my_journal') || has('my_last_outlook') || has('my_experience') ? ['their own notes'] : []),
    ...(has('my_standing_orders') ? ['their standing orders'] : []),
    ...(has('my_day_so_far') ? ['the hours before the close'] : []),
    ...(has('seen_around') ? ['what others did'] : []),
  ]))
}

function sawStep(p: PersonDay): Step {
  const named = namedInputs(p)
  return named
    ? { label: 'Saw', word: named, note: 'This is what they named. Whatever else they were shown is unknown.', known: true }
    : { label: 'Saw', word: 'Unknown', note: 'The record names no input for this day.', known: false }
}

const OUTLOOK: Record<string, string> = { up: 'Up', down: 'Down', flat: 'Flat', unsure: 'Unsure', not_my_horizon: 'No view on one day' }

function expectedStep(p: PersonDay, date: string): Step {
  const step = (word: string, note = '', known = true): Step => ({ label: 'Expected for tomorrow', word, note, known })
  if (p.asleep) return step(NOT_ASKED, 'They did not look at the market that day.', false)
  if (isAutomatic(p)) return step(NOT_ASKED, 'The order filled before anyone asked them.', false)
  if (p.outlook_tomorrow === 'unsure' && date < UNSURE_NAMED_SINCE) {
    return step('Unsure or no answer', 'Before 23 December 2026 the two were stored alike.')
  }
  if (p.outlook_tomorrow) return step(OUTLOOK[p.outlook_tomorrow] ?? p.outlook_tomorrow)
  if (date < TOMORROW_ASKED_SINCE) {
    const read = p.read ? ` Their read of that day: ${p.read}.` : ''
    return step(NOT_ASKED, `Nobody was asked about tomorrow before 22 November 2026.${read}`, false)
  }
  return step('No answer', 'They were asked and left it empty.', false)
}

function wantedStep(p: PersonDay): Step {
  const step = (word: string, note = '', known = true): Step => ({ label: 'Wanted', word, note, known })
  if (p.asleep || isAutomatic(p)) return step(NOT_ASKED, '', false)
  if (p.fallback) return step('Unknown', 'The model gave no usable answer, so the day was stored as no trade.', false)
  const size = pct(p.requested_pct, 0)
  if (p.action === 'BUY') return step(`To buy with ${size} of their cash`)
  if (p.action === 'SELL') return step(`To sell ${size} of their coins`)
  // The rows carry the filled side only, so a trade that never filled keeps its size and no side.
  return p.requested_pct > 0 ? step(`A trade of ${size}`, 'The record does not say which way.') : step('To wait')
}

/** Why the filled size is not the one they asked for, when it is not. */
function sizeNote(p: PersonDay): string {
  if (p.action === 'HOLD') return !isAutomatic(p) && !p.fallback && p.requested_pct > 0 ? 'There was too little to trade with, so nothing filled.' : ''
  if (p.capped) return `Their trading limit cut it to ${pct(p.executed_pct, 0)}.`
  return p.executed_pct > p.requested_pct ? 'What would have been left was too small to keep, so everything was sold.' : ''
}

function headlineOf(p: PersonDay): string {
  if (p.asleep) return 'Did not look, did not trade.'
  if (isAutomatic(p)) {
    const sold = p.trigger === 'stop_loss' || p.trigger === 'take_profit'
    return `The ${ruleName(p.trigger)} ${sold ? 'sold' : 'filled'}. Nobody asked them first.`
  }
  if (p.fallback) return 'Gave no usable answer, did not trade.'
  const did = { BUY: 'bought', SELL: 'sold', HOLD: 'waited' }[p.action]
  const view = p.outlook_tomorrow
  if (view === 'up' || view === 'down') {
    const against = (view === 'down' && p.action === 'BUY') || (view === 'up' && p.action === 'SELL')
    return `Expected ${view}${against ? ', still' : ' and'} ${did}.`
  }
  return view ? `Had no clear view and ${did}.` : `${capital(did)}.`
}

/**
 * One person's day as four separate steps: what they saw, expected, wanted, and what happened.
 *
 * `sourceStored` is false for the first crowds, whose rows do not say who placed an order
 * (`flow_split` is null on their days). Pure: everything comes from the stored row.
 */
export function decisionTrail(p: PersonDay, date: string, sourceStored = true): DecisionTrail {
  const traded = p.action !== 'HOLD'
  return {
    headline: headlineOf(p),
    saw: sawStep(p),
    expected: expectedStep(p, date),
    wanted: sourceStored || !traded ? wantedStep(p) : { label: 'Wanted', word: 'Unknown', note: 'This crowd did not store who placed an order.', known: false },
    happened: {
      label: 'Happened',
      word: traded ? `${p.action === 'BUY' ? 'Bought' : 'Sold'} ${usd(Math.abs(p.order_usd))}` : 'No trade',
      note: sizeNote(p),
      known: true,
    },
    source: !traded ? null
      : !sourceStored ? { kind: 'unknown', label: 'Source unknown' }
      : isAutomatic(p) ? { kind: 'automatic', label: `Automatic · ${ruleName(p.trigger)}` }
      : { kind: 'own', label: 'Own decision' },
  }
}
