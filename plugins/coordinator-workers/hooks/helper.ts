/** Runs the project-coordinator skill's read-only `workers` command. */
import type { EngineInterface } from 'claude-code'

import type { Board } from '../types'

export type Answer = { board: Board | null; unreadable?: string[] }
export type Options = { helper: string; python: string }

const NOT_FOUND = 'The project-coordinator skill was not found. Set Coordinator Helper in /config.'
const OUTDATED = 'The installed project-coordinator skill is too old for this mod. Update the skill.'

let found: { helper: string; python: string } | undefined

async function locate($: EngineInterface, options: Options): Promise<string> {
  const home = (await $.env.get('USERPROFILE')) || (await $.env.get('HOME')) || ''
  const config = (await $.env.get('CLAUDE_CONFIG_DIR')) || `${home}/.claude`
  const path = 'skills/project-coordinator/scripts/coordinator'
  const candidates = options.helper
    ? [options.helper.replace(/^~(?=[\\/])/, home)]
    : [`${$.plugin.root}/../../${path}`, `${config}/${path}`, `${home}/.agents/${path}`]
  for (const candidate of candidates) {
    if (await $.fs.exists(`${candidate}/__main__.py`)) return candidate
  }
  throw new Error(NOT_FOUND)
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
  const choices = found
    ? [found.python]
    : options.python
      ? [options.python]
      : isWindows
        ? ['py', 'python']
        : ['python3', 'python']
  let problem = 'Python 3.10 or later was not found. Set Python in /config.'
  for (const python of choices) {
    const launcher = python === 'py' ? ['py', '-3'] : [python]
    const argv = [...launcher, '-B', helper, 'workers', session, ...(isResolvedShown ? ['--resolved'] : [])]
    let ran
    try {
      // The helper's folder, so that nothing in the user's project can stand in for Python.
      ran = await $.process.run(argv, { cwd: helper, timeoutMs: 15_000 })
    } catch {
      continue
    }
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
