/** Turns board data into safe display text. Worker names, roles, and checkpoints are untrusted. */
import type { Board, Worker } from '../types'

export const GROUP_LABELS: Record<string, string> = {
  waiting_on_you: 'Waiting on You',
  ready_for_review: 'Review',
  landing: 'Landing',
  working: 'Working',
  idle: 'Idle',
}

export const STATUS_COLORS: Record<string, string> = {
  Blocked: 'error',
  Lost: 'error',
  Review: 'warning',
  Landing: 'suggestion',
  Active: 'success',
  Reserved: 'success',
}

const ALERTS: Record<string, string> = {
  Blocked: 'is blocked',
  Lost: 'is lost',
  Review: 'is ready for review',
}

// Escape sequences, control characters, and the marks that reorder or hide text.
const ESCAPES = /\u001b(?:\[[0-?]*[ -/]*[@-~]|\][^\u0007\u001b]*(?:\u0007|\u001b\\)?|.)/g
const HIDDEN = /[\u0000-\u0008\u000b-\u001f\u007f-\u009f\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]/g

/** Text that keeps its line breaks. */
export function clean(text: string | null | undefined): string {
  return (text ?? '')
    .replace(/\r\n?/g, '\n')
    .replace(ESCAPES, '')
    .replace(HIDDEN, '')
    .replace(/\t/g, '  ')
    .trim()
}

export function oneLine(text: string | null | undefined): string {
  return clean(text).replace(/\s+/g, ' ')
}

export function cut(text: string, width: number): string {
  const letters = Array.from(text)
  return letters.length <= width ? text : `${letters.slice(0, Math.max(0, width - 1)).join('')}…`
}

export function age(updated: string, nowMinute: number): string {
  const then = Date.parse(`${updated.replace(' ', 'T')}Z`)
  if (Number.isNaN(then)) return '?'
  const minutes = Math.max(0, nowMinute - Math.floor(then / 60_000))
  if (minutes < 1) return 'now'
  if (minutes < 60) return `${minutes}m`
  return minutes < 1440 ? `${Math.floor(minutes / 60)}h` : `${Math.floor(minutes / 1440)}d`
}

/** Idle for so long that it probably should be resolved. Told from the time, since it comes true without any change. */
export function isStale(board: Board, worker: Worker, nowMinute: number): boolean {
  const isIdle = board.groups.some(group => group.key === 'idle' && group.workers.some(idle => idle.name === worker.name))
  const then = Date.parse(`${worker.updated.replace(' ', 'T')}Z`)
  return isIdle && nowMinute - Math.floor(then / 60_000) >= board.stale_days * 1440
}

export function openWorkers(board: Board | null): Worker[] {
  return board?.groups.flatMap(group => group.workers) ?? []
}

export function findWorker(board: Board | null, name: string): Worker | undefined {
  return [...openWorkers(board), ...(board?.resolved_workers ?? [])].find(worker => worker.name === name)
}

/** Whether the user has to do something about this worker, so that its row says what. */
export function needsUser(worker: Worker): boolean {
  return Object.hasOwn(ALERTS, worker.status)
}

/** The pull request address when it is a plain https URL that is safe to hand to the system's opener. */
export function pullUrl(worker: Worker): string | null {
  const url = worker.pr ?? ''
  return /^https:\/\/[A-Za-z0-9.-]+(?::\d+)?(?:\/[A-Za-z0-9._~-]+)+\/?$/.test(url) ? url : null
}

export function pullLabel(worker: Worker): string {
  const number = /\/(\d+)\/?$/.exec(pullUrl(worker) ?? '')?.[1]
  return number ? `#${number}` : worker.pr ? 'PR' : ''
}

/** Only a native Claude worker is a background session that attach can open. It takes the ID's first part. */
export function attachCommand(worker: Worker): string | null {
  const id = /^([0-9a-f]{8})(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$|^([0-9a-f]{8})$/i.exec(worker.address ?? '')
  return worker.backend === 'claude' && id ? `claude attach ${id[1] ?? id[2]}` : null
}

/** The visible prompt for the coordinator, or null for a name the board would never have accepted. */
export function question(worker: Worker, project: string): string | null {
  return /^[a-z][a-z0-9-]{0,47}$/.test(worker.name) && /^[a-z0-9][a-z0-9-]*$/.test(project)
    ? `What is the state of worker "${worker.name}" in project "${project}", and does it need anything from me? Check its board entry and its live session.`
    : null
}

/** One line about workers that started to need the user since the last poll, or null. */
export function alert(before: Board | null, after: Board | null): string | null {
  if (!before || !after || before.project !== after.project) return null
  const known = new Map([...openWorkers(before), ...(before.resolved_workers ?? [])].map(w => [w.name, w.status]))
  const changed = openWorkers(after).filter(w => ALERTS[w.status] && known.get(w.name) !== w.status)
  const [first] = changed
  if (!first) return null
  if (changed.length > 1) {
    return `${changed.length} workers need you: ${changed.map(w => `${oneLine(w.name)} (${w.status})`).join(', ')}`
  }
  const note = cut(oneLine(first.checkpoint), 80)
  return `${oneLine(first.name)} ${ALERTS[first.status]}${note ? `: ${note}` : ''}`
}
