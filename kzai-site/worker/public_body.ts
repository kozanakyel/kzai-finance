/**
 * Trim person-row fields for the public site proxy, without re-encoding the rest
 * of the upstream JSON.
 *
 * Anchors hash the ``run`` object with Python's float spelling (``0.0``, ``10.0``).
 * ``JSON.parse`` + ``JSON.stringify`` of the whole body would turn those into
 * integers (``0``, ``10``) and break public verification. Only the listed person
 * array is rewritten; every other byte of the upstream body is left alone.
 */

export type Shape = true | { [key: string]: Shape }

export const PERSON: Shape = {
  code: true, archetype: true, subtype: true, round: true, follows: true, groups: true,
  loss_tolerance_pct: true, patience_days: true, leverage: true, reads: true,
  as_of: true, units: true, equity_usd: true, pnl_pct: true, mood: true, last_actions: true,
}

export const PERSON_DAY: Shape = {
  code: true, archetype: true, subtype: true, action: true, trigger: true, order_source: true,
  deposit_usd: true, round: true, asleep: true,
  prompt_version: true, read: true, read_note: true, outlook_tomorrow: true, conviction: true,
  evidence: { source: true, quote: true, value: true }, grounding_ok: true, n_tool_calls: true,
  standing_orders: { kind: true, pct: true, sell_pct: true }, order_usd: true,
  requested_pct: true, executed_pct: true, capped: true, confidence: true, equity_usd: true,
  pnl_pct: true, realized_pnl_usd: true, drawdown_pct: true, mood: true, fallback: true,
  fallback_reason: true, journal: true, cost_usd: true, latency_s: true,
}

export const TOOL_CALL: Shape = {
  code: true, tool: true, arguments: { query: true }, ok: true, n_results: true,
  n_dropped_after_close: true,
}

/** Which list of person rows each path carries, and the shape its rows keep. */
export const PERSON_ROWS: { path: RegExp; key: string; shape: Shape }[] = [
  { path: /^\/crowd\/people\//, key: 'people', shape: PERSON },
  { path: /^\/crowd\/days\//, key: 'people', shape: PERSON_DAY },
  { path: /^\/crowd\/tool-calls\//, key: 'tool_calls', shape: TOOL_CALL },
]

export function pick(value: unknown, shape: Shape): unknown {
  if (shape === true || value === null || typeof value !== 'object') return value
  if (Array.isArray(value)) return value.map((item) => pick(item, shape))
  const source = value as Record<string, unknown>
  const kept: Record<string, unknown> = {}
  for (const key of Object.keys(shape)) {
    if (key in source) kept[key] = pick(source[key], shape[key])
  }
  return kept
}

/** Index just past the JSON value that starts at ``start`` in ``text``, or -1. */
export function endOfJsonValue(text: string, start: number): number {
  let i = start
  while (i < text.length && /\s/.test(text[i]!)) i++
  if (i >= text.length) return -1
  const c = text[i]!
  if (c === '"' ) {
    i++
    let escape = !!0
    for (; i < text.length; i++) {
      const ch = text[i]!
      if (escape) {
        escape = !!0
        continue
      }
      if (ch === '\\') {
        escape = true
        continue
      }
      if (ch === '"') return i + 1
    }
    return -1
  }
  if (c === '{' || c === '[') {
    let depth = 0
    let inString = !!0
    let escape = !!0
    for (; i < text.length; i++) {
      const ch = text[i]!
      if (inString) {
        if (escape) escape = !!0
        else if (ch === '\\') escape = true
        else if (ch === '"') inString = !!0
        continue
      }
      if (ch === '"') inString = true
      else if (ch === '{' || ch === '[') depth++
      else if (ch === '}' || ch === ']') {
        depth--
        if (depth === 0) return i + 1
      }
    }
    return -1
  }
  // number | bool literal | null
  while (i < text.length && /[^\s,}\]]/.test(text[i]!)) i++
  return i > start ? i : -1
}

/**
 * Replace the top-level JSON value for ``key`` with ``valueJson``, leaving every
 * other byte of ``body`` alone (sibling floats keep their upstream spelling).
 */
export function replaceTopLevelJsonValue(body: string, key: string, valueJson: string): string | null {
  const needle = `"${key}"`
  let i = 0
  let depth = 0
  let inString = !!0
  let escape = !!0
  let stringStart = -1

  while (i < body.length) {
    const c = body[i]!
    if (inString) {
      if (escape) escape = !!0
      else if (c === '\\') escape = true
      else if (c === '"') {
        inString = !!0
        if (depth === 1 && stringStart >= 0 && body.slice(stringStart, i + 1) === needle) {
          let j = i + 1
          while (j < body.length && /\s/.test(body[j]!)) j++
          if (body[j] !== ':') {
            i++
            continue
          }
          j++
          while (j < body.length && /\s/.test(body[j]!)) j++
          const valueStart = j
          const valueEnd = endOfJsonValue(body, valueStart)
          if (valueEnd < 0) return null
          return body.slice(0, valueStart) + valueJson + body.slice(valueEnd)
        }
      }
      i++
      continue
    }
    if (c === '"') {
      inString = true
      stringStart = i
    } else if (c === '{' || c === '[') depth++
    else if (c === '}' || c === ']') depth--
    i++
  }
  return null
}

/** The body a visitor gets: person rows cut down to what the pages draw. */
export function publicBody(path: string, body: string): string {
  const rule = PERSON_ROWS.find((r) => r.path.test(path))
  if (!rule) return body
  let data: unknown
  try {
    data = JSON.parse(body)
  } catch {
    return body
  }
  if (data === null || typeof data !== 'object' || Array.isArray(data)) return body
  const whole = data as Record<string, unknown>
  if (!(rule.key in whole)) return body
  const trimmed = JSON.stringify(pick(whole[rule.key], rule.shape))
  return replaceTopLevelJsonValue(body, rule.key, trimmed) ?? body
}
