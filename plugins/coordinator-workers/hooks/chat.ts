/** Opens a worker's session in a chat tab of the VS Code extension. The rules are from the code of its version 2.1.357. */
import type { EngineInterface } from 'claude-code'

import type { Worker } from '../types'
import { claudeFile } from './costs'
import { sessionOf } from './format'

/** How much of each end of a session file the extension reads. */
const END = 1 << 16
/** The clients whose sessions the extension hides. */
const HIDDEN = new Set(['sdk-cli', 'sdk-ts', 'sdk-py'])

/** The client named at the start of each session, by ID. It never changes. */
const clients = new Map<string, string>()

/**
 * The link that opens a worker's session in the extension, or null if it would not find it. A background session stays
 * with the process that runs it, so the extension could only start a second one. Other CLIs it does not know.
 */
export async function chatLink($: EngineInterface, worker: Worker): Promise<string | null> {
  const session = sessionOf(worker)
  if (typeof session === 'string') return null
  const [cli, option, id = ''] = session.argv
  if (cli !== 'claude' || option !== '--resume') return null
  const client = await clientOf($, id, worker.workspace ?? '')
  if (!client || HIDDEN.has(client)) return null
  return (await isNear($, worker.workspace ?? '')) ? `vscode://anthropic.claude-code/open?session=${id}` : null
}

/** The first client that the start of a session names, or else the last one that its end names. */
async function clientOf($: EngineInterface, id: string, workspace: string): Promise<string | undefined> {
  const known = clients.get(id)
  if (known) return known
  const home = (await $.env.get('USERPROFILE')) || (await $.env.get('HOME')) || ''
  const path = await claudeFile($, home, id, workspace)
  if (!path) return undefined
  try {
    const first = named(await $.fs.read(path, { offset: 0, length: END }))[0]
    if (first) clients.set(id, first)
    if (first) return first
    const { size } = await $.fs.stat(path)
    return named(await $.fs.read(path, { offset: Math.max(0, size - END), length: END })).at(-1)
  } catch {
    return undefined
  }
}

/** Quotes inside a message are escaped, so only a real field matches. */
function named(text: string): string[] {
  return [...text.matchAll(/"entrypoint":"([^"\\]+)"/g)].map(match => match[1] ?? '')
}

/** Whether the extension looks in this folder: it is the one of its window, or in the same repository. */
async function isNear($: EngineInterface, folder: string): Promise<boolean> {
  const here = await $.session.cwd()
  if (isSame(here, folder)) return true
  const [repository, other] = [await repositoryOf($, here), await repositoryOf($, folder)]
  return repository !== null && other !== null && isSame(repository, other)
}

function plain(path: string): string {
  return path.replace(/\\/g, '/').replace(/\/+$/, '')
}

function isSame(one: string, other: string): boolean {
  const [first, second] = [plain(one), plain(other)]
  return first === second || (/^[a-z]:/i.test(first) && first.toLowerCase() === second.toLowerCase())
}

/** The Git folder that a folder shares with the other worktrees, or null. From files, since Git would be a process for each drawing. */
async function repositoryOf($: EngineInterface, start: string): Promise<string | null> {
  for (let folder = plain(start); folder.includes('/'); folder = folder.slice(0, folder.lastIndexOf('/'))) {
    const stat = await $.fs.stat(`${folder}/.git`).catch(() => null)
    if (stat?.kind === 'dir') return `${folder}/.git`
    if (stat) {
      const link = await $.fs.read(`${folder}/.git`, { offset: 0, length: 4096 }).catch(() => '')
      const shared = /^gitdir: (.+)[\\/]worktrees[\\/][^\\/\r\n]+\s*$/.exec(link)?.[1]
      return shared ?? null
    }
  }
  return null
}
