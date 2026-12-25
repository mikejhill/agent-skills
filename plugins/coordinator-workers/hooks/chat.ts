/** Opens a worker's session in a chat tab of the VS Code extension. */
import type { EngineInterface } from 'claude-code'

import type { Worker } from '../types'
import { claudeFile } from './costs'
import { sessionOf } from './format'

/** Far enough for the first message, which holds the worker's whole brief. */
const HEAD = 1 << 20
/** The clients whose sessions the extension hides, by the first one that a session names. From its code, version 2.1.357. */
const HIDDEN = new Set(['sdk-cli', 'sdk-ts', 'sdk-py'])

/** The first client of each session by ID. It never changes. */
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
  const client = clients.get(id) ?? (await firstClient($, id, worker.workspace ?? ''))
  if (!client) return null
  clients.set(id, client)
  return HIDDEN.has(client) ? null : `vscode://anthropic.claude-code/open?session=${id}`
}

async function firstClient($: EngineInterface, id: string, workspace: string): Promise<string> {
  const home = (await $.env.get('USERPROFILE')) || (await $.env.get('HOME')) || ''
  const path = await claudeFile($, home, id, workspace)
  const text = path ? await $.fs.read(path, { offset: 0, length: HEAD }).catch(() => '') : ''
  for (const line of text.split('\n')) {
    try {
      const client: unknown = JSON.parse(line)?.entrypoint
      if (typeof client === 'string') return client
    } catch {
      // Blank, cut off, or still being written.
    }
  }
  return ''
}
