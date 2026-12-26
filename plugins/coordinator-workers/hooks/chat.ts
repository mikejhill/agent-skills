/** Opens a worker's session in a chat tab of the VS Code extension. The rules are from the code of its version 2.1.357. */
import type { EngineInterface } from 'claude-code'

import type { Worker } from '../types'
import { claudeFile } from './costs'
import { sessionOf } from './format'
import { isThere } from './helper'

/** How much of each end of a session file the extension reads. */
const END = 1 << 16
/** The clients whose sessions the extension hides. */
const HIDDEN = new Set(['sdk-cli', 'sdk-ts', 'sdk-py'])

/** The client named at the start of each session, by ID. It stays the same as long as the file is there. */
const clients = new Map<string, { path: string; client: string }>()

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
  if (client === undefined || HIDDEN.has(client)) return null
  return (await isSearched($, worker.workspace ?? '')) ? `vscode://anthropic.claude-code/open?session=${id}` : null
}

/** The first client that the start of a session names, or else the last one that its end names. Undefined without its file. */
async function clientOf($: EngineInterface, id: string, workspace: string): Promise<string | undefined> {
  const known = clients.get(id)
  if (known && (await isThere($, known.path))) return known.client
  clients.delete(id)
  const home = (await $.env.get('USERPROFILE')) || (await $.env.get('HOME')) || ''
  const path = await claudeFile($, home, id, workspace)
  if (!path) return undefined
  try {
    const client = named(await $.fs.read(path, { offset: 0, length: END }))[0]
    if (client) {
      clients.set(id, { path, client })
      return client
    }
    const { size } = await $.fs.stat(path)
    return named(await $.fs.read(path, { offset: Math.max(0, size - END), length: END })).at(-1) ?? ''
  } catch {
    return undefined
  }
}

/** Quotes inside a message are escaped, so only a real field matches. */
function named(text: string): string[] {
  return [...text.matchAll(/"entrypoint": ?"([^"\\]+)"/g)].map(match => match[1] ?? '')
}

/** Whether the extension looks in this folder: it is the one of its window, or the top of a worktree of the same repository. */
async function isSearched($: EngineInterface, folder: string): Promise<boolean> {
  const here = plain(await $.session.cwd())
  if (isSame(here, plain(folder))) return true
  const repository = await repositoryAt($, plain(folder))
  if (!repository) return false
  for (let above = here; above.includes('/'); above = above.slice(0, above.lastIndexOf('/'))) {
    const other = await repositoryAt($, above)
    if (other !== undefined) return other !== null && isSame(repository, other)
  }
  return false
}

function plain(path: string): string {
  return path.replace(/\\/g, '/').replace(/\/+$/, '')
}

function isSame(one: string, other: string): boolean {
  return one === other || (/^[a-z]:/i.test(one) && one.toLowerCase() === other.toLowerCase())
}

/**
 * The Git folder that the worktree with its top here shares with the others, null for one without others, or undefined
 * if no worktree has its top here. From files, since asking Git would start a process for each drawing.
 */
async function repositoryAt($: EngineInterface, folder: string): Promise<string | null | undefined> {
  const stat = await $.fs.stat(`${folder}/.git`).catch(() => null)
  if (!stat) return undefined
  if (stat.kind === 'dir') return `${folder}/.git`
  const link = await $.fs.read(`${folder}/.git`, { offset: 0, length: 4096 }).catch(() => '')
  const shared = /^gitdir: (.+)[\\/]worktrees[\\/][^\\/\r\n]+\s*$/.exec(link)?.[1]
  return shared ? from(folder, plain(shared)) : null
}

/** Git can write the path relative to the worktree. */
function from(folder: string, path: string): string {
  if (/^(?:\/|[a-z]:\/)/i.test(path)) return path
  const parts = folder.split('/')
  for (const part of path.split('/')) {
    if (part === '..') parts.pop()
    else if (part !== '.') parts.push(part)
  }
  return parts.join('/')
}
