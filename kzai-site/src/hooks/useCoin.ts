import { useSearchParams } from 'react-router-dom'
import { coinOf, DEFAULT_COIN, type Coin } from '../lib/coins'

/**
 * The arena a page reads, from `?coin=` in the address; Bitcoin when it is absent.
 * In-site links keep it through `usePopulation().href`, and the header's coin menu
 * changes it.
 */
export function useCoin(): Coin & { isDefault: boolean } {
  const [params] = useSearchParams()
  const coin = coinOf(params.get('coin'))
  return { ...coin, isDefault: coin.id === DEFAULT_COIN.id }
}
