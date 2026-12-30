/**
 * Compacts an idle coordinator shortly before its prompt cache expires. The summary request then still reads the
 * conversation from the cache, and the next message, hours later, sends a short history instead of a long one uncached.
 */
import type { EngineInterface } from 'claude-code'

import type { Context } from '../types'
import { short } from './costs'

type Usage = Pick<Awaited<ReturnType<EngineInterface['session']['usage']>>, 'context' | 'promptCache'>

export const COMPACT_FROM = 100_000
/** The part of the cache's lifetime that is left when the compaction starts, and the least that it needs. */
const LEAD = 1 / 6
const LEAST_LEAD_MS = 45_000
/** With less than this left, the request could come too late and pay for the whole conversation. */
const TOO_LATE_MS = 10_000
/** A timer can fire a little before its time by the clock, as a real one was seen to. This much too early is on time. */
const EARLY_MS = 1000
const UNITS: Record<string, number> = { s: 1000, m: 60_000, h: 3_600_000 }

/** How long before the expiry to start. Claude Code names the lifetime, such as 5m or 1h. */
export function leadMs(ttl: string): number {
  const [, count = '0', unit = 'm'] = /^(\d+)([smh])$/.exec(ttl) ?? []
  return Math.max(LEAST_LEAD_MS, Number(count) * (UNITS[unit] ?? 0) * LEAD)
}

export function instructions(projects: string[]): string {
  return `This session coordinates ${projects.map(project => `"${project}"`).join(' and ')} with the project-coordinator \
skill. For each project, and any other one that it coordinates, keep the slug, the owner session ID, the exact helper \
command with its options, and native or managed mode. Keep each open worker with what it is doing or waiting for, \
commands that still run, questions that wait for the user, and anything the user said that is not saved in the project's \
files yet. Leave out worker reports and command output that the board already holds. Say that the skill's recovery steps \
come before any new work. If the user has ended the coordination, say only that, and summarize the rest as in any other conversation.`
}

/**
 * How long to wait before compacting a conversation of at least `from` tokens: 0 for now, or more than EARLY_MS. Or why
 * not to: it is `small`, or it is too `late` for the cache.
 */
export async function waitMs($: EngineInterface, from: number): Promise<number | 'small' | 'late'> {
  const { context, promptCache } = await $.session.usage()
  if (promptCache?.expiresAt === undefined || (context.tokens ?? 0) < from) return 'small'
  const left = promptCache.expiresAt - (await $.clock.now())
  if (left < TOO_LATE_MS) return 'late' // Such as after the computer slept. Compacting would cost as much as the next message.
  const wait = left - leadMs(promptCache.ttl)
  return wait <= EARLY_MS ? 0 : wait
}

/** What fills the coordinator's context, and what compacts it next. `idleAt` is when an idle compaction is set to start, or null. */
export function contextLines({ context, promptCache }: Usage, from: number, idleAt: number | null, now: number): Omit<Context, 'session' | 'missed'> {
  const { tokens, window, breakdown } = context
  const wait = idleAt !== null && (tokens ?? 0) >= from ? idleAt - now : null
  const minutes = Math.floor((wait ?? 0) / 60_000)
  const idle = wait !== null
    ? `${wait <= 0 ? 'now' : minutes ? `in ${minutes}m` : 'in under 1m'} if idle`
    : from > 0 && (tokens ?? 0) < from ? `when idle from ${short(from)}` : ''
  // Before the first response there is no cache yet, and Claude Code names a limit that it then replaces.
  const limit = promptCache && breakdown?.autoCompactThreshold
  const full = limit ? `at ${short(limit)}` : breakdown?.isAutoCompactEnabled === false ? 'automatic is off' : ''
  return {
    size: tokens === undefined ? 'known after the next response' : `${short(tokens)} of ${short(window)} (${Math.round((tokens / window) * 100)}%)`,
    isExpired: tokens !== undefined && promptCache?.expiresAt !== undefined && promptCache.expiresAt <= now,
    // What comes at a known time goes first.
    next: (wait !== null ? [idle, full] : [full, idle]).filter(Boolean).join(' · '),
  }
}
