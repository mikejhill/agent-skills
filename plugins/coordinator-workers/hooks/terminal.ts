/** Opens a worker's session in a new Windows Terminal tab. */
import type { EngineInterface } from 'claude-code'

import type { Session } from './format'
import { isThere, searchPath } from './helper'

const NO_TERMINAL = 'Windows Terminal could not be started.'

/** In the order in which Windows looks. npm installs a .cmd file. */
const ENDINGS = ['exe', 'bat', 'cmd'] as const

/**
 * The command that starts a CLI, by its full path. By name, Windows would look in the worker's folder first, where a
 * repository can hold a program of that name.
 */
async function program($: EngineInterface, cli: string): Promise<string[]> {
  // Where Claude Code's own installer puts it, in case that folder is not in PATH.
  const home = (await $.env.get('USERPROFILE')) || ''
  const own = cli === 'claude' && /^[a-z]:[\\/]/i.test(home) ? [`${home}\\.local\\bin`] : []
  for (const folder of [...(await searchPath($)), ...own]) {
    for (const ending of ENDINGS) {
      const path = `${folder.replace(/\//g, '\\').replace(/\\+$/, '')}\\${cli}.${ending}`
      // Windows Terminal splits its command line at semicolons and fills in %NAME%. The command interpreter gives meaning
      // to more characters.
      if ((ending === 'exe' ? /[;"%]/ : /[;"%^&<>|,=!]/).test(path) || !(await isThere($, path))) continue
      return ending === 'exe' ? [path] : await script($, path)
    }
  }
  throw new Error(`${cli} was not found in PATH.`)
}

/**
 * Runs a .cmd or .bat file. Such a file starts other programs by name, as npm's does with Node. The variable keeps
 * Windows from looking for those in the worker's folder. Claude Code sets the same one for itself.
 */
async function script($: EngineInterface, path: string): Promise<string[]> {
  const windows = (await $.env.get('SystemRoot')) || 'C:\\Windows'
  return [`${windows}\\System32\\cmd.exe`, '/d', '/c', 'set', 'NoDefaultCurrentDirectoryInExePath=1&&', 'call', path]
}

/** Rejects with a sentence for the user. */
export async function openTab($: EngineInterface, session: Session): Promise<void> {
  const { folder } = session
  if (folder && !/^[a-z]:/i.test(folder)) throw new Error('Its folder is not on a drive of this computer.')
  if (folder && !(await isThere($, folder))) throw new Error(`Its folder is gone: ${folder}`)
  const [cli = '', ...rest] = session.argv
  const command = [...(await program($, cli)), ...rest]
  // The most recently used window is the one with this panel. Without any, Windows Terminal opens one. A fresh environment
  // keeps this session's own variables, among them credentials of a background session, out of the worker's.
  // Without a folder it would hold on to the plugin's, which could then not be updated.
  const start = folder ?? ((await $.env.get('USERPROFILE')) || '')
  const argv = ['wt.exe', '-w', '0', 'new-tab', '--reloadEnvironment', ...(start && !/[;"]/.test(start) ? ['-d', start] : []), ...command]
  const ran = await $.process.run(argv, { cwd: $.plugin.root }).catch(() => null)
  if (ran?.exitCode !== 0) throw new Error(NO_TERMINAL)
}
