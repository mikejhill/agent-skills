/** Opens a worker's session in a new Windows Terminal tab. */
import type { EngineInterface } from 'claude-code'

import type { Session } from './format'
import { isThere, searchPath } from './helper'

const NO_TERMINAL = 'Windows Terminal could not be started.'
/** Windows Terminal splits its command line at semicolons, and cmd rereads these characters in a path that it runs. */
const UNSAFE_EXE = /[;"]/
const UNSAFE_CMD = /[;"&|<>()@^%!]/

/**
 * How to start a CLI by its full path. By name, cmd would look in the worker's folder first, where a repository can hold
 * a program of that name. npm installs a CLI as a .cmd file, which only cmd runs.
 */
async function program($: EngineInterface, cli: string): Promise<string[]> {
  for (const folder of await searchPath($)) {
    const path = `${folder.replace(/\//g, '\\').replace(/\\+$/, '')}\\${cli}`
    if (!UNSAFE_EXE.test(path) && (await isThere($, `${path}.exe`))) return [`${path}.exe`]
    if (!UNSAFE_CMD.test(path) && (await isThere($, `${path}.cmd`))) return ['cmd.exe', '/d', '/c', `${path}.cmd`]
  }
  throw new Error(`${cli} was not found in PATH.`)
}

/** Rejects with a sentence for the user. */
export async function openTab($: EngineInterface, session: Session): Promise<void> {
  const { folder } = session
  if (folder && !(await isThere($, folder))) throw new Error(`Its folder is gone: ${folder}`)
  const [cli = '', ...rest] = session.argv
  const command = [...(await program($, cli)), ...rest]
  // The most recently used window is the one with this panel. Without any, Windows Terminal opens one.
  const argv = ['wt.exe', '-w', '0', 'new-tab', ...(folder ? ['-d', folder] : []), ...command]
  const ran = await $.process.run(argv, { cwd: $.plugin.root }).catch(() => null)
  if (ran?.exitCode !== 0) throw new Error(NO_TERMINAL)
}
