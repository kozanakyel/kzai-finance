export type Desk = { FIELD_NOTES_ORIGIN?: string; FIELD_NOTES_KEY?: string }

// Never forward the desk's headers, errors or extra fields to the public cache.
export async function edition(path: string, env: Desk): Promise<Response> {
  const miss = () => new Response('{"detail":"Edition unavailable"}', { status: 404 })
  if (!env.FIELD_NOTES_ORIGIN || !env.FIELD_NOTES_KEY) return miss()
  const origin = new URL(env.FIELD_NOTES_ORIGIN)
  if (origin.protocol !== 'https:' || origin.origin !== env.FIELD_NOTES_ORIGIN) return miss()
  const [, , symbol, date] = path.split('/')
  const res = await fetch(origin.origin + path, {
    redirect: 'manual', signal: AbortSignal.timeout(4000),
    headers: { Authorization: 'Bearer ' + env.FIELD_NOTES_KEY },
  })
  if (res.status === 404) return miss()
  if (!res.ok) throw new Error('Edition unavailable')
  const data = await res.json()
  const { headline, dek, population, run_id } = data
  if (data.symbol !== symbol || data.date !== date || !run_id || typeof run_id !== 'string' ||
      typeof population !== 'string' || typeof headline !== 'string' || !headline.trim() ||
      headline.length > 75 || typeof dek !== 'string' || !dek.trim() || dek.length > 600) return miss()
  const sections = Object.fromEntries(Object.entries(data.sections ?? {}).filter(([s,n]) =>
    ['coin_news','markets','macro_economic','geopolitical_global'].includes(s) &&
    typeof n === 'number' && Number.isSafeInteger(n) && n >= 0))
  return Response.json({ symbol, date, population, run_id, headline, dek, sections })
}
