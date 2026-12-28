/**
 * What each worker's session has cost so far. Claude Code writes its own total to a transcript only when a session exits,
 * so what came after that is priced here. Files are read from where the last look ended, and no process is started.
 */
import type { EngineInterface } from 'claude-code'

import type { Worker } from '../types'
import { names } from './helper'

const CHUNK = 1 << 20
/** The most that the engine hands over in one read. */
const LARGEST_CHUNK = 1 << 22
/** About as much as one look reads for all workers together. A longer history takes several looks. */
const BUDGET = 1 << 23
const RETRY_MS = 60_000
const ID = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i

/**
 * US dollars for a million tokens: input, output, and cache reads. Cache writes follow from the input price.
 * From https://platform.claude.com/docs/en/about-claude/pricing on 2026-12-23. A model that is missing shows its tokens.
 */
const PRICES: Record<string, [number, number, number]> = {
  'fable-5-2': [8, 40, 0.2],
  'fable-5-1': [10, 50, 0.25],
  'opus-5-6': [4, 20, 0.2],
  'opus-5-5': [4, 20, 0.2],
  'opus-5': [5, 25, 0.5],
  'sonnet-5-6': [2, 10, 0.1],
  'sonnet-5-5': [2, 10, 0.1],
  'sonnet-5': [2, 10, 0.2],
  'haiku-5-5': [0.1, 0.5, 0.01],
  'haiku-4-5': [1, 5, 0.1],
}
/** Haiku 5.5 costs five times as much for a request with a longer prompt than this. */
const HAIKU_LONG = 100_000
const WEB_SEARCH = 0.01

type Usage = {
  input_tokens?: number
  output_tokens?: number
  cache_read_input_tokens?: number
  cache_creation_input_tokens?: number
  cache_creation?: { ephemeral_1h_input_tokens?: number }
  server_tool_use?: { web_search_requests?: number }
  speed?: string
  inference_geo?: string
}
type Entry = { at: string; usd: number | null; tokens: number; isCovered: boolean }
type File = { path: string; offset: number; chunk: number; isSkipping: boolean }
type Tally = {
  files: File[]
  /** When to look for a missing file again. */
  retryAt: number
  /** One for each API response, since a response is written once for every part of it. */
  entries: Map<string, Entry>
  /** Claude Code's own total. It covers what came before the session went on, at `resumedAt`: LATER until it does. */
  total: number
  resumedAt: string
  tokens: number
}

/** After every time. */
const LATER = '~'

const tallies = new Map<string, Tally>()

export function price(model: string, usage: Usage): number | null {
  const name = /^claude-([a-z]+-\d+(?:-\d{1,2})?)(?:-\d{8})?(?:\[1m\])?$/.exec(model)?.[1] ?? ''
  const rates = Object.hasOwn(PRICES, name) ? PRICES[name] : undefined
  if (!rates) return null
  const [input, output, cacheRead] = rates
  const fresh = usage.input_tokens ?? 0
  const read = usage.cache_read_input_tokens ?? 0
  const written = usage.cache_creation_input_tokens ?? 0
  const long = Math.min(written, usage.cache_creation?.ephemeral_1h_input_tokens ?? 0)
  const place = usage.inference_geo === 'us' ? 1.1 : 1
  const factor = place * (usage.speed === 'fast' ? 2 : 1) * (name === 'haiku-5-5' && fresh + read + written > HAIKU_LONG ? 5 : 1)
  const tokens = input * (fresh + 1.25 * (written - long) + 2 * long) + cacheRead * read + output * (usage.output_tokens ?? 0)
  return (factor * tokens) / 1e6 + WEB_SEARCH * (usage.server_tool_use?.web_search_requests ?? 0)
}

function parse(line: string): Record<string, any> | null {
  try {
    const record: unknown = JSON.parse(line)
    return record && typeof record === 'object' ? record : null
  } catch {
    return null
  }
}

function takeClaude(tally: Tally, line: string, isMain: boolean): void {
  const isResuming = isMain && tally.resumedAt === LATER && line.includes('"timestamp"')
  if (!isResuming && !line.includes('"usage"') && !line.includes('"cost-state"')) return
  const record = parse(line)
  if (record?.type === 'cost-state' && isMain && typeof record.totalCostUSD === 'number') {
    tally.total = record.totalCostUSD
    tally.resumedAt = LATER
    for (const entry of tally.entries.values()) entry.isCovered = true
    return
  }
  if (isResuming && typeof record?.timestamp === 'string') tally.resumedAt = record.timestamp
  const { id, model, usage } = record?.message ?? {}
  if (record?.type !== 'assistant' || typeof id !== 'string' || typeof model !== 'string' || !usage || model === '<synthetic>') return
  if (tally.entries.get(id)?.isCovered) return
  const at = String(record.timestamp ?? '')
  const tokens = (usage.input_tokens ?? 0) + (usage.output_tokens ?? 0) + (usage.cache_read_input_tokens ?? 0) + (usage.cache_creation_input_tokens ?? 0)
  tally.entries.set(id, { at, usd: price(model, usage), tokens, isCovered: false })
}

function takeCodex(tally: Tally, line: string): void {
  if (!line.includes('"token_count"')) return
  const { type, info } = parse(line)?.payload ?? {}
  const total = info?.total_token_usage?.total_tokens
  if (type === 'token_count' && typeof total === 'number') tally.tokens = total
}

function bytes(text: string): number {
  let total = text.length
  for (let index = 0; index < text.length; index += 1) {
    const code = text.charCodeAt(index)
    // Half of a surrogate pair counts for two of its four bytes.
    if (code > 0x7f) total += code > 0x7ff && (code < 0xd800 || code > 0xdfff) ? 2 : 1
  }
  return total
}

/** Hands over the lines that are new since the last look. Returns whether it came to the end. */
async function advance($: EngineInterface, file: File, budget: { left: number }, take: (line: string) => void): Promise<boolean> {
  const { size } = await $.fs.stat(file.path)
  while (file.offset < size) {
    if (budget.left <= 0) return false
    const length = Math.min(file.chunk, size - file.offset)
    const text = await $.fs.read(file.path, { offset: file.offset, length })
    budget.left -= length
    const end = text.lastIndexOf('\n') + 1
    if (end) {
      const lines = text.slice(0, end).split('\n')
      for (const line of file.isSkipping ? lines.slice(1) : lines) take(line)
      // A part can start inside a character. Each byte that is left of it reads as one mark, which takes three bytes itself.
      const torn = file.isSkipping ? /^\ufffd*/.exec(text)?.[0].length ?? 0 : 0
      Object.assign(file, { offset: file.offset + bytes(text.slice(0, end)) - 2 * torn, chunk: CHUNK, isSkipping: false })
    } else if (file.offset + length >= size) {
      break // A line that is still being written.
    } else if (file.chunk < LARGEST_CHUNK) {
      file.chunk *= 4
    } else {
      Object.assign(file, { offset: file.offset + length, isSkipping: true })
    }
  }
  return true
}

/** Whether a file is shorter than what was read of it, so that it was written anew. */
async function isRewritten($: EngineInterface, files: File[]): Promise<boolean> {
  for (const file of files) {
    const stat = await $.fs.stat(file.path).catch(() => null)
    if (stat && stat.size < file.offset) return true
  }
  return false
}

/** The transcript of a Claude session. Its folder is named after the one that the session started in. */
export async function claudeFile($: EngineInterface, home: string, id: string, workspace: string): Promise<string | null> {
  const projects = `${(await $.env.get('CLAUDE_CONFIG_DIR')) || `${home}/.claude`}/projects`
  const guess = workspace.replace(/[^A-Za-z0-9]/g, '-')
  for (const folder of [...(guess ? [guess] : []), ...(await names($, projects))]) {
    const path = `${projects}/${folder}/${id}.jsonl`
    if (await $.fs.exists(path).catch(() => false)) return path
  }
  return null
}

/** The log of a Codex thread. It lies under the local day that the thread started on, and the ID holds that time. */
async function codexFile($: EngineInterface, home: string, id: string): Promise<string | null> {
  const started = parseInt(id.replace(/-/g, '').slice(0, 12), 16)
  for (const days of [0, -1, 1]) {
    const day = new Date(started + days * 86_400_000)
    if (Number.isNaN(day.getTime())) return null
    const folder = `${(await $.env.get('CODEX_HOME')) || `${home}/.codex`}/sessions/${day.toISOString().slice(0, 10).replaceAll('-', '/')}`
    const name = (await names($, folder)).find(name => name.startsWith('rollout-') && name.endsWith(`-${id}.jsonl`))
    if (name) return `${folder}/${name}`
  }
  return null
}

function sum(tally: Tally): string {
  let usd = tally.total
  let tokens = 0
  for (const entry of tally.entries.values()) {
    if (entry.isCovered || entry.at < tally.resumedAt) continue // Claude Code's own total has it.
    if (entry.usd === null) tokens += entry.tokens
    else usd += entry.usd
  }
  if (usd) return `${dollars(usd)}${tokens ? '+' : ''}`
  return amount(tokens || tally.tokens)
}

export function dollars(usd: number): string {
  return usd < 0.01 ? '<$0.01' : `$${usd < 100 ? usd.toFixed(2) : Math.round(usd)}`
}

export function amount(tokens: number): string {
  return tokens ? `${short(tokens)} tok` : ''
}

export function short(tokens: number): string {
  if (tokens < 1000) return String(tokens)
  return tokens < 999_500 ? `${Math.round(tokens / 1000)}k` : `${(tokens / 1e6).toFixed(1)}M`
}

/** The CLI whose files tell what a worker used, or null when none can. */
export function costSource(worker: Worker): 'claude' | 'codex' | null {
  const cli = worker.backend === 'managed' ? worker.harness ?? 'codex' : worker.backend
  return (cli === 'claude' || cli === 'codex') && ID.test(worker.address ?? '') ? cli : null
}

/** The cost of each of these workers by session ID, as text. One that is not read to its end has "…" after it. */
export async function readCosts($: EngineInterface, workers: Worker[]): Promise<Record<string, string>> {
  const home = (await $.env.get('USERPROFILE')) || (await $.env.get('HOME')) || ''
  const now = await $.clock.now()
  const found: Record<string, string> = {}
  const budget = { left: BUDGET }
  for (const worker of workers) {
    const source = costSource(worker)
    const id = worker.address ?? ''
    if (!source) continue
    if (await isRewritten($, tallies.get(id)?.files ?? [])) tallies.delete(id)
    const tally: Tally = tallies.get(id) ?? { files: [], retryAt: 0, entries: new Map(), total: 0, resumedAt: '', tokens: 0 }
    tallies.set(id, tally)
    const add = (path: string) => {
      if (!tally.files.some(file => file.path === path)) tally.files.push({ path, offset: 0, chunk: CHUNK, isSkipping: false })
    }
    if (!tally.files.length && now >= tally.retryAt) {
      tally.retryAt = now + RETRY_MS
      const path = source === 'claude' ? await claudeFile($, home, id, worker.workspace ?? '') : await codexFile($, home, id)
      if (path) add(path)
    }
    const main = tally.files[0]
    if (!main) continue
    if (source === 'claude') {
      const folder = `${main.path.replace(/\.jsonl$/, '')}/subagents`
      for (const name of await names($, folder)) if (name.endsWith('.jsonl')) add(`${folder}/${name}`)
    }
    let isWhole = true
    for (const file of tally.files) {
      const take = (line: string) => (source === 'claude' ? takeClaude(tally, line, file === main) : takeCodex(tally, line))
      isWhole = (await advance($, file, budget, take).catch(() => false)) && isWhole
    }
    found[id] = `${sum(tally)}${isWhole ? '' : '…'}`
  }
  return found
}
