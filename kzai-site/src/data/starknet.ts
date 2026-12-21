/**
 * SealRegistry network label for the site. One switch for Sepolia → mainnet:
 * set `VITE_STARKNET_NETWORK=mainnet` at build time (defaults to sepolia).
 */
export type StarknetNetwork = 'sepolia' | 'mainnet'

const raw = (import.meta.env.VITE_STARKNET_NETWORK as string | undefined)?.trim().toLowerCase()

export const STARKNET_NETWORK: StarknetNetwork = raw === 'mainnet' ? 'mainnet' : 'sepolia'

/** Eyebrow / panel title: "Starknet Sepolia (testnet)" or "Starknet". */
export const STARKNET_LABEL =
  STARKNET_NETWORK === 'mainnet' ? 'Starknet' : 'Starknet Sepolia (testnet)'

export const STARKNET_IS_TESTNET = STARKNET_NETWORK === 'sepolia'
