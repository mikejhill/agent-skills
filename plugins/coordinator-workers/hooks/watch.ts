/** Tells from file times alone whether a board changed, so that a timer never has to start a process. */
import type { EngineInterface } from 'claude-code'

/** What each board's files looked like, by project folder. */
export type Marks = Record<string, string>

/** The folder of boards: the same rule as `home()` in the skill's board.py. */
async function boardsFolder($: EngineInterface): Promise<string> {
  const { platform } = await $.session.info()
  const home = (platform === 'windows' ? await $.env.get('USERPROFILE') : await $.env.get('HOME')) || ''
  let base = `${home}/Library/Application Support`
  if (platform === 'windows') {
    const local = (await $.env.get('LOCALAPPDATA')) || ''
    base = /^[a-z]:[\\/]/i.test(local) ? local : `${home}/AppData/Local`
  } else if (platform !== 'macos') {
    const state = (await $.env.get('XDG_STATE_HOME')) || ''
    base = state.startsWith('/') ? state : `${home}/.local/state`
  }
  return `${base}/agent-skills/project-coordinator`
}

/** What a look at a path gives when nothing is there. Any other failure is not an answer, so it stays an error. */
function absent<T>(value: T): (error: unknown) => T {
  return error => {
    if (/failed: ENOENT\b/.test(String(error))) return value
    throw error
  }
}

async function mark($: EngineInterface, path: string): Promise<string> {
  const stat = await $.fs.stat(path).catch(absent(undefined))
  return stat ? `${stat.size}:${stat.mtimeMs}:${stat.version ?? ''}` : ''
}

/** The marks of one project's board, or of every board. Rejects when that cannot be told. */
export async function boardMarks($: EngineInterface, project?: string): Promise<Marks> {
  const folder = await boardsFolder($)
  const projects = project === undefined
    ? (await $.fs.list(folder).catch(absent([]))).filter(entry => entry.kind === 'dir').map(entry => entry.name).sort()
    : [project]
  const marks: Marks = {}
  for (const name of projects) {
    const board = `${folder}/${name}/board.sqlite3`
    const main = await mark($, board)
    // With write-ahead logging, a commit can change only the -wal file.
    if (main) marks[name] = `${main}|${await mark($, `${board}-wal`)}`
  }
  return marks
}
