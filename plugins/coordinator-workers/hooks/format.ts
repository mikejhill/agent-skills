/** Turns board data into safe display text. Worker names, roles, and checkpoints are untrusted. */
import type { Board, Worker } from '../types'

export const GROUP_LABELS: Record<string, string> = {
  waiting_on_you: 'Waiting on You',
  ready_for_review: 'Review',
  landing: 'Landing',
  working: 'Working',
  idle: 'Idle',
  resolved: 'Resolved',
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

/**
 * The link that opens a session in a tab of the VS Code extension, or null. A background session stays with the process
 * that runs it, so the extension could only start a second one, and other CLIs it does not know.
 */
export function chatLink(session: Session | string): string | null {
  if (typeof session === 'string') return null
  const [cli, option, id] = session.argv
  return cli === 'claude' && option === '--resume' ? `vscode://anthropic.claude-code/open?session=${id}` : null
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

/** The visible prompt with the user's OK to resolve a worker, or null. */
export function approval(worker: Worker, project: string): string | null {
  const name = isResolved(worker) ? null : mention(worker, project)
  return name && `Resolve ${name}. You have my OK. If it is still running, stop it first.`
}

/** The visible prompt that asks the coordinator to take up a resolved worker again, or null. */
export function reopening(worker: Worker, project: string): string | null {
  const name = isResolved(worker) ? mention(worker, project) : null
  return name && `Reopen ${name}. Then ask me what it should do next.`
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
