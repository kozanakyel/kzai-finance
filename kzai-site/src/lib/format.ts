/**
 * Number formatting for everything the API sends. The one rule that matters:
 * a null is rendered as `n/a` — never as 0, never as a dash that could be
 * read as zero.
 */

export const NA = 'n/a'

export function na(value: number | null | undefined): value is null | undefined {
  return value === null || value === undefined || Number.isNaN(value)
}

/** US dollars, whole units by default: `$1,064,681`. */
export function usd(value: number | null | undefined, digits = 0): string {
  if (na(value)) return NA
  const abs = Math.abs(value)
  const body = abs.toLocaleString('en-US', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })
  return `${value < 0 ? '−' : ''}$${body}`
}

/** A coin's price with the digits it needs: `$45,698`, `$1,515`, `$0.0443`. */
export function price(value: number | null | undefined): string {
  if (na(value)) return NA
  const abs = Math.abs(value)
  return usd(value, abs >= 1000 ? 0 : abs >= 1 ? 2 : 4)
}

/** Signed dollars: `+$929,513` / `−$18,435`. */
export function usdSigned(value: number | null | undefined, digits = 0): string {
  if (na(value)) return NA
  if (value === 0) return usd(0, digits)
  return `${value > 0 ? '+' : ''}${usd(value, digits)}`
}

/** A percentage the API already expressed in percent units (2.457 → `2.46%`). */
export function pct(value: number | null | undefined, digits = 2): string {
  if (na(value)) return NA
  return `${value.toFixed(digits).replace('-', '−')}%`
}

/** Signed percent: `+2.46%` / `−0.71%`. */
export function pctSigned(value: number | null | undefined, digits = 2): string {
  if (na(value)) return NA
  if (value === 0) return pct(0, digits)
  return `${value > 0 ? '+' : ''}${pct(value, digits)}`
}

/** A ratio in 0–1 units shown as percent (0.0907 → `9.07%`). */
export function ratioPct(value: number | null | undefined, digits = 2): string {
  if (na(value)) return NA
  return pct(value * 100, digits)
}

export function ratioPctSigned(value: number | null | undefined, digits = 2): string {
  if (na(value)) return NA
  return pctSigned(value * 100, digits)
}

/** A plain number with fixed decimals: 0.873 → `0.873`. */
export function num(value: number | null | undefined, digits = 2): string {
  if (na(value)) return NA
  return value.toFixed(digits).replace('-', '−')
}

export function numSigned(value: number | null | undefined, digits = 2): string {
  if (na(value)) return NA
  if (value === 0) return num(0, digits)
  return `${value > 0 ? '+' : ''}${num(value, digits)}`
}

/** The coin of a symbol: `BTCUSDT` → `BTC`. */
export function unitOf(symbol: string | null | undefined): string {
  return (symbol ?? '').replace(/(USDT|USDC|USD)$/, '') || 'units'
}

/** Coins of a symbol: (−11.486292, 'BTCUSDT') → `−11.49 BTC`. */
export function coins(value: number | null | undefined, symbol: string | null | undefined, digits = 2): string {
  if (na(value)) return NA
  return `${num(value, digits)} ${unitOf(symbol)}`
}

/**
 * A rate with its denominator, the way every rate on the site must travel:
 * `rate(0.0, 1)` → `0.0% of n=1`; a null rate → `n/a (n=0)`.
 */
export function rate(value: number | null | undefined, n: number): string {
  if (na(value)) return `${NA} (n=${n})`
  return `${(value * 100).toFixed(1)}% of n=${n}`
}

/** `k of n` — a count that never travels without its denominator. */
export function ofN(k: number, n: number): string {
  return `${k} of ${n}`
}

/** Archetype ids from the API → display labels. */
export function titleCase(id: string): string {
  return id
    .split('_')
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(' ')
}
