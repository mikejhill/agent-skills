/** Runs the project-coordinator skill's helper commands, never with a window. */
import type { EngineInterface } from 'claude-code'

import type { Board, Finding } from '../types'

export type Answer = { board: Board | null; unreadable?: string[]; undecided?: boolean; other_projects?: string[] }
export type Options = { helper: string; python: string }

const NOT_FOUND = 'The project-coordinator skill was not found. Set Coordinator Helper in /config.'
const NOT_ABSOLUTE = 'Coordinator Helper in /config must be a full path.'
const OUTDATED = 'The installed project-coordinator skill is too old for this mod. Update the skill.'
const NO_PYTHON = 'Python 3.10 or later was not found. Set Python in /config.'
const NOT_WINDOWLESS = 'On Windows, Python in /config must be the full path of a pythonw.exe, not a Microsoft Store alias.'
const NOT_RELEASED = 'Its background process could not be ended.'
const NO_ANSWER = 'The project-coordinator helper did not answer in time.'
const TOO_LONG = 'The board is too large to show.'
const TIMEOUT_MS = 15_000
/** Removing a large worktree takes a while. */
const SETTLE_TIMEOUT_MS = 300_000
/** Many pull requests on a slow connection. */
const CHECK_TIMEOUT_MS = 180_000
const UNKNOWN = 'The project-coordinator helper did not finish. The list shows what the board says now.'
const OLDEST_MINOR = 10
const STORE_ALIAS = /[\\/]WindowsApps([\\/]|$)/i

let found: { helper: string; python: string } | undefined

/** Whether a path means the same from every directory. `C:/x` does not on Linux, nor `/x` on Windows. */
async function isAbsolute($: EngineInterface, path: string): Promise<boolean> {
  const isWindows = (await $.session.info()).platform === 'windows'
  return isWindows ? /^(?:[a-z]:[\\/]|[\\/]{2}[^\\/])/i.test(path) : path.startsWith('/')
}

/** Whether a file can be seen. A closed folder is passed over like a missing one. */
export async function isThere($: EngineInterface, path: string): Promise<boolean> {
  return $.fs.exists(path).catch(() => false)
}

async function locate($: EngineInterface, options: Options): Promise<string> {
  const home = (await $.env.get('USERPROFILE')) || (await $.env.get('HOME')) || ''
  const config = (await $.env.get('CLAUDE_CONFIG_DIR')) || `${home}/.claude`
  const path = 'skills/project-coordinator/scripts/coordinator'
  const candidates = options.helper
    ? [options.helper.replace(/^~(?=[\\/])/, home)]
    : [`${$.plugin.root}/../../${path}`, `${config}/${path}`, `${home}/.agents/${path}`]
  for (const candidate of candidates) {
    // The folder is remembered and run from, so a relative one would mean other code after a change of directory.
    if (!(await isAbsolute($, candidate))) {
      if (options.helper) throw new Error(NOT_ABSOLUTE)
      continue
    }
    if (await isThere($, `${candidate}/__main__.py`)) return candidate
  }
  throw new Error(NOT_FOUND)
}

/** The folders of PATH on Windows. A relative one would mean another folder in every directory. */
export async function searchPath($: EngineInterface): Promise<string[]> {
  return ((await $.env.get('PATH')) || '').split(';').map(folder => folder.trim().replace(/^"|"$/g, ''))
    .filter(folder => /^[a-z]:[\\/]/i.test(folder))
}

export async function names($: EngineInterface, folder: string): Promise<string[]> {
  return (await $.fs.list(folder).catch(() => [])).map(entry => entry.name)
}

/**
 * The pythonw.exe to use on Windows. It is a GUI program, so Windows gives it no console, whatever flags start it.
 * Never `python` or `py` (console programs), `pyw` (reports a problem in a message box), or a WindowsApps alias
 * (can open the Microsoft Store). Looks at files only, because asking a Python for its version would start it.
 */
async function windowlessPython($: EngineInterface, chosen: string): Promise<string> {
  if (chosen) {
    const python = chosen.replace(/([\\/])python(?:\.exe)?$/i, '$1pythonw.exe')
    const isWindowless = /^[a-z]:[\\/](?:.*[\\/])?pythonw\.exe$/i.test(python) && !STORE_ALIAS.test(python)
    if (!isWindowless || !(await isThere($, python))) throw new Error(NOT_WINDOWLESS)
    return python
  }
  const installs = `${(await $.env.get('LOCALAPPDATA')) || ''}/Programs/Python`
  const folders = [
    ...(await searchPath($)),
    ...(await names($, installs)).map(name => `${installs}/${name}`),
  ].filter(folder => /^[a-z]:[\\/]/i.test(folder) && !STORE_ALIAS.test(folder))
  for (const folder of folders) {
    if (!(await isThere($, `${folder}/pythonw.exe`))) continue
    const minors = (await names($, folder)).map(name => Number(/^python3(\d\d)\.dll$/i.exec(name)?.[1] ?? 0))
    if (minors.some(minor => minor >= OLDEST_MINOR)) return `${folder}/pythonw.exe`
  }
  throw new Error(NO_PYTHON)
}

/** Where a session was before VS Code may open it, or why it may not. */
export type Released = { was: 'background' | 'open' | 'closed' } | { reason: string }

/**
 * Ends the background process of an idle Claude session, so that VS Code can open the conversation. The helper does it,
 * since Claude Code itself is a console program, which could open a window.
 */
export async function release($: EngineInterface, session: string): Promise<Released> {
  if (!found) return { reason: NO_ANSWER }
  try {
    const ran = await $.process.run([found.python, '-B', '.', 'release', session], { cwd: found.helper, timeoutMs: 2 * TIMEOUT_MS })
    if (ran.stderr.includes("invalid choice: 'release'")) return { reason: OUTDATED }
    if (ran.exitCode !== 0) return { reason: ran.stderr.trim().slice(0, 300) || NOT_RELEASED }
    const answer = JSON.parse(ran.stdout) as { released?: unknown; was?: string; reason?: string }
    if (answer.released !== true) return { reason: answer.reason || NOT_RELEASED }
    return { was: answer.was === 'open' || answer.was === 'closed' ? answer.was : 'background' }
  } catch {
    return { reason: NO_ANSWER }
  }
}

/** What is left to tell: why a worktree stayed and where, or the new branch of a reopened worker. */
export type Settled = { kept?: string; workspace?: string; branch?: string; undelivered?: number }

/** Resolves or reopens a worker, if it still has the revision that the user saw. */
export async function press(
  $: EngineInterface,
  to: 'resolve' | 'reopen',
  session: string,
  project: string,
  worker: string,
  revision: number | null | undefined,
): Promise<Settled | { reason: string }> {
  if (!found) return { reason: NO_ANSWER }
  if (typeof revision !== 'number') return { reason: OUTDATED }
  try {
    const argv = [found.python, '-B', '.', '--project', project, 'button', to, session, worker, String(revision)]
    const ran = await $.process.run(argv, { cwd: found.helper, timeoutMs: SETTLE_TIMEOUT_MS })
    if (ran.stderr.includes("invalid choice: 'button'")) return { reason: OUTDATED }
    if (ran.exitCode !== 0) return { reason: ran.stderr.trim().replace(/^Coordinator error: /, '').slice(0, 400) || UNKNOWN }
    return JSON.parse(ran.stdout) as Settled
  } catch {
    return { reason: UNKNOWN }
  }
}

/** What each open worker needs next. The helper asks Claude Code and GitHub, which takes a few seconds. */
export async function check(
  $: EngineInterface,
  session: string,
  project: string,
): Promise<{ workers: Record<string, Finding>; problem?: string } | { reason: string }> {
  if (!found) return { reason: NO_ANSWER }
  try {
    const ran = await $.process.run([found.python, '-B', '.', '--project', project, 'check', session], { cwd: found.helper, timeoutMs: CHECK_TIMEOUT_MS })
    if (ran.stderr.includes("invalid choice: 'check'")) return { reason: OUTDATED }
    if (ran.exitCode !== 0) return { reason: ran.stderr.trim().replace(/^Coordinator error: /, '').slice(0, 400) || NO_ANSWER }
    return JSON.parse(ran.stdout) as { workers: Record<string, Finding>; problem?: string }
  } catch {
    return { reason: NO_ANSWER }
  }
}

/** The board this session coordinates. Rejects with a sentence for the user. */
export async function ask(
  $: EngineInterface,
  options: Options,
  session: string,
  isResolvedShown: boolean,
): Promise<Answer> {
  const helper = found?.helper ?? (await locate($, options))
  const isWindows = (await $.session.info()).platform === 'windows'
  const choices = found ? [found.python]
    : isWindows ? [await windowlessPython($, options.python)]
      : options.python ? [options.python]
        : ['python3', 'python']
  let problem = NO_PYTHON
  for (const python of choices) {
    const argv = [python, '-B', '.', 'workers', session, ...(isResolvedShown ? ['--resolved'] : [])]
    const started = await $.clock.now()
    let ran
    try {
      // Runs the helper's folder from inside it, so that nothing in the user's project can stand in for Python.
      ran = await $.process.run(argv, { cwd: helper, timeoutMs: TIMEOUT_MS })
    } catch {
      // A Python that cannot start fails at once. The error does not say which of the two it was.
      if ((await $.clock.now()) - started >= TIMEOUT_MS) throw new Error(NO_ANSWER)
      continue
    }
    if (ran.exitCode === 0 && ran.isStdoutTruncated) throw new Error(TOO_LONG)
    if (ran.exitCode === 0) {
      const answer = JSON.parse(ran.stdout) as Answer
      found = { helper, python }
      return answer
    }
    if (ran.stderr.includes("invalid choice: 'workers'")) problem = OUTDATED
    else if (ran.stderr.includes('Coordinator error:')) problem = ran.stderr.trim().slice(0, 300)
  }
  found = undefined
  throw new Error(problem)
}
