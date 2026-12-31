/** Opens a worker's session in a chat tab of the VS Code extension. The rules are from the code of its version 2.1.357. */
import type { EngineInterface } from 'claude-code'

import type { Worker } from '../types'
import { claudeFile } from './costs'
import { claudeId } from './format'
import { isThere, searchPath } from './helper'

/** How much of each end of a session file the extension reads. */
const END = 1 << 16
/** The clients whose sessions the extension hides. */
const HIDDEN = new Set(['sdk-cli', 'sdk-ts', 'sdk-py'])

/** The client named at the start of each session, by ID. It stays the same as long as the file is there. */
const clients = new Map<string, { path: string; client: string }>()
/** When a session file was not found, by ID. Looking through every project folder is too much for each drawing. */
const misses = new Map<string, number>()
const MISS_MS = 30_000

/** How to open a session in the extension: with a link, for some in a window of this folder, which that program shows. */
export type Chat = { link: string; window: { program: string; folder: string } | null }

/**
 * How to open a worker's session in the extension, or null if that hides it or has no window for it. A background session
 * has to be released first, because the extension can only start a process of its own. Other CLIs it does not know.
 */
export async function chatOf($: EngineInterface, worker: Worker): Promise<Chat | null> {
  const id = claudeId(worker)
  if (!id) return null
  const client = await clientOf($, id, worker.workspace ?? '')
  if (client === undefined || HIDDEN.has(client)) return null
  const link = `vscode://anthropic.claude-code/open?session=${id}`
  const folder = worker.workspace ?? ''
  if (await isSearched($, folder)) return { link, window: null }
  const canHaveWindow = (await $.session.info()).platform === 'windows' && /^[a-z]:[\\/]/i.test(folder) && (await $.fs.stat(folder).catch(() => null))?.kind === 'dir'
  // Looked for now, because a background process that was ended for a window that cannot open would be ended for nothing.
  const program = canHaveWindow ? await visualStudioCode($) : null
  return program ? { link, window: { program, folder } } : null
}

/**
 * Shows a folder in a window of VS Code on Windows: its own if it has one, else a new one. That window is then the one
 * that gets the next link, also while it still loads (tested with 1.151.1). Started as the program itself, because
 * `code` is a script that would hand this session's environment on to the window.
 */
export async function showFolder($: EngineInterface, { program, folder }: NonNullable<Chat['window']>): Promise<boolean> {
  try {
    // Without the flag, a setting can put the folder in place of the coordinator's window.
    return (await $.process.run([program, '--new-window', folder], { cwd: $.plugin.root })).exitCode === 0
  } catch {
    return false
  }
}

/** Beside the folder that VS Code puts in PATH, or where its installers put it. */
async function visualStudioCode($: EngineInterface): Promise<string | null> {
  const inPath = (await searchPath($)).map(folder => /^(.+[\\/]Microsoft VS Code)[\\/]bin[\\/]*$/i.exec(folder)?.[1])
  const local = await $.env.get('LOCALAPPDATA')
  const shared = await $.env.get('ProgramFiles')
  for (const folder of [...inPath, local && `${local}\\Programs\\Microsoft VS Code`, shared && `${shared}\\Microsoft VS Code`]) {
    if (folder && (await isThere($, `${folder}\\Code.exe`))) return `${folder}\\Code.exe`
  }
  return null
}

/** The first client that the start of a session names, or else the last one that its end names. Undefined without its file. */
async function clientOf($: EngineInterface, id: string, workspace: string): Promise<string | undefined> {
  const known = clients.get(id)
  if (known && (await isThere($, known.path))) return known.client
  clients.delete(id)
  const home = (await $.env.get('USERPROFILE')) || (await $.env.get('HOME')) || ''
  const now = await $.clock.now()
  if (now - (misses.get(id) ?? -Infinity) < MISS_MS) return undefined
  misses.delete(id)
  const path = await claudeFile($, home, id, workspace)
  if (!path) {
    misses.set(id, now)
    return undefined
  }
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
