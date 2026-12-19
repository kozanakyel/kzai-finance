/**
 * The arenas the site shows. The same 38 people trade each coin from a separate wallet;
 * every API path takes the coin's Binance-style symbol. Bitcoin is the first arena and
 * the default: a page without `?coin=` reads Bitcoin.
 */
export type Coin = {
  /** In the address: `?coin=eth`. */
  id: 'btc' | 'eth' | 'strk'
  symbol: 'BTCUSDT' | 'ETHUSDT' | 'STRKUSDT'
  name: string
  tick: string
  /** The coin's own mark, served from /coins/. */
  logo: string
}

export const COINS: readonly Coin[] = [
  { id: 'btc', symbol: 'BTCUSDT', name: 'Bitcoin', tick: 'BTC', logo: '/coins/btc.svg' },
  { id: 'eth', symbol: 'ETHUSDT', name: 'Ethereum', tick: 'ETH', logo: '/coins/eth.svg' },
  { id: 'strk', symbol: 'STRKUSDT', name: 'Starknet', tick: 'STRK', logo: '/coins/strk.svg' },
] as const

export const DEFAULT_COIN: Coin = COINS[0]

/** The coin named in the address (`btc`, `eth`, `strk`, any case), else Bitcoin. */
export function coinOf(param: string | null | undefined): Coin {
  const id = (param ?? '').trim().toLowerCase()
  return COINS.find((c) => c.id === id) ?? DEFAULT_COIN
}
