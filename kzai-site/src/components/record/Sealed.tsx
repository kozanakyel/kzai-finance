import { useEffect, useMemo, useState } from 'react'
import { useCoin } from '../../hooks/useCoin'
import type { ReactNode } from 'react'
import { ArrowRight, Clock, Download, ExternalLink, Lock } from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'

import type { Anchor, Anchors } from '../../lib/api'
import { useApi } from '../../hooks/useApi'
import { usePopulation } from '../../hooks/usePopulation'
import { num } from '../../lib/format'
import { STARKNET_IS_TESTNET, STARKNET_LABEL } from '../../data/starknet'

/**
 * Sealed on Bitcoin: every stored day is fingerprinted, chained to the day before and
 * timestamped through OpenTimestamps; a Bitcoin block takes it within hours. Day D is
 * scored on the close of D+1, known at 00:00 UTC on D+2, so a seal mined before that
 * moment proves the stored day existed, unchanged, before its outcome. Every number
 * here comes from GET /anchors; nothing is typed.
 */

const DAY_MS = 86_400_000
const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const WD = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']

export type Seal = {
  day: string
  height: number | null
  time: Date | null
  /** Hours from the block to the close the day is scored on; null until the block is known. */
  leadH: number | null
  root: string // pragma: allowlist secret
}

export type Chain = {
  genesis: { days: number | null; from: string | null; to: string } | null
  seals: Seal[]
}

const dayMs = (day: string) => Date.parse(`${day}T00:00:00Z`)
const outcomeAt = (day: string) => dayMs(day) + 2 * DAY_MS

export function shortDay(day: string): string {
  const d = new Date(dayMs(day))
  return `${d.getUTCDate()} ${MON[d.getUTCMonth()]}`
}

function longDay(day: string): string {
  const d = new Date(dayMs(day))
  return `${WD[d.getUTCDay()]} ${d.getUTCDate()} ${MON[d.getUTCMonth()]}`
}

function utcTime(t: Date): string {
  const hh = String(t.getUTCHours()).padStart(2, '0')
  const mm = String(t.getUTCMinutes()).padStart(2, '0')
  return `${t.getUTCDate()} ${MON[t.getUTCMonth()]} ${hh}:${mm}`
}

const blockNo = (h: number) => h.toLocaleString('en-US')
const blockUrl = (h: number) => `https://blockstream.info/block-height/${h}`

function isGenesis(a: Anchor): boolean {
  return (a.note ?? '').startsWith('genesis') || /^0+$/.test(a.prev_root) // pragma: allowlist secret
}

export function readChain(anchors: Anchor[]): Chain {
  const first = anchors[0]
  let genesis: Chain['genesis'] = null
  if (first && isGenesis(first)) {
    const m = (first.note ?? '').match(/covers the (\d+) day\(s\).*?(\d{4}-\d{2}-\d{2}) to (\d{4}-\d{2}-\d{2})/)
    genesis = { days: m ? Number(m[1]) : null, from: m ? m[2] : null, to: m ? m[3] : first.day }
  }
  const seals = anchors
    .filter((a) => !(genesis && a === first))
    .map((a) => {
      const time = a.ots_status === 'confirmed' && a.bitcoin_time ? new Date(a.bitcoin_time) : null
      return {
        day: a.day,
        height: a.ots_status === 'confirmed' ? a.bitcoin_height : null,
        time,
        leadH: time ? (outcomeAt(a.day) - time.getTime()) / 3_600_000 : null,
        root: a.root, // pragma: allowlist secret
      }
    })
  return { genesis, seals }
}

function useChain() {
  const SYMBOL = useCoin().symbol
  const { withPop } = usePopulation()
  const state = useApi<Anchors>(withPop(`/anchors/${SYMBOL}`))
  const chain = useMemo(() => (state.status === 'ok' ? readChain(state.data.anchors) : null), [state])
  return { chain, proofHref: (day: string) => `/api${withPop(`/anchors/${SYMBOL}/${day}/proof`)}` }
}

function stats(seals: Seal[]) {
  const timed = seals.filter((s) => s.leadH !== null)
  const leads = timed.map((s) => s.leadH as number).sort((a, b) => a - b)
  const before = leads.filter((l) => l > 0).length
  const n = leads.length
  const median = n === 0 ? null : n % 2 === 1 ? leads[(n - 1) / 2] : (leads[n / 2 - 1] + leads[n / 2]) / 2
  return { timed: n, before, median, shortest: leads[0] ?? null, waiting: seals.filter((s) => s.height === null).length }
}

/* ---------- /record: the section ---------- */

function CoinPair({ size = 22 }: { size?: number }) {
  return (
    <span className="inline-flex items-center" aria-hidden>
      <img src="/coins/strk.svg" alt="" width={size} height={size} className="relative z-[1] rounded-full" style={{ width: size, height: size }} />
      <img
        src="/coins/btc.svg"
        alt=""
        width={size}
        height={size}
        className="relative -ml-1.5 rounded-full ring-2 ring-bg"
        style={{ width: size, height: size }}
      />
    </span>
  )
}

function Stat({ label, value, note, strong = false }: { label: string; value: string; note: string; strong?: boolean }) { // pragma: allowlist secret
  return (
    <div className={`flex flex-col gap-1 rounded-none p-4 sm:p-5 ${strong ? 'bg-sea text-bone' : 'border border-hair bg-panel'}`}>
      <span className={`num text-[11px] uppercase tracking-[0.08em] ${strong ? 'text-[#d9cdb5]' : 'text-ink-faint'}`}>{label}</span>
      <span className="font-display text-[26px] font-light sm:text-[30px]">{value}</span>
      <span className={`text-[13px] ${strong ? 'text-[#e6dcc8]' : 'text-ink-soft'}`}>{note}</span>
    </div>
  )
}

export function SealedSection() {
  const { chain, proofHref } = useChain()
  const { hash } = useLocation()
  const newest = chain ? [...chain.seals].reverse().find((s) => s.height !== null) ?? chain.seals[chain.seals.length - 1] : undefined
  const [picked, setPicked] = useState<string | null>(null)

  // The home page links here (#sealed); the section only exists once the chain has loaded.
  useEffect(() => {
    if (chain && hash === '#sealed') document.getElementById('sealed')?.scrollIntoView()
  }, [chain, hash])

  if (!chain || chain.seals.length === 0 || !newest) return null
  const s = stats(chain.seals)
  const sel = chain.seals.find((x) => x.day === (picked ?? newest.day)) ?? newest
  const firstDay = chain.seals[0].day
  const confirmed = chain.seals.length - s.waiting
  const title =
    s.timed === 0
      ? `Since ${shortDay(firstDay)}, every day is sealed two ways.`
      : s.before === s.timed
        ? `Since ${shortDay(firstDay)}, every day was sealed before its outcome.`
        : `${s.before} of ${s.timed} days were sealed in Bitcoin before their outcome.`
  const g = chain.genesis

  return (
    <section id="sealed" className="scroll-mt-32 flex flex-col gap-6">
      <div className="flex max-w-3xl flex-col gap-3">
        <p className="num inline-flex items-center gap-2.5 text-[13px] uppercase tracking-[0.08em] text-sea">
          <CoinPair size={18} />
          Sealed on Starknet and Bitcoin
        </p>
        <h2 className="font-display text-[28px] font-light leading-[1.08] text-ink sm:text-[40px]">{title}</h2>
        <p className="text-base leading-relaxed text-ink-soft">
          Each night, once the crowd’s day is stored, its fingerprint is chained to the day before. OpenTimestamps puts that digest into a Bitcoin
          block within hours — usually long before the close the day is scored on. The same chain tip is also published to an immutable{' '}
          <span className="text-ink">SealRegistry</span> contract on Starknet, so anyone can check the day’s tip on-chain without trusting our database.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div className="flex flex-col gap-2 rounded-none border border-hair bg-panel p-4 sm:p-5">
          <span className="inline-flex items-center gap-2">
            <img src="/coins/strk.svg" alt="" width={22} height={22} className="rounded-full" />
            <span className="num text-[12px] font-semibold uppercase tracking-[0.08em] text-ink">{STARKNET_LABEL}</span>
          </span>
          <p className="text-sm leading-relaxed text-ink-soft">
            SealRegistry holds the latest chain tip per coin. It is not upgradeable: past seals cannot be rewritten.
            {STARKNET_IS_TESTNET
              ? ' Labelled Sepolia until the contract moves to mainnet.'
              : ' Live on Starknet mainnet.'}
          </p>
          <a
            href="https://github.com/kozanakyel/kzai-finance/blob/dev/contracts/seal_registry/README.md" // pragma: allowlist secret
            target="_blank"
            rel="noreferrer"
            className="num inline-flex min-h-11 items-center gap-1.5 self-start text-[13px] font-semibold text-sea no-underline hover:underline"
          >
            Contract details <ExternalLink size={13} aria-hidden />
          </a>
        </div>
        <div className="flex flex-col gap-2 rounded-none border border-hair bg-panel p-4 sm:p-5">
          <span className="inline-flex items-center gap-2">
            <img src="/coins/btc.svg" alt="" width={22} height={22} className="rounded-full" />
            <span className="num text-[12px] font-semibold uppercase tracking-[0.08em] text-ink">Bitcoin · OpenTimestamps</span>
          </span>
          <p className="text-sm leading-relaxed text-ink-soft">
            Each day’s digest is timestamped through public calendars. A Bitcoin block takes it within hours. Pick a day below for the proof file
            and the block.
          </p>
          <a
            href="https://github.com/kozanakyel/kzai-finance/blob/dev/kzai/scripts/verify_record.py" // pragma: allowlist secret
            target="_blank"
            rel="noreferrer"
            className="num inline-flex min-h-11 items-center gap-1.5 self-start text-[13px] font-semibold text-sea no-underline hover:underline"
          >
            Public verifier (stdlib) <ExternalLink size={13} aria-hidden />
          </a>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Stat
          strong
          label={s.timed === 0 ? 'Sealed days' : 'Sealed before the outcome'}
          value={s.timed === 0 ? `${confirmed} days` : `${s.before} of ${s.timed} days`}
          note={`${shortDay(firstDay)} → ${shortDay(chain.seals[chain.seals.length - 1].day)}, one seal each${s.waiting > 0 ? ` · ${s.waiting} waiting for a block` : ''}`}
        />
        <Stat
          label="How early"
          value={s.median === null ? 'n/a' : `${num(s.median, 1)} h`}
          note={s.shortest === null ? 'no block time yet' : `typical lead · shortest ${num(s.shortest, 1)} h`}
        />
        <Stat
          label="Newest seal"
          value={newest.height === null ? 'waiting' : `#${blockNo(newest.height)}`}
          note={newest.time ? `Bitcoin block · ${utcTime(newest.time)} UTC` : 'Bitcoin block'}
        />
        {g && (
          <Stat
            label="Before sealing began"
            value={g.days === null ? 'one seal' : `${g.days} days`}
            note={`${g.from ? `${shortDay(g.from)} → ` : 'to '}${shortDay(g.to)}, one shared seal`}
          />
        )}
      </div>

      <div className="flex flex-col gap-4 rounded-none border border-hair bg-panel p-4 sm:p-6">
        <div className="num flex flex-wrap items-baseline justify-between gap-2 text-[12px] text-ink-faint">
          <span className="uppercase tracking-[0.08em]">The chain · one square per stored day · pick a day</span>
          <span>each links to the day before</span>
        </div>
        <div className="flex flex-wrap items-stretch gap-1.5">
          {g && (
            <div className="flex min-h-14 w-[168px] flex-col justify-center gap-0.5 rounded-none border border-dashed border-[#b9ab92] bg-panel-2 px-2.5 py-2">
              <span className="num text-[12px] font-semibold text-ink-soft">{g.from ? `${shortDay(g.from)} – ${shortDay(g.to)}` : `to ${shortDay(g.to)}`}</span>
              <span className="text-[12px] text-ink-faint">{g.days === null ? 'one seal' : `${g.days} days · one seal`}</span>
            </div>
          )}
          {chain.seals.map((x) => {
            const on = x.day === sel.day
            const d = new Date(dayMs(x.day))
            const look = on
              ? 'border-ink bg-terracotta text-bone'
              : x.height === null
                ? 'border-saffron bg-saffron text-ink'
                : 'border-sea bg-sea text-bone'
            return (
              <button
                key={x.day}
                type="button"
                onClick={() => setPicked(x.day)}
                aria-pressed={on}
                aria-label={`${shortDay(x.day)}: ${x.height === null ? 'waiting for a block' : `sealed in block ${blockNo(x.height)}${x.leadH === null ? '' : `, ${num(x.leadH, 1)} hours before its outcome`}`}`}
                className={`flex h-14 w-[46px] cursor-pointer flex-col items-center justify-center gap-px rounded-none border-2 ${look}`}
              >
                <span className="num text-[10px] tracking-[0.04em] opacity-80">{MON[d.getUTCMonth()]}</span>
                <span className="num text-base font-semibold">{d.getUTCDate()}</span>
              </button>
            )
          })}
        </div>

        <div className="flex flex-wrap items-start justify-between gap-x-8 gap-y-4 border-t border-hair pt-4">
          <div className="flex min-w-0 flex-[1_1_480px] flex-col gap-1.5">
            <span className="font-display text-[22px] font-light sm:text-[24px]">{longDay(sel.day)}</span>
            {sel.height === null ? (
              <span className="text-[15px] leading-relaxed text-ink-soft">The fingerprint is with the timestamp calendars; a Bitcoin block usually takes it within a few hours.</span>
            ) : (
              <span className="text-[15px] leading-relaxed text-ink-soft">
                Sealed in Bitcoin block <b className="text-ink">#{blockNo(sel.height)}</b>
                {sel.time && <>, mined {utcTime(sel.time)} UTC</>}
                {sel.leadH !== null && (
                  <>
                    : <b className="text-ink">{num(sel.leadH, 1)} h before</b> the close this day is scored on
                  </>
                )}
                .
              </span>
            )}
            {/* pragma: allowlist secret */}
            <span className="num break-all text-[12px] text-ink-faint">root {sel.root.slice(0, 16)}… · chained to the day before</span> // pragma: allowlist secret
          </div>
          {sel.height !== null && (
            <div className="flex flex-wrap gap-2.5">
              <a
                href={proofHref(sel.day)}
                download
                className="inline-flex min-h-11 items-center gap-2 rounded-full bg-ink px-4 text-sm font-semibold text-bone no-underline hover:bg-black"
              >
                <Download size={16} aria-hidden />
                Proof file (.ots)
              </a>
              <a
                href={blockUrl(sel.height)}
                target="_blank"
                rel="noreferrer"
                className="inline-flex min-h-11 items-center gap-2 rounded-full border border-ink px-4 text-sm font-semibold text-ink no-underline"
              >
                See the block
                <ExternalLink size={14} aria-hidden />
              </a>
            </div>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
        {[
          ['1 · Get the proof', 'Pick a day and download its proof file. It is small and stays valid without us.'],
          ['2 · Check it against Bitcoin', 'Open it with any OpenTimestamps tool, or run “ots verify”. It names the block and its time. Optionally compare the tip to SealRegistry on Starknet.'],
          ['3 · Recompute the day', 'Hash the day exactly as the API serves it; the recipe is published with every seal. Same day, same fingerprint.'],
        ].map(([head, body]) => (
          <div key={head} className="flex flex-col gap-1.5 rounded-none border border-hair p-4 sm:p-5">
            <span className="num text-[12px] font-semibold text-signature">{head}</span>
            <span className="text-sm leading-relaxed text-ink-soft">{body}</span>
          </div>
        ))}
      </div>

      <p className="max-w-3xl text-[13px] leading-relaxed text-ink-faint">
        A seal shows the stored day has not changed since that block. It does not show the crowd was right; the scores above do that.
        {g && ` The ${g.days === null ? '' : `${g.days} `}days before ${shortDay(firstDay)} were stored before sealing began, so they share one seal and cannot be proven day by day.`}
      </p>
    </section>
  )
}

/* ---------- /today: one line ---------- */

export function SealedLine({ date }: { date: string }) {
  const { chain, proofHref } = useChain()
  if (!chain) return null
  const seal = chain.seals.find((x) => x.day === date)
  const shared = !seal && chain.genesis && dayMs(date) <= dayMs(chain.genesis.to)
  if (!seal && !shared) return null
  const how = (
    <Link to="/record#sealed" className="num inline-flex min-h-11 items-center text-[13px] font-semibold text-sea">
      how it works →
    </Link>
  )
  const box = 'flex flex-wrap items-center gap-x-4 gap-y-1 rounded-none border bg-panel px-4 py-2'
  const badge = (bg: string, icon: ReactNode, text: string) => (
    <span className="inline-flex items-center gap-2 text-sm font-semibold text-ink">
      <span className={`inline-flex size-6 items-center justify-center rounded-md ${bg}`}>{icon}</span>
      {text}
    </span>
  )
  if (shared) {
    return (
      <div className={`${box} border-hair`}>
        {badge('bg-panel-2', <Lock size={13} className="text-ink-soft" aria-hidden />, 'Stored before sealing began')}
        <span className="text-sm text-ink-soft">covered by one shared seal{chain.genesis?.days ? ` of ${chain.genesis.days} days` : ''}</span>
        <span className="ml-auto">{how}</span>
      </div>
    )
  }
  if (!seal) return null
  if (seal.height === null) {
    return (
      <div className={`${box} border-dashed border-[#b9ab92]`}>
        {badge('bg-saffron', <Clock size={13} className="text-ink" aria-hidden />, 'Waiting for Bitcoin')}
        <span className="text-sm text-ink-soft">fingerprint sent · a block usually takes it within a few hours</span>
        <span className="ml-auto">{how}</span>
      </div>
    )
  }
  return (
    <div className={`${box} border-hair`}>
      {badge('bg-sea', <Lock size={13} className="text-bone" aria-hidden />, 'Sealed on Bitcoin')}
      <span className="text-sm text-ink-soft">
        block <b className="text-ink">#{blockNo(seal.height)}</b>
        {seal.time && ` · ${utcTime(seal.time)} UTC`}
        {seal.leadH !== null && (
          <>
            {' · '}
            <b className="text-ink">{num(seal.leadH, 1)} h before</b> the close this day is scored on
          </>
        )}
      </span>
      <span className="ml-auto flex gap-4">
        <a href={proofHref(seal.day)} download className="num inline-flex min-h-11 items-center text-[13px] font-semibold text-sea">
          proof (.ots)
        </a>
        {how}
      </span>
    </div>
  )
}

/* ---------- home: the small box ---------- */

export function SealedBox() {
  const { chain } = useChain()
  const s = chain && chain.seals.length > 0 ? stats(chain.seals) : null
  const confirmed = s && chain ? chain.seals.length - s.waiting : null
  const since = chain && chain.seals.length > 0 ? shortDay(chain.seals[0].day) : null
  const live =
    s && confirmed !== null && since
      ? s.timed === 0
        ? `${confirmed} days since ${since}, one seal each`
        : `${s.before} of ${s.timed} days since ${since}, each before its outcome`
      : 'Daily digests on SealRegistry; Bitcoin times them.'

  return (
    <Link
      to="/record#sealed"
      className="group flex w-full flex-col gap-3.5 rounded-none border border-hair bg-panel px-4 py-4 text-ink no-underline transition-colors hover:border-ink sm:flex-row sm:items-start sm:justify-between sm:gap-10 sm:px-6 sm:py-5"
    >
      <span className="flex min-w-0 flex-1 items-start gap-3.5 sm:gap-5">
        <CoinPair size={28} />
        <span className="flex min-w-0 flex-1 flex-col gap-1.5">
          <span className="num text-[11px] font-semibold uppercase tracking-[0.08em] text-sea">
            {STARKNET_LABEL} · Bitcoin
          </span>
          <span className="text-[15px] font-semibold leading-snug sm:text-base">Sealed two ways, every night</span>
          <span className="max-w-3xl text-[13px] leading-relaxed text-ink-soft sm:text-[14px]">
            An immutable SealRegistry contract publishes each day’s chain tip on Starknet — anyone can check it without trusting our database.
            Bitcoin OpenTimestamps then times that same tip into a block.
          </span>
          <span className="num pt-0.5 text-[12px] text-ink-faint sm:hidden">{live}</span>
        </span>
      </span>
      <span className="flex flex-col gap-2 border-t border-hair pt-3 sm:items-end sm:border-0 sm:pt-0.5">
        <span className="num hidden text-[12px] text-ink-faint sm:block sm:max-w-[240px] sm:text-right">{live}</span>
        <span className="num inline-flex min-h-11 items-center gap-1 self-start whitespace-nowrap text-[13px] font-semibold text-sea group-hover:underline sm:min-h-0 sm:self-end">
          the record <ArrowRight size={14} aria-hidden />
        </span>
      </span>
    </Link>
  )
}
