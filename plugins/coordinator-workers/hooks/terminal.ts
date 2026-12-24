/** Opens a worker's session in a new Windows Terminal tab. */
import type { EngineInterface } from 'claude-code'

import { cut, oneLine } from './format'
import type { Session } from './format'
import { isThere, names, searchPath } from './helper'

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

/** Where a session opens: a new tab, or a split pane on the right of the one in use. */
export type Place = 'tab' | 'side'

const PLACES: Record<Place, string[]> = { tab: ['new-tab'], side: ['split-pane', '--vertical'] }

/**
 * Whether the user may be looking at this in Windows Terminal. An editor started from there passes the variable on, but
 * names itself. Claude Code takes the variable out of a background session, which can be opened from any terminal.
 */
export async function isWindowsTerminal($: EngineInterface): Promise<boolean> {
  if (await $.env.get('CLAUDE_JOB_DIR')) return true
  return Boolean(await $.env.get('WT_SESSION')) && !(await $.env.get('TERM_PROGRAM'))
}

/** Rejects with a sentence for the user. */
export async function openSession($: EngineInterface, session: Session, place: Place): Promise<void> {
  const { folder } = session
  if (folder && !/^[a-z]:/i.test(folder)) throw new Error('Its folder is not on a drive of this computer.')
  if (folder && !(await isThere($, folder))) throw new Error(`Its folder is gone: ${folder}`)
  const [cli = '', ...rest] = session.argv
  const command = [...(await program($, cli)), ...rest]
  // The most recently used window is the one with this panel. Without any, Windows Terminal opens one. A fresh environment
  // keeps this session's own variables, among them credentials of a background session, out of the worker's.
  // Without a folder it would hold on to the plugin's, which could then not be updated.
  const start = folder ?? ((await $.env.get('USERPROFILE')) || '')
  const argv = [await windowsTerminal($), '-w', '0', ...PLACES[place], '--reloadEnvironment', ...(start && !/[;"]/.test(start) ? ['-d', start] : []), ...command]
  let reason: string
  try {
    const { exitCode, stderr } = await $.process.run(argv, { cwd: $.plugin.root })
    if (exitCode === 0) return
    reason = `It ended with code ${exitCode}. ${stderr}`
  } catch (error) {
    reason = error instanceof Error ? error.message : String(error)
  }
  throw new Error(`${NO_TERMINAL} ${cut(oneLine(reason), 200)}`.trim().replace(/[^.…]$/, '$&.'))
}

/**
 * Its name if a folder of PATH has it, else the alias that Windows keeps for it: an editor can run without that folder
 * in its PATH. Looked up in listings, since an alias is a link that a check for a file can miss. Never tried one after
 * the other: a start that only took too long would then open a second tab.
 */
async function windowsTerminal($: EngineInterface): Promise<string> {
  const local = ((await $.env.get('LOCALAPPDATA')) || '').replace(/\//g, '\\').replace(/\\$/, '')
  if (!/^[a-z]:\\/i.test(local)) return 'wt.exe'
  const listings = await Promise.all((await searchPath($)).map(folder => names($, folder)))
  return listings.flat().some(name => name.toLowerCase() === 'wt.exe') ? 'wt.exe' : `${local}\\Microsoft\\WindowsApps\\wt.exe`
}
