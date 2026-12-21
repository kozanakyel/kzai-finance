/**
 * SealRegistry network phrase for Kirke copy. Flip with
 * `VITE_STARKNET_NETWORK=mainnet` (defaults to sepolia).
 */
const raw = (import.meta.env.VITE_STARKNET_NETWORK as string | undefined)?.trim().toLowerCase()

export const STARKNET_NETWORK = raw === 'mainnet' ? 'mainnet' : 'sepolia'

/** In running prose: "Starknet (Sepolia testnet)" or "Starknet". */
export const STARKNET_SEAL_PHRASE =
  STARKNET_NETWORK === 'mainnet' ? 'Starknet' : 'Starknet (Sepolia testnet)'
