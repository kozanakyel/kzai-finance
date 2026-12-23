/**
 * SealRegistry network + Sepolia deployment for the site.
 *
 * Flip to mainnet later with:
 *   VITE_STARKNET_NETWORK=mainnet
 *   VITE_STARKNET_CONTRACT_ADDRESS=0x…
 * Defaults stay on Sepolia with the live SealRegistry address.
 */
export type StarknetNetwork = 'sepolia' | 'mainnet'

const rawNetwork = (import.meta.env.VITE_STARKNET_NETWORK as string | undefined)?.trim().toLowerCase()
const rawContract = (import.meta.env.VITE_STARKNET_CONTRACT_ADDRESS as string | undefined)?.trim()

export const STARKNET_NETWORK: StarknetNetwork = rawNetwork === 'mainnet' ? 'mainnet' : 'sepolia'

/** Live SealRegistry on Starknet Sepolia (SN_SEPOLIA). */
export const STARKNET_SEPOLIA_CONTRACT =
  '0x07716c5c7b726d79b3c7ff6231c96113c3bf46007fbd95382cc19bab03740ff6'

export const STARKNET_SEPOLIA_CLASS_HASH =
  '0x037c501823ac0f7fe2faf989d3507da47b33ff89dc54b7cebe9fea28c076f9db'

export const STARKNET_SEPOLIA_RPC = 'https://starknet-sepolia-rpc.publicnode.com'

/** Active contract address: env override, else Sepolia default (empty on mainnet until set). */
export const STARKNET_CONTRACT_ADDRESS =
  rawContract || (STARKNET_NETWORK === 'sepolia' ? STARKNET_SEPOLIA_CONTRACT : '')

/** Eyebrow / panel title: "Starknet Sepolia (testnet)" or "Starknet". */
export const STARKNET_LABEL =
  STARKNET_NETWORK === 'mainnet' ? 'Starknet' : 'Starknet Sepolia (testnet)'

export const STARKNET_IS_TESTNET = STARKNET_NETWORK === 'sepolia'

/** Primary explorer link for the active SealRegistry deployment. */
export const STARKNET_EXPLORER_URL = STARKNET_CONTRACT_ADDRESS
  ? STARKNET_NETWORK === 'mainnet'
    ? `https://starkscan.co/contract/${STARKNET_CONTRACT_ADDRESS}`
    : `https://sepolia.starkscan.co/contract/${STARKNET_CONTRACT_ADDRESS}`
  : 'https://github.com/kozanakyel/kzai-finance/blob/main/contracts/seal_registry/README.md' // pragma: allowlist secret

export const STARKNET_VOYAGER_URL = STARKNET_CONTRACT_ADDRESS
  ? STARKNET_NETWORK === 'mainnet'
    ? `https://voyager.online/contract/${STARKNET_CONTRACT_ADDRESS}`
    : `https://sepolia.voyager.online/contract/${STARKNET_CONTRACT_ADDRESS}`
  : STARKNET_EXPLORER_URL
