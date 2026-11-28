/**
 * The six temperaments of KZAI's simulated crowd, and the scrubber that keeps
 * any one simulated person out of a text. A port of Kirke's
 * app/kzai/temperaments.py: "FOMO-03" becomes "a FOMO trader", a list such as
 * "FOMO-02, 05, 06 and 09" becomes "four FOMO traders", and a bare persona
 * number ("03 said hold") becomes "another member".
 */

export const TEMPERAMENTS = [
  'cautious_investor',
  'methodical_investor',
  'fomo_trader',
  'panic_seller',
  'speculator',
  'whale_accumulator',
] as const

const PREFIX: Record<string, string> = {
  CAUT: 'cautious_investor',
  METH: 'methodical_investor',
  FOMO: 'fomo_trader',
  PANIC: 'panic_seller',
  SPEC: 'speculator',
  WHALE: 'whale_accumulator',
}

export const LABELS: Record<string, string> = {
  cautious_investor: 'cautious investors',
  methodical_investor: 'methodical investors',
  fomo_trader: 'FOMO traders',
  panic_seller: 'panic sellers',
  speculator: 'speculators',
  whale_accumulator: 'whales',
}

const ONE: Record<string, string> = {
  cautious_investor: 'a cautious investor',
  methodical_investor: 'a methodical investor',
  fomo_trader: 'a FOMO trader',
  panic_seller: 'a panic seller',
  speculator: 'a speculator',
  whale_accumulator: 'a whale',
}

const WORDS: Record<number, string> = {
  2: 'two', 3: 'three', 4: 'four', 5: 'five', 6: 'six', 7: 'seven', 8: 'eight', 9: 'nine', 10: 'ten', 11: 'eleven', 12: 'twelve',
}

/** Any persona code left in a text: the final guard runs this over every answer. */
export const PERSONA_CODE = /\b(CAUT|METH|FOMO|PANIC|SPEC|WHALE)-\d{1,3}\b/gi

const SEP = String.raw`(?:\s*[,&/]\s*(?:(?:and|or)\s+)?|\s+(?:and|or)\s+)`
const UNIT = String.raw`(?:days?|hours?|weeks?|months?|years?|percent|per|times|others?|more|of|k|bn|m|x|usd|btc|dollars?)\b`
const ITEM = String.raw`(?:\1-\d{1,3}\b|\d{2}(?!\d|[.,]\d|\s*%|\s+${UNIT}))`
const LIST = new RegExp(String.raw`\b(CAUT|METH|FOMO|PANIC|SPEC|WHALE)-\d{1,3}\b((?:${SEP}${ITEM})*)`, 'gi')
const GROUPS = Object.values(LABELS).map((v) => v.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')
const REPEAT = new RegExp(String.raw`\b((?:\w+\s+)?(?:${GROUPS}))(\s*,\s*)\1\b`, 'gi')
const BARE = /(?<![\w.,:/%$#+-])0[1-9](?:(?:\s*[,&]\s*|\s+and\s+)0[1-9])*(?:'s)?(?![\w%]|[.,:/-]\d)/g
const MONTHS = '(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*'
const MONTH_BEFORE = new RegExp(String.raw`\b${MONTHS}\.?$`, 'i')
const MONTH_AFTER = new RegExp(String.raw`^${MONTHS}\b`, 'i')

/** "CAUT-10" -> "cautious_investor"; null for anything that is not a persona code. */
export function temperamentOf(code: unknown): string | null {
  if (typeof code !== 'string') return null
  const m = code.trim().match(/^(CAUT|METH|FOMO|PANIC|SPEC|WHALE)-\d{1,3}$/i)
  return m ? PREFIX[m[1].toUpperCase()] : null
}

function people(_whole: string, prefix: string, rest: string | undefined): string {
  const temperament = PREFIX[prefix.toUpperCase()]
  const n = 1 + (rest ? (rest.match(/\d{1,3}\b/g) ?? []).length : 0)
  return n === 1 ? ONE[temperament] : `${WORDS[n] ?? String(n)} ${LABELS[temperament]}`
}

function members(whole: string, offset: number, text: string): string {
  const before = text.slice(0, offset).trimEnd()
  const after = text.slice(offset + whole.length).trimStart()
  if (MONTH_BEFORE.test(before) || MONTH_AFTER.test(after)) return whole // "Nov 03", "03 November": a date
  const n = (whole.match(/0[1-9]/g) ?? []).length
  let phrase = n === 1 ? 'another member' : `${WORDS[n] ?? String(n)} other members`
  if (whole.endsWith("'s")) phrase += n === 1 ? "'s" : "'"
  return phrase
}

/** Replace every persona code in a text with its temperament. */
export function scrub(text: string): string {
  if (!text) return text
  let out = text.replace(LIST, (whole: string, prefix: string, rest: string, offset: number, all: string) =>
    sentenceCase(people(whole, prefix, rest), all, offset),
  )
  out = out.replace(BARE, (whole: string, offset: number, all: string) => sentenceCase(members(whole, offset, all), all, offset))
  out = out.replace(REPEAT, '$1')
  return out
}

/** "a FOMO trader" opens with a capital when it opens a sentence. */
function sentenceCase(phrase: string, text: string, offset: number): string {
  const before = text.slice(0, offset).trimEnd()
  return before === '' || /[.!?\n]$/.test(before) || /\n\s*$/.test(text.slice(0, offset))
    ? phrase.charAt(0).toUpperCase() + phrase.slice(1)
    : phrase
}

/** The last guard: a code that slipped through any view becomes its temperament. */
export function guard(text: string): string {
  return text.replace(PERSONA_CODE, (_m, prefix: string) => ONE[PREFIX[prefix.toUpperCase()]])
}

export function scrubDeep<T>(value: T): T {
  if (typeof value === 'string') return scrub(value) as T
  if (Array.isArray(value)) return value.map((v) => scrubDeep(v)) as T
  if (value && typeof value === 'object') {
    const out: Record<string, unknown> = {}
    for (const [k, v] of Object.entries(value)) out[k] = scrubDeep(v)
    return out as T
  }
  return value
}
