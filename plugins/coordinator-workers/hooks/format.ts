/** Turns board data into safe display text. Worker names, roles, and checkpoints are untrusted. */
import type { Board, Finding, Group, Report, Worker } from '../types'

export const GROUP_LABELS: Record<string, string> = {
  waiting_on_you: 'Waiting on You',
  ready_for_review: 'Review',
  landing: 'Landing',
  working: 'Working',
  idle: 'Idle',
  resolved: 'Resolved',
}

/** The groups of a status update, the most useful first. The last one holds what the update does not cover. */
export const NEED_LABELS: Record<string, string> = {
  needs_you: 'Needs You',
  ready: 'Ready to Resolve',
  coordinator: 'Needs the Coordinator',
  unclear: 'Unclear If Finished',
  in_progress: 'In Progress',
  changed: 'Changed Since the Update',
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

const RESUME: Record<string, string[]> = {
  claude: ['claude', '--resume'],
  codex: ['codex', 'resume'],
  copilot: ['copilot', '--resume'],
}

/** How to open a worker's session. A resumed one has to start in the worker's own folder. */
export type Session = { argv: string[]; folder: string | null }

/**
 * How to open the session of a worker, or a sentence that says why it cannot be opened. A native Claude worker is a
 * background session, which can be attached to at any time. A managed one has a process of its own during a turn, and a
 * second process must not write to the same conversation.
 */
export function sessionOf(worker: Worker): Session | string {
  const [id, short] = /^([0-9a-f]{8})(?:(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})?$/i.exec(worker.address ?? '') ?? []
  if (worker.backend === 'claude') {
    return short ? { argv: ['claude', 'attach', short], folder: null } : 'The coordinator has not recorded it.'
  }
  // The first boards had no harness. The coordinator runs their managed workers with Codex.
  const harness = worker.harness ?? 'codex'
  const resume = Object.hasOwn(RESUME, harness) ? RESUME[harness] : undefined
  if (worker.backend !== 'managed' || !resume) return 'Only the session that started it can open it.'
  if (worker.status === 'Active' || worker.status === 'Reserved') return 'Its turn is still running. Open it afterwards.'
  if (!id || id === short) return 'The coordinator has not recorded it.'
  if (worker.workspace === undefined) return 'Update the project-coordinator skill to open it.'
  const folder = worker.workspace ?? ''
  // It becomes an argument of Windows Terminal, which splits its command line at semicolons.
  const isPlain = /^(?:[a-z]:[\\/]|\/(?![\\/]))[^;"*?<>|\u0000-\u001f\u007f-\u009f]*$/i.test(folder)
  return isPlain ? { argv: [...resume, id], folder } : 'Its folder has a path that cannot be used here.'
}

/** The full session ID of a Claude worker that can be opened now, or null. */
export function claudeId(worker: Worker): string | null {
  const session = sessionOf(worker)
  const id = worker.address ?? ''
  return typeof session !== 'string' && session.argv[0] === 'claude' && id.length === 36 ? id : null
}

/** The worker as the coordinator knows it, or null for a name the board would never have accepted. */
function mention(worker: Worker, project: string): string | null {
  return /^[a-z][a-z0-9-]{0,47}$/.test(worker.name) && /^[a-z0-9][a-z0-9-]*$/.test(project)
    ? `worker "${worker.name}" in project "${project}"`
    : null
}

/** The visible prompt that asks the coordinator about a worker, or null. */
export function question(worker: Worker, project: string): string | null {
  const name = mention(worker, project)
  return name && `What is the state of ${name}, and does it need anything from me? Check its board entry and its live session.`
}

/** What the status update found out about a worker, unless its record or messages have changed since. */
export function findingOf(report: Report | null, worker: Worker): Finding | null {
  const found = report && Object.hasOwn(report.workers, worker.name) ? report.workers[worker.name] : undefined
  return found && found.revision === worker.revision && found.undelivered === worker.undelivered ? found : null
}

/** The open workers by what they need next. */
export function byNeed(board: Board, report: Report): Group[] {
  const needOf = (worker: Worker) => {
    const need = findingOf(report, worker)?.need ?? ''
    return Object.hasOwn(NEED_LABELS, need) ? need : 'changed'
  }
  return Object.keys(NEED_LABELS).map(key => ({ key, workers: openWorkers(board).filter(worker => needOf(worker) === key) }))
}

/** The visible prompt that has the coordinator follow up on a status update, or null when nothing is left for it. */
export function followUp(board: Board, report: Report): string | null {
  const groups = byNeed(board, report)
  const named = (key: string) => (groups.find(group => group.key === key)?.workers ?? [])
    .filter(worker => mention(worker, board.project)).map(worker => worker.name).join(', ')
  const stuck = named('coordinator')
  const unclear = named('unclear')
  if (!stuck && !unclear) return null
  return [
    `Follow up on workers of project "${board.project}".`,
    stuck && `These are stuck or their result is missing, so check their session and pull request and get them going again: ${stuck}.`,
    unclear && `Tell me for each of these whether it is finished, no longer relevant, or still needed, and why: ${unclear}.`,
    'Resolve none of them without my OK.',
  ].filter(Boolean).join(' ')
}

/** Older boards call it Retired. */
export function isResolved(worker: Worker): boolean {
  return worker.status === 'Resolved' || worker.status === 'Retired'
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
