/** Opens a worker's session in a new Windows Terminal tab. */
import type { EngineInterface } from 'claude-code'

import type { Session } from './format'
import { isThere, searchPath } from './helper'

const NO_TERMINAL = 'Windows Terminal could not be started.'

/**
 * The full path of a CLI. By name, Windows would look in the worker's folder first, where a repository can hold a program
 * of that name. A .cmd file, which npm installs, starts Node by name, so it is not used.
 */
async function program($: EngineInterface, cli: string): Promise<string> {
  for (const folder of await searchPath($)) {
    const path = `${folder.replace(/\//g, '\\').replace(/\\+$/, '')}\\${cli}.exe`
    // Windows Terminal splits its command line at semicolons.
    if (!/[;"]/.test(path) && (await isThere($, path))) return path
  }
  throw new Error(`${cli}.exe was not found in PATH.`)
}

/** Rejects with a sentence for the user. */
export async function openTab($: EngineInterface, session: Session): Promise<void> {
  const { folder } = session
  if (folder && !/^[a-z]:/i.test(folder)) throw new Error('Its folder is not on a drive of this computer.')
  if (folder && !(await isThere($, folder))) throw new Error(`Its folder is gone: ${folder}`)
  const [cli = '', ...rest] = session.argv
  const command = [await program($, cli), ...rest]
  // The most recently used window is the one with this panel. Without any, Windows Terminal opens one. A fresh environment
  // keeps this session's own variables, among them credentials of a background session, out of the worker's.
  // Without a folder it would hold on to the plugin's, which could then not be updated.
  const start = folder ?? ((await $.env.get('USERPROFILE')) || '')
  const argv = ['wt.exe', '-w', '0', 'new-tab', '--reloadEnvironment', ...(start && !/[;"]/.test(start) ? ['-d', start] : []), ...command]
  const ran = await $.process.run(argv, { cwd: $.plugin.root }).catch(() => null)
  if (ran?.exitCode !== 0) throw new Error(NO_TERMINAL)
}
