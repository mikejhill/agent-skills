import { expect, mock, test } from 'claude-code/testing'
import type { Engine, MockClock } from 'claude-code/testing'
import type { CommandRunInput, On, PaneOpenArgs } from 'claude-code'

import { register } from '../hooks/register'
import type { Board, Worker } from '../types'

const SESSION = '5e551011-aaaa-4bbb-8ccc-000000000001'
const OTHER = '5e551011-aaaa-4bbb-8ccc-000000000002'
const NOW = Date.parse('2026-12-22T12:00:00Z')
const HELPER = '/home/me/.claude/skills/project-coordinator/scripts/coordinator'
const GROUPS: [string, string[]][] = [
  ['waiting_on_you', ['Blocked', 'Lost']],
  ['ready_for_review', ['Review']],
  ['landing', ['Landing']],
  ['working', ['Reserved', 'Active']],
  ['idle', ['Idle', 'Stopped']],
]
const STATUSES = GROUPS.flatMap(([, statuses]) => statuses)

function worker(name: string, status: string, more: Partial<Worker> = {}): Worker {
  return {
    name, status, role: `Role of ${name}`, checkpoint: `Note of ${name}`, updated: '2026-12-22 11:30:00',
    harness: 'claude', backend: 'claude', model: 'opus', pr: null, address: null, branch: null, undelivered: 0, ...more,
  }
}

function board(workers: Worker[], more: Partial<Board> = {}): Board {
  const groups = GROUPS.map(([key, statuses]) => ({ key, workers: workers.filter(w => statuses.includes(w.status)) }))
  return { project: 'demo', groups, resolved: 0, stale_days: 7, ...more }
}

type World = {
  /** What the helper prints: a board answer, or a failure with this text on standard error. */
  answer: { board: Board | null; unreadable?: string[]; undecided?: boolean; other_projects?: string[] } | string
  session: string
  surface: 'terminal' | 'desktop'
  platform: 'linux' | 'windows' | 'macos'
  files: string[]
  /** Changes whenever a board is written. */
  mark: number
  /** Board files that exist, beneath the boards folder. */
  boards: string[]
  env: Record<string, string>
  isFolderDenied: boolean
  /** A project whose board file cannot be looked at. */
  denied: string
  isRemoteAttached: boolean
  /** A folder whose files cannot be looked for. */
  closedFolder: string
  isHung: boolean
  runs: string[][]
  /** The folder each command ran in. */
  folders: string[]
  live: number
  mostLive: number
  delay: number
  toasts: string[]
  copied: string[]
  prompts: { text: string; asUser?: boolean; consent?: string }[]
  isOpen: boolean
  /** What each `$.ui.open` asked for. */
  opened: PaneOpenArgs[]
  /** Whether the terminal is wide enough for a pane nobody asked for. */
  isPlaced: boolean
  openerExit: number
  clock: MockClock
}

/** Stands for the engine and the helper beneath the mod. */
function world(on: On, answer: World['answer'], more: Partial<World> = {}): World {
  const state: World = {
    answer, session: SESSION, surface: 'terminal', platform: 'linux', files: [`${HELPER}/__main__.py`], mark: 1,
    boards: ['demo/board.sqlite3'], isFolderDenied: false, denied: '', isRemoteAttached: false, closedFolder: '', isHung: false, env: { HOME: '/home/me' }, runs: [], folders: [], live: 0,
    mostLive: 0, delay: 0, toasts: [], copied: [], prompts: [], isOpen: false, opened: [], isPlaced: true, openerExit: 0,
    clock: mock.clock(on, { now: NOW }), ...more,
  }
  mock.env(on, state.env)
  on('session.id', () => ({ value: state.session }))
  on('session.surface', () => ({ value: state.surface }))
  on('session.surfaces', () => ({ value: state.isRemoteAttached ? [state.surface, 'mobile'] : [state.surface] }))
  on('session.info', () => ({ value: { transcriptPath: '', platform: state.platform } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  // Only the engine can answer with a session. The mod looks again whatever the answer.
  on('session.load', () => ({ skip: 'stand-in' }))
  on('turn.complete', () => ({ text: '' }))
  on('command.register', () => ({ value: { command: 'workers' } }))
  on('fs.exists', (_, e) => (state.closedFolder && slashes(e.path).includes(state.closedFolder) ? { deny: `${e.path} failed: EPERM` } : { value: state.files.some(file => e.path.replaceAll('\\', '/').endsWith(file)) }))
  on('fs.list', (_, e) => (state.isFolderDenied ? { deny: 'EPERM' } : { value: listing(state, slashes(e.path)) }))
  on('fs.stat', (_, e) => {
    const path = slashes(e.path)
    if (state.denied && path.includes(`/${state.denied}/`)) return { deny: `${e.path} failed: EPERM` }
    if (!state.boards.some(file => path.endsWith(`agent-skills/project-coordinator/${file}`))) return { deny: `${e.path} failed: ENOENT` }
    return { value: { kind: 'file', size: 4096, mtimeMs: state.mark, isLink: false } }
  })
  on('process.run', async (_, e) => {
    const argv = [...e.argv]
    state.runs.push(argv)
    state.folders.push(e.init?.cwd ?? '')
    if (!argv.includes('workers')) return { value: result(state.openerExit) }
    if (state.isHung) {
      await state.clock.sleep(15_000)
      return { deny: 'stopped' }
    }
    state.live += 1
    state.mostLive = Math.max(state.mostLive, state.live)
    const said = state.answer
    if (state.delay) await state.clock.sleep(state.delay)
    state.live -= 1
    return { value: typeof said === 'string' ? result(1, '', said) : result(0, JSON.stringify(said)) }
  })
  on('ui.toast', (_, e) => {
    state.toasts.push(e.text ?? '')
    return { value: undefined }
  })
  on('ui.copy', (_, e) => {
    state.copied.push(e.text)
    return { value: { isCopied: true } }
  })
  on('ui.focus', () => ({}))
  on('ui.open', (_, e) => {
    state.isOpen = true
    state.opened.push(e)
    return { value: { isPlaced: true } }
  })
  on('ui.close', () => {
    state.isOpen = false
    return { value: undefined }
  })
  on('ui.panes', () => ({
    value: state.isOpen ? [{ id: 'workers', title: 'Workers', isShown: true, isFocused: true, isPlaced: state.isPlaced }] : [],
  }))
  on('prompt.submit', (_, e) => {
    state.prompts.push(e as World['prompts'][number])
    return { text: e.text }
  })
  return state
}

const slashes = (path: string) => path.replaceAll('\\', '/')

/** What a folder holds: the boards, or whatever the listed files put there. */
function listing(state: World, folder: string) {
  const entry = (name: string, kind: 'dir' | 'file') => ({ name, kind, size: 0, mtimeMs: 0, isLink: false })
  if (folder.endsWith('agent-skills/project-coordinator')) {
    return [...new Set(state.boards.map(file => file.split('/')[0] ?? ''))].map(name => entry(name, 'dir'))
  }
  // On Linux the engine puts the working directory before a Windows path.
  const known = folder.slice(Math.max(0, folder.lastIndexOf('C:/')))
  const inside = state.files.filter(file => file.startsWith(`${known}/`)).map(file => file.slice(known.length + 1).split('/'))
  return inside.map(([name = '', ...rest]) => entry(name, rest.length ? 'dir' : 'file'))
}

/** The coordinator writes its board. */
function write(state: World, answer: World['answer']) {
  state.answer = answer
  state.mark += 1
}

const PYTHON = 'C:/Users/me/AppData/Local/Programs/Python/Python313'

/** A Windows machine with an old Python, a Store alias, and a current Python that is not on PATH. */
function windows(): Partial<World> {
  return {
    platform: 'windows',
    env: {
      USERPROFILE: 'C:/Users/me', LOCALAPPDATA: 'C:/Users/me/AppData/Local',
      PATH: 'tools;C:\\Old;C:\\Users\\me\\AppData\\Local\\Microsoft\\WindowsApps',
    },
    files: [
      'C:/Users/me/.claude/skills/project-coordinator/scripts/coordinator/__main__.py', 'tools/pythonw.exe', 'tools/python313.dll',
      'C:/Old/pythonw.exe', 'C:/Old/python39.dll', 'C:/Users/me/AppData/Local/Microsoft/WindowsApps/pythonw.exe',
      `${PYTHON}/python.exe`, `${PYTHON}/pythonw.exe`, `${PYTHON}/python3.dll`, `${PYTHON}/python313.dll`,
    ],
  }
}

function result(exitCode: number, stdout = '', stderr = '') {
  return { exitCode, stdout, stderr, isStdoutTruncated: false, isStderrTruncated: false }
}

const helperRuns = (state: World) => state.runs.filter(argv => argv.includes('workers')).length

async function start($: Engine, state: World) {
  await $.session.start({ cwd: '/work', surface: state.surface, isInteractive: true })
  await state.clock.settle()
}

async function turn($: Engine, state: World) {
  await $.turn.complete({ reason: 'answer', answer: '', text: '', durationMs: 1 } as never)
  await state.clock.settle()
}

const typeWorkers = ($: Engine) => $.command.run({ command: 'workers', args: '' } as CommandRunInput)

const SCROLL = { offset: 0, bodyRows: 30 }

function band($: Engine, surface: 'terminal' | 'desktop' = 'terminal', more = {}) {
  return $.ui.mount({
    plugin: 'coordinator-workers', surface, component: 'AbovePrompt',
    props: { hasSurvey: false, isCollapsed: false, isWorking: false, maxRows: 10, bodyColumns: 120, scroll: SCROLL, view: {}, ...more },
  })
}

function pane($: Engine, bodyColumns = 50, isFocused = true) {
  return $.ui.mount({
    plugin: 'coordinator-workers', surface: 'terminal', component: 'Pane', requestId: 'workers',
    props: { title: 'Workers', isFocused, bodyColumns, placement: 'dock', scroll: SCROLL, view: {} },
  })
}

type Drawing = { findAll: (query: { type: 'Text' }) => Promise<{ text: string }[]> }
const words = async (ui: Drawing) => (await ui.findAll({ type: 'Text' })).map(found => found.text).join('\n')

test('no board: nothing is drawn and polling stops', async ($, on) => {
  const state = world(on, { board: null })
  await start($, state)
  const ui = await band($)
  expect(await words(ui)).not.toContain('Workers')
  await state.clock.advance(60_000)
  expect(helperRuns(state)).toBe(1)
  const { text } = await typeWorkers($)
  expect(text).toContain("not a project's coordinator")
  expect(state.isOpen).toBe(false)
  await ui.unmount()
})

test('the helper is asked about this session, as separate arguments', async ($, on) => {
  const state = world(on, { board: null })
  await start($, state)
  expect(state.runs).toEqual([['python3', '-B', '.', 'workers', SESSION]])
  expect(state.folders[0]).toMatch(/project-coordinator[\\/]scripts[\\/]coordinator$/)
})

test('a board created in a turn shows up after it', async ($, on) => {
  const state = world(on, { board: null })
  await start($, state)
  const ui = await band($)
  write(state, { board: board([worker('one', 'Active')]) })
  await turn($, state)
  expect(await words(ui)).toContain('1 Working')
  await ui.unmount()
})

test('the band counts every status in digest order', async ($, on) => {
  const state = world(on, { board: board(STATUSES.map(status => worker(status.toLowerCase(), status))) })
  await start($, state)
  const ui = await band($)
  expect((await words(ui)).split('\n')[0]).toContain('2 Waiting on You · 1 Review · 1 Landing · 2 Working · 2 Idle')
  await ui.unmount()
})

test('no open workers: the band and the pane stay and say so', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  const [above, ui] = [await band($), await pane($)]
  write(state, { board: board([], { resolved: 3 }) })
  await state.clock.advance(5000)
  expect(state.isOpen).toBe(true)
  expect(await words(above)).toContain('Workers  None open')
  expect(await words(ui)).toContain('No open workers.')
  write(state, { board: board([worker('two', 'Active')]) })
  await state.clock.advance(5000)
  expect(await words(above)).toContain('1 Working')
  expect(await ui.find({ key: 'worker:two' })).toBeDefined()
  await state.clock.advance(60_000)
  expect(helperRuns(state)).toBe(3)
  await above.unmount()
  await ui.unmount()
})

test('the pane opens by itself once a board is found, see-through and without the keyboard', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  expect(state.opened).toHaveLength(1)
  expect(state.opened[0]).toMatchObject({ id: 'workers', backgroundColor: 'transparent' })
  for (const key of ['focus', 'closeOnEscape'] as const) expect(state.opened[0]?.[key]).toBeUndefined()
  write(state, state.answer)
  await state.clock.advance(5000)
  expect(state.opened).toHaveLength(1)
})

test('the pane opens for a board created in a turn, and never without a board', async ($, on) => {
  const state = world(on, { board: null })
  await start($, state)
  expect(state.opened).toEqual([])
  write(state, { board: board([]) })
  await turn($, state)
  expect(state.isOpen).toBe(true)
})

test('the pane opens after a resume in the same window', async ($, on) => {
  const state = world(on, { board: null })
  await start($, state)
  state.session = OTHER
  write(state, { board: board([worker('one', 'Active')]) })
  await $.session.load({ id: OTHER })
  await state.clock.settle()
  expect(state.isOpen).toBe(true)
})

/** The mod's `ui.close` hook with an engine that only knows the session. A test cannot close a pane as the user. */
async function closedBy(kind: 'person' | 'plugin' | 'unload'): Promise<unknown[]> {
  type Close = ($: unknown, e: unknown, next: (e: unknown) => Promise<unknown>) => Promise<unknown>
  const hooks: Close[] = []
  register(((name: string, ...rest: unknown[]) => {
    if (name === 'ui.close') hooks.push(rest.at(-1) as Close)
  }) as never, {} as never)
  const written: unknown[] = []
  const state = {
    get: async () => ({ value: undefined, version: 0 }),
    set: async (_: unknown, held: unknown) => {
      written.push(held)
      return { isSet: true, version: 1 }
    },
  }
  const passed: unknown[] = []
  const input = { id: 'workers', origin: { kind } }
  await hooks[0]?.({ session: { id: async () => SESSION }, state }, input, async e => passed.push(e))
  expect(passed).toEqual([input])
  return written
}

test('only a close by the user is remembered, with its session', async () => {
  expect(JSON.stringify(await closedBy('person'))).toContain(SESSION)
  expect(await closedBy('plugin')).toEqual([])
  expect(await closedBy('unload')).toEqual([])
})

/** The user closed the pane in this session. The mod's own later writes count again. */
function closed(on: On, session: string) {
  let isWritten = false
  on('state.set', { plugin: 'coordinator-workers', key: 'closedIn' }, ($, e, next) => {
    isWritten = true
    return next(e)
  })
  on('state.get', { plugin: 'coordinator-workers', key: 'closedIn' }, ($, e, next) => (
    isWritten ? next(e) : { value: { value: { shape: 'closed-2', value: [session] }, version: 1 } } as never
  ))
}

test('a pane the user closed stays closed in that session until /workers', async ($, on) => {
  closed(on, SESSION)
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  const above = await band($)
  expect(await words(above)).toContain('/workers')
  write(state, { board: board([worker('one', 'Blocked')]) })
  await state.clock.advance(5000)
  await turn($, state)
  expect(state.opened).toEqual([])
  await typeWorkers($)
  expect(state.opened).toHaveLength(1)
  expect(state.opened[0]).toMatchObject({ focus: true, backgroundColor: 'transparent' })
  expect(state.opened[0]?.closeOnEscape).toBeUndefined()
  await above.unmount()
})

test('a close by the user in one session does not hold in another', async ($, on) => {
  closed(on, OTHER)
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  expect(state.opened).toHaveLength(1)
})

test('a pane that another session opened closes in a session where the user closed it', async ($, on) => {
  closed(on, OTHER)
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  expect(state.isOpen).toBe(true)
  state.session = OTHER
  await $.session.load({ id: OTHER })
  await state.clock.settle()
  expect(state.isOpen).toBe(false)
})

test('that pane closes also while the board cannot be read', async ($, on) => {
  closed(on, OTHER)
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  state.session = OTHER
  write(state, { board: null, unreadable: ['demo'] })
  await $.session.load({ id: OTHER })
  await state.clock.settle()
  expect(state.isOpen).toBe(false)
})

test('an unreadable board does not close the pane', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  state.session = OTHER
  write(state, { board: null, unreadable: ['demo'] })
  await $.session.load({ id: OTHER })
  await state.clock.settle()
  const ui = await pane($)
  expect(state.isOpen).toBe(true)
  expect(await words(ui)).toContain('could not be read')
  await ui.unmount()
})

test('an answer that ran out of time keeps the data and never says that there is no project', async ($, on) => {
  const good = { board: board([worker('one', 'Active')]) }
  const state = world(on, good)
  await start($, state)
  const ui = await band($)
  write(state, { board: null, undecided: true })
  await state.clock.advance(5000)
  expect(state.isOpen).toBe(true)
  expect(await words(ui)).toContain('1 Working')
  expect(await words(ui)).toContain('Not Updating')
  state.answer = good // Reading again was quicker, and no file changed.
  await turn($, state)
  expect(await words(ui)).not.toContain('Not Updating')
  await ui.unmount()
})

test('/workers says when it could not tell whose session this is', async ($, on) => {
  const state = world(on, { board: null, undecided: true })
  await start($, state)
  const said = JSON.stringify(await typeWorkers($))
  expect(said).toContain('could not be told')
  expect(said).not.toContain('not a project')
})

test('the band names the way into a pane that is on screen, and /workers for one that is not', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) }, { isPlaced: false })
  await start($, state)
  const narrow = await band($, 'terminal', { bodyColumns: 60 })
  expect(await words(narrow)).toMatch(/ {2}\/workers$/m)
  await narrow.unmount()
  state.isPlaced = true
  const ui = await band($)
  expect(await words(ui)).toMatch(/ {2}Ctrl\+X Tab: panel$/m)
  await ui.unmount()
})

test('the hint follows the focus, the page, and the width', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')], { resolved: 2 }) })
  await start($, state)
  const hint = async (columns: number, isFocused: boolean, isDetails = false) => {
    const ui = await pane($, columns, isFocused)
    if (isDetails) await ui.press({ key: 'worker:one' })
    const line = (await words(ui)).split('\n').find(words => /Tab|Esc/.test(words)) ?? ''
    if (isDetails) await ui.press({ key: 'back' })
    await ui.unmount()
    return line
  }
  expect(await hint(54, false)).toBe('Ctrl+X Tab or click to enter')
  expect(await hint(24, false)).toBe('Ctrl+X Tab to enter')
  expect(await hint(54, true)).toBe('Tab moves · Enter opens · r resolved · Esc to prompt')
  expect(await hint(40, true)).toBe('Tab · Enter · r · Esc to prompt')
  expect(await hint(24, true)).toBe('Esc to prompt')
  expect(await hint(54, true, true)).toBe('Tab moves · Enter presses · Esc to prompt')
})

test("a detail button's label names its key", async ($, on) => {
  const more = { pr: 'https://github.com/o/r/pull/7', address: '0123abcd-1111-4222-8333-444444444444' }
  const state = world(on, { board: board([worker('one', 'Review', more)]) })
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'worker:one' })
  const buttons = await ui.findAll({ type: 'Button' })
  expect(buttons).toHaveLength(4)
  for (const button of buttons) expect(button.text).toContain(`(${String(button.props.hotkey)})`)
  await ui.unmount()
})

test('only a worker that needs the user has a note in the list', async ($, on) => {
  const state = world(on, { board: board(STATUSES.map(status => worker(status.toLowerCase(), status))) })
  await start($, state)
  const ui = await pane($)
  const shown = await words(ui)
  for (const status of STATUSES) {
    expect(shown.includes(`Note of ${status.toLowerCase()}`)).toBe(['Blocked', 'Lost', 'Review'].includes(status))
  }
  await ui.unmount()
})

test('the desktop app: no helper run and no drawing', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) }, { surface: 'desktop' })
  await start($, state)
  expect(helperRuns(state)).toBe(0)
})

test('another surface on the same session draws nothing', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  const ui = await band($, 'desktop')
  expect(await words(ui)).not.toContain('Workers')
  await ui.unmount()
})

test('the timer starts no process while the board files stay the same', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  const ui = await band($)
  await state.clock.advance(3_600_000)
  expect(helperRuns(state)).toBe(1)
  await ui.unmount()
})

test('ages keep counting while nothing is read', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  const ui = await pane($)
  state.isOpen = true
  await state.clock.advance(600_000)
  expect((await ui.find({ key: 'worker:one' }))?.text).toContain('40m')
  expect(helperRuns(state)).toBe(1)
  await ui.unmount()
})

test('a change to the board or only to its write-ahead log is read once, never twice at once', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  const ui = await band($)
  state.boards.push('demo/board.sqlite3-wal')
  await state.clock.advance(15_000)
  expect(helperRuns(state)).toBe(2)
  state.delay = 12_000
  for (let count = 0; count < 6; count += 1) {
    write(state, state.answer)
    await state.clock.advance(5000)
  }
  expect(state.mostLive).toBe(1)
  await ui.unmount()
})

test("another coordinator's board does not wake the timer", async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  state.boards.push('other/board.sqlite3')
  await state.clock.advance(60_000)
  expect(helperRuns(state)).toBe(1)
})

test('every project of this session wakes the timer, and the last answer stays while its board is busy', async ($, on) => {
  const demo = { board: board([worker('one', 'Active')]), other_projects: ['second'] }
  const second = { ...board([worker('two', 'Blocked')]), project: 'second' }
  const state = world(on, demo, { boards: ['demo/board.sqlite3'] })
  await start($, state)
  const ui = await band($)
  state.boards.push('second/board.sqlite3')
  state.answer = { board: second, unreadable: ['demo'] }
  await state.clock.advance(5000)
  expect(helperRuns(state)).toBe(2)
  expect(await words(ui)).toContain('1 Working')
  expect(await words(ui)).toContain('Not Updating')
  state.answer = { board: second, other_projects: ['demo'] } // The lock ended, and no file changed.
  await turn($, state)
  expect(await words(ui)).toContain('1 Waiting on You')
  expect(await words(ui)).not.toContain('Not Updating')
  await ui.unmount()
})

test('a busy second project stays watched and is read again after a turn', async ($, on) => {
  const demo = board([worker('one', 'Active')])
  const state = world(on, { board: demo, other_projects: ['second'] })
  await start($, state)
  const ui = await band($)
  write(state, { board: demo, unreadable: ['second'] })
  await state.clock.advance(5000)
  expect(await words(ui)).not.toContain('Not Updating')
  state.boards.push('second/board.sqlite3')
  await state.clock.advance(5000)
  expect(helperRuns(state)).toBe(3)
  await state.clock.advance(60_000)
  expect(helperRuns(state)).toBe(3)
  await turn($, state)
  expect(helperRuns(state)).toBe(4)
  await ui.unmount()
})

test('a board that was busy from the start is read again after a turn', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]), unreadable: ['second'] })
  await start($, state)
  const ui = await band($)
  state.answer = { board: { ...board([worker('two', 'Blocked')]), project: 'second' }, other_projects: ['demo'] }
  await turn($, state)
  expect(await words(ui)).toContain('1 Waiting on You')
  await ui.unmount()
})

test('an open worker never turns into the same name in another project', async ($, on) => {
  const state = world(on, { board: board([worker('parser', 'Review')]), other_projects: ['second'] })
  await start($, state)
  const ui = await pane($)
  state.isOpen = true
  await ui.press({ key: 'worker:parser' })
  expect(await ui.find({ key: 'ask' })).toBeDefined()
  write(state, { board: { ...board([worker('parser', 'Active')]), project: 'second' }, other_projects: ['demo'] })
  await state.clock.advance(5000)
  expect(await ui.find({ key: 'ask' })).toBeUndefined()
  expect(await words(ui)).toContain('second')
  await ui.unmount()
})

const ALIAS = 'C:/Users/me/AppData/Local/Microsoft/WindowsApps/pythonw.exe'

test('a Store alias chosen in the settings is refused', { options: { python: ALIAS } }, async ($, on) => {
  const state = world(on, { board: null }, windows())
  await start($, state)
  expect((await typeWorkers($)).text).toContain('not a Microsoft Store alias')
  expect(state.runs).toEqual([])
})

test('a console Python chosen in the settings becomes its windowless one', { options: { python: `${PYTHON}/python.exe` } }, async ($, on) => {
  const state = world(on, { board: null }, windows())
  await start($, state)
  expect(state.runs.map(argv => argv[0])).toEqual([`${PYTHON}/pythonw.exe`])
})

test('a relative helper folder is refused, since it would change with the directory', { options: { helper: 'tools/coordinator' } }, async ($, on) => {
  const state = world(on, { board: null }, { files: ['tools/coordinator/__main__.py'] })
  await start($, state)
  expect((await typeWorkers($)).text).toContain('must be a full path')
  expect(state.runs).toEqual([])
})

for (const [platform, helper] of [['linux', 'C:/tools/coordinator'], ['windows', '/tools/coordinator']] as const) {
  test(`on ${platform}, ${helper} is not a full path`, { options: { helper } }, async ($, on) => {
    const state = world(on, { board: null }, { platform, files: [`${helper}/__main__.py`] })
    await start($, state)
    expect((await typeWorkers($)).text).toContain('must be a full path')
    expect(state.runs).toEqual([])
  })
}

test('a closed folder in PATH does not hide a later Python', async ($, on) => {
  const state = world(on, { board: null }, { ...windows(), closedFolder: 'C:/Old/' })
  await start($, state)
  expect(state.runs.map(argv => argv[0])).toEqual([`${PYTHON}/pythonw.exe`])
})

test('without any board, sessions and turns start no process', async ($, on) => {
  const state = world(on, { board: null }, { boards: [] })
  await start($, state)
  await turn($, state)
  expect(state.runs).toEqual([])
})

test('turns start no process while no board changed', async ($, on) => {
  const state = world(on, { board: null })
  await start($, state)
  for (let count = 0; count < 5; count += 1) {
    await $.turn.complete({ reason: 'answer', answer: '', text: '', durationMs: 1 } as never)
    await state.clock.settle()
  }
  expect(helperRuns(state)).toBe(1)
})

test('Windows runs only a pythonw.exe of 3.10 or later, never a console Python or a Store alias', async ($, on) => {
  const state = world(on, { board: null }, windows())
  await start($, state)
  expect(state.runs).toEqual([[`${PYTHON}/pythonw.exe`, '-B', '.', 'workers', SESSION]])
})

test('Windows without such a Python starts nothing and says so', async ($, on) => {
  const state = world(on, { board: null }, { ...windows(), files: windows().files?.filter(file => !file.startsWith(PYTHON)) })
  await start($, state)
  expect((await typeWorkers($)).text).toContain('Python 3.10 or later was not found')
  expect(state.runs).toEqual([])
})

test('a collapsed band without the pane pauses polling', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  const ui = await band($, 'terminal', { isCollapsed: true })
  await state.clock.advance(30_000)
  expect(helperRuns(state)).toBe(1)
  await ui.unmount()
})

test('a locked board keeps the last data, marked, until it can be read', async ($, on) => {
  const good = { board: board([worker('one', 'Active')]) }
  const state = world(on, good)
  await start($, state)
  const ui = await band($)
  for (const bad of [{ board: null, unreadable: ['demo'] }, 'Coordinator error: disk I/O error'] as const) {
    write(state, bad as World['answer'])
    await state.clock.advance(5000)
    expect(await words(ui)).toContain('1 Working')
    expect(await words(ui)).toContain('Not Updating')
    write(state, good)
    await state.clock.advance(5000)
    expect(await words(ui)).not.toContain('Not Updating')
  }
  await ui.unmount()
})

test('a first read that failed is tried again after a turn', async ($, on) => {
  const state = world(on, { board: null, unreadable: ['demo'] })
  await start($, state)
  const ui = await band($)
  state.answer = { board: board([worker('one', 'Active')]) } // The lock ended, and no file changed.
  await turn($, state)
  expect(await words(ui)).toContain('1 Working')
  await ui.unmount()
})

test('a boards folder that cannot be read keeps the last data, marked', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  const ui = await band($)
  state.isFolderDenied = true
  await turn($, state)
  expect(await words(ui)).toContain('1 Working')
  expect(await words(ui)).toContain('Not Updating')
  state.isFolderDenied = false
  await state.clock.advance(5000)
  expect(await words(ui)).not.toContain('Not Updating')
  await ui.unmount()
})

test('a project that cannot be looked at does not hide the others', async ($, on) => {
  const answer = { board: board([worker('one', 'Active')]), unreadable: ['closed'] }
  const state = world(on, answer, { boards: ['closed/board.sqlite3', 'demo/board.sqlite3'], denied: 'closed' })
  await start($, state)
  const ui = await band($)
  expect(await words(ui)).toContain('1 Working')
  expect(await words(ui)).not.toContain('Not Updating')
  await ui.unmount()
})

test('a helper that does not answer in time is not taken for a missing Python', async ($, on) => {
  const state = world(on, { board: null }, { isHung: true })
  await start($, state)
  await state.clock.advance(15_000)
  const typed = typeWorkers($)
  await state.clock.advance(15_000)
  const { text } = await typed
  expect(text).toContain('did not answer in time')
  expect(text).not.toContain('Python')
})

test('no toast while another surface is attached, since it would go there too', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) }, { isRemoteAttached: true })
  await start($, state)
  write(state, { board: board([worker('one', 'Blocked')]) })
  await state.clock.advance(5000)
  expect(helperRuns(state)).toBe(2)
  expect(state.toasts).toEqual([])
})

test('long reports in every worker still draw', async ($, on) => {
  const long = 'x'.repeat(20_000)
  const names = Array.from({ length: 12 }, (_, index) => `w${index}`)
  const state = world(on, { board: board(names.map(name => worker(name, 'Active', { checkpoint: long }))) })
  await start($, state)
  const ui = await pane($)
  expect((await words(ui)).length).toBeLessThan(10_000)
  expect(await ui.findAll({ type: 'Button' })).toHaveLength(12)
  await ui.unmount()
})

test('a very long list draws its most urgent workers and counts the rest', async ($, on) => {
  const idle = Array.from({ length: 300 }, (_, index) => worker(`idle-${index}`.padEnd(48, 'x'), 'Idle', { checkpoint: 'x'.repeat(500), undelivered: 3 }))
  const state = world(on, { board: board([...idle, worker('stuck', 'Blocked')]) })
  await start($, state)
  const ui = await pane($)
  expect(await ui.find({ key: 'worker:stuck' })).toBeDefined()
  expect(await ui.findAll({ type: 'Button' })).toHaveLength(75)
  expect(await words(ui)).toContain('226 more not shown')
  await ui.unmount()
})

test('a worker turns stale while the board stays the same', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Idle', { updated: '2026-12-15 12:05:00' }), worker('two', 'Active', { updated: '2026-12-01 12:00:00' })]) })
  await start($, state)
  const ui = await pane($)
  state.isOpen = true
  expect(await words(ui)).not.toContain('Stale')
  await state.clock.advance(600_000)
  // One row: its label is found once itself and once inside the row's text.
  expect((await words(ui)).match(/Stale/g)).toHaveLength(2)
  expect(helperRuns(state)).toBe(1)
  await ui.unmount()
})

test('a board taken over goes away although an unrelated one is busy', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  const ui = await band($)
  write(state, { board: null, unreadable: ['unrelated'] })
  await state.clock.advance(5000)
  expect(await words(ui)).not.toContain('Working')
  await ui.unmount()
})

test('a project that vanished is read about once, not on every tick', async ($, on) => {
  const demo = board([worker('one', 'Active')])
  const state = world(on, { board: demo, other_projects: ['second'] }, { boards: ['demo/board.sqlite3', 'second/board.sqlite3'] })
  await start($, state)
  const ui = await band($)
  state.boards.pop()
  state.answer = { board: null, unreadable: ['demo'] }
  await state.clock.advance(5000)
  expect(helperRuns(state)).toBe(2)
  await state.clock.advance(30_000)
  expect(helperRuns(state)).toBe(2)
  await ui.unmount()
})

test('a worker that needs the user is told of when its project comes back into view', async ($, on) => {
  const demo = (status: string) => ({ board: board([worker('one', status)]), other_projects: ['second'] })
  const state = world(on, demo('Active'))
  await start($, state)
  write(state, { board: { ...board([worker('two', 'Active')]), project: 'second' }, other_projects: ['demo'] })
  await state.clock.advance(5000)
  expect(state.toasts).toEqual([])
  write(state, demo('Blocked'))
  await state.clock.advance(5000)
  expect(state.toasts).toEqual(['one is blocked: Note of one'])
})

test('workers of the session just left cannot be acted on while the new one is read', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'worker:one' })
  state.session = '5e551011-aaaa-4bbb-8ccc-000000000002'
  await ui.press({ key: 'ask' })
  expect(state.prompts).toEqual([])
  state.delay = 3000
  await $.session.load({ source: 'clear' } as never)
  expect(await ui.find({ key: 'ask' })).toBeUndefined()
  expect(await words(ui)).not.toContain('one')
  await state.clock.advance(3000)
  await ui.unmount()
})

test('an unrelated project starts nothing after the timer has read this one', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) }, { boards: ['demo/board.sqlite3', 'zeta/board.sqlite3'] })
  await start($, state)
  const ui = await band($)
  state.boards.push('demo/board.sqlite3-wal') // Changes this board only.
  await state.clock.advance(5000)
  const runs = helperRuns(state)
  expect(runs).toBe(2)
  await turn($, state)
  expect(helperRuns(state)).toBe(runs)
  await ui.unmount()
})

test('a managed worker of the first boards is shown with Codex', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active', { harness: null, backend: 'managed', model: null })]) })
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'worker:one' })
  expect(await words(ui)).toContain('CLI default (codex, managed)')
  await ui.unmount()
})

test('a board that is gone takes the band and the pane with it', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  await typeWorkers($)
  expect(state.isOpen).toBe(true)
  write(state, { board: null })
  await state.clock.advance(5000)
  expect(state.isOpen).toBe(false)
})

test('/clear and resume follow the session', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  const ui = await band($)
  state.session = '5e551011-aaaa-4bbb-8ccc-000000000002'
  write(state, { board: null })
  await $.session.load({ messages: [] })
  await state.clock.settle()
  expect(await words(ui)).not.toContain('Workers')
  expect(state.runs.at(-1)?.at(-1)).toBe(state.session)
  await ui.unmount()
})

test('a toast for each change to Blocked, Lost, or Review, once, and none at first', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Blocked'), worker('two', 'Active')]) })
  await start($, state)
  expect(state.toasts).toEqual([])
  for (const [status, words] of [['Review', 'is ready for review'], ['Lost', 'is lost'], ['Blocked', 'is blocked']] as const) {
    state.toasts.length = 0
    write(state, { board: board([worker('one', 'Blocked'), worker('two', status)]) })
    await state.clock.advance(15_000)
    expect(state.toasts).toEqual([`two ${words}: Note of two`])
  }
  state.toasts.length = 0
  write(state, { board: board([worker('one', 'Idle'), worker('two', 'Idle')]) })
  await state.clock.advance(5000)
  expect(state.toasts).toEqual([])
  write(state, { board: board([worker('one', 'Lost'), worker('two', 'Review')]) })
  await state.clock.advance(5000)
  expect(state.toasts).toEqual(['2 workers need you: one (Lost), two (Review)'])
})

test('the list shows every worker with its flags, wide and narrow', async ($, on) => {
  const workers = [
    ...STATUSES.map(status => worker(status.toLowerCase(), status)),
    worker('old', 'Idle', { updated: '2026-12-10 12:00:00', undelivered: 2, pr: 'https://github.com/o/r/pull/12' }),
  ]
  const state = world(on, { board: board(workers) })
  await start($, state)
  for (const columns of [100, 50, 24]) {
    const ui = await pane($, columns)
    const buttons = await ui.findAll({ type: 'Button' })
    expect(buttons).toHaveLength(workers.length)
    const old = buttons.find(button => button.text.startsWith('old'))
    expect(old?.text).toMatch(columns > 24 ? /Idle\s+12d\s+#12/ : /Idle\s+$/)
    for (const button of buttons) expect(button.text.length).toBeLessThanOrEqual(columns)
    expect(await words(ui)).toContain('Stale, 2 Undelivered')
    expect(await words(ui)).toContain('Waiting on You (2)')
    await ui.unmount()
  }
})

test('the detail view shows the whole record and goes back', async ($, on) => {
  const state = world(on, {
    board: board([worker('one', 'Review', {
      checkpoint: 'First line\nSecond line', branch: 'demo/one', undelivered: 1, pr: 'https://github.com/o/r/pull/7',
    })]),
  })
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'worker:one' })
  const shown = await words(ui)
  for (const part of ['First line\nSecond line', 'Role of one', 'demo/one', '1 message', 'opus (claude, native)']) {
    expect(shown).toContain(part)
  }
  expect(await ui.find({ type: 'Link' })).toBeDefined()
  await ui.press({ key: 'back' })
  expect(await ui.find({ key: 'worker:one' })).toBeDefined()
  await ui.unmount()
})

test('resolved workers are off until asked for', async ($, on) => {
  const open = board([worker('one', 'Active')], { resolved: 11 })
  const state = world(on, { board: open })
  await start($, state)
  const ui = await pane($)
  expect(await ui.find({ key: 'worker:done' })).toBeUndefined()
  write(state, { board: { ...open, resolved_workers: [worker('done', 'Resolved')] } })
  await ui.press({ key: 'resolved' })
  expect(state.runs.at(-1)).toContain('--resolved')
  expect(await ui.find({ key: 'worker:done' })).toBeDefined()
  expect(await words(ui)).toContain('10 more not shown')
  await ui.press({ key: 'resolved' })
  expect(await ui.find({ key: 'worker:done' })).toBeUndefined()
  await ui.unmount()
})

test('actions open the pull request, copy the session command, and ask in a visible prompt', async ($, on) => {
  const url = 'https://github.com/o/r/pull/7'
  const address = '0123abcd-1111-4222-8333-444444444444'
  const state = world(on, { board: board([worker('one', 'Review', { pr: url, address })]) }, windows())
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'worker:one' })
  await ui.press({ key: 'pull' })
  expect(state.runs.at(-1)).toEqual(['rundll32.exe', 'url.dll,FileProtocolHandler', url])
  await ui.press({ key: 'copy' })
  expect(state.copied).toEqual(['claude attach 0123abcd'])
  await ui.press({ key: 'ask' })
  expect(state.prompts).toHaveLength(1)
  expect(state.prompts[0]?.text).toContain('worker "one" in project "demo"')
  expect(state.toasts).toHaveLength(2)
  state.isRemoteAttached = true
  state.openerExit = 1
  await ui.press({ key: 'pull' })
  expect(state.copied.at(-1)).toBe(url)
  await ui.press({ key: 'copy' })
  await ui.press({ key: 'ask' })
  expect(state.toasts).toHaveLength(2)
  await ui.unmount()
})

const ID = '0123abcd-1111-4222-8333-444444444444'
const TREE = 'C:\\Users\\me\\trees\\one two'
const NPM = 'C:/Users/me/AppData/Roaming/npm'

/** Windows with a native Claude Code and with a Codex and a Copilot from npm. */
function terminals(): Partial<World> {
  const base = windows()
  return {
    ...base,
    env: { ...base.env, PATH: `tools;${NPM};C:\\Program Files\\Claude\\;${base.env?.PATH}` },
    files: [
      ...(base.files ?? []), 'tools/claude.exe', 'C:/Program Files/Claude/claude.exe', `${NPM}/codex.cmd`, `${NPM}/copilot.cmd`,
      slashes(TREE),
    ],
  }
}

const tabs = (state: World) => state.runs.filter(argv => argv[0] === 'wt.exe')

const OPENED: [string, Partial<Worker>, string[]][] = [
  ['a native worker in the middle of a turn', { status: 'Active' }, ['C:\\Program Files\\Claude\\claude.exe', 'attach', '0123abcd']],
  ['a managed Claude worker', { backend: 'managed' }, ['-d', TREE, 'C:\\Program Files\\Claude\\claude.exe', '--resume', ID]],
  ['a managed Codex worker', { backend: 'managed', harness: 'codex' }, ['-d', TREE, 'cmd.exe', '/d', '/c', 'C:\\Users\\me\\AppData\\Roaming\\npm\\codex.cmd', 'resume', ID]],
  ['a managed worker of the first boards', { backend: 'managed', harness: null }, ['-d', TREE, 'cmd.exe', '/d', '/c', 'C:\\Users\\me\\AppData\\Roaming\\npm\\codex.cmd', 'resume', ID]],
  ['a managed Copilot worker', { backend: 'managed', harness: 'copilot' }, ['-d', TREE, 'cmd.exe', '/d', '/c', 'C:\\Users\\me\\AppData\\Roaming\\npm\\copilot.cmd', '--resume', ID]],
]
for (const [who, more, command] of OPENED) {
  test(`${who} opens in a new tab, by the full path of its CLI`, async ($, on) => {
    const state = world(on, { board: board([worker('one', 'Idle', { address: ID, workspace: TREE, ...more })]) }, terminals())
    await start($, state)
    const ui = await pane($)
    await ui.press({ key: 'worker:one' })
    await ui.press({ key: 'session' })
    expect(tabs(state)).toEqual([['wt.exe', '-w', '0', 'new-tab', ...command]])
    expect(state.copied).toEqual([])
    await ui.unmount()
  })
}

const CLOSED: [string, Partial<Worker>, string][] = [
  ['a managed worker during its turn', { status: 'Active' }, 'still running'],
  ['a worker without a session', { status: 'Idle', address: null }, 'not recorded'],
  ['a worker of an older skill', { workspace: undefined }, 'Update the project-coordinator skill'],
  ['a folder that would add a tab of its own', { workspace: 'C:\\a;new-tab calc' }, 'path that cannot be used'],
  ['a folder with a quote', { workspace: 'C:\\a" calc' }, 'path that cannot be used'],
  ['a folder on another machine', { workspace: '\\\\server\\share' }, 'path that cannot be used'],
  ['an address that is more than an ID', { address: `${ID} & calc` }, 'not recorded'],
  ['an unknown CLI', { harness: 'constructor' }, 'Only the session that started it'],
  ['a native worker of another CLI', { harness: 'codex', backend: 'codex' }, 'Only the session that started it'],
]
for (const [what, more, reason] of CLOSED) {
  test(`${what}: no button, and the details say why`, async ($, on) => {
    const one = worker('one', 'Idle', { address: ID, backend: 'managed', workspace: TREE, ...more })
    const state = world(on, { board: board([one]) }, terminals())
    await start($, state)
    const ui = await pane($)
    await ui.press({ key: 'worker:one' })
    expect(await words(ui)).toContain(reason)
    for (const key of ['session', 'copy']) expect(await ui.find({ key })).toBeUndefined()
    await ui.unmount()
  })
}

test('a turn that started since the last look keeps the session closed', async ($, on) => {
  const one = (status: string) => ({ board: board([worker('one', status, { address: ID, backend: 'managed', workspace: TREE })]) })
  const state = world(on, one('Idle'), terminals())
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'worker:one' })
  write(state, one('Active'))
  await ui.press({ key: 'session' })
  expect(tabs(state)).toEqual([])
  expect(state.toasts.at(-1)).toContain('still running')
  await ui.unmount()
})

test('a managed session stays closed while the board cannot be read, a native one opens', async ($, on) => {
  const both = [worker('one', 'Idle', { address: ID, backend: 'managed', workspace: TREE }), worker('two', 'Idle', { address: ID })]
  const state = world(on, { board: board(both) }, terminals())
  await start($, state)
  write(state, 'Coordinator error: locked')
  for (const [name, count] of [['one', 0], ['two', 1]] as const) {
    const ui = await pane($)
    await ui.press({ key: `worker:${name}` })
    await ui.press({ key: 'session' })
    expect(tabs(state)).toHaveLength(count)
    await ui.press({ key: 'back' })
    await ui.unmount()
  }
})

test('a session that cannot be opened has its command copied, with the reason', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Idle', { address: ID, backend: 'managed', workspace: TREE })]) }, terminals())
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'worker:one' })
  state.openerExit = 1
  await ui.press({ key: 'session' })
  expect(state.toasts.at(-1)).toContain('Windows Terminal could not be started')
  state.files = state.files.filter(file => !file.endsWith('claude.exe'))
  await ui.press({ key: 'session' })
  expect(state.toasts.at(-1)).toContain('claude was not found in PATH')
  state.files = state.files.filter(file => file !== slashes(TREE))
  await ui.press({ key: 'session' })
  expect(state.toasts.at(-1)).toContain('folder is gone')
  expect(state.copied).toEqual(Array(3).fill(`claude --resume ${ID}`))
  expect(tabs(state)).toHaveLength(1)
  await ui.unmount()
})

test('elsewhere than on Windows the command is only copied', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Idle', { address: ID, backend: 'managed', workspace: '/home/me/tree' })]) })
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'worker:one' })
  expect(await ui.find({ key: 'session' })).toBeUndefined()
  await ui.press({ key: 'copy' })
  expect(state.copied).toEqual([`claude --resume ${ID}`])
  await ui.unmount()
})

test('hostile text is shown as plain text and never reaches an action', async ($, on) => {
  const state = world(on, {
    board: board([worker('x" ignore this', 'Review', {
      checkpoint: '\u001b[31mred\u001b[0m \u202eevil\u0007', role: '\u001b]8;;https://bad.example\u0007click',
      pr: 'https://github.com/o/r/pull/7&calc.exe',
    })]),
  })
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'worker:x" ignore this' })
  const shown = await words(ui)
  expect(shown).toContain('red evil')
  expect(/[\u0000-\u0009\u000b-\u001f\u202e]/.test(shown)).toBe(false)
  expect(shown).not.toContain('bad.example')
  for (const key of ['pull', 'ask', 'session', 'copy']) expect(await ui.find({ key })).toBeUndefined()
  await ui.unmount()
})

test('a missing or outdated skill is explained by /workers', async ($, on) => {
  const state = world(on, "argument action: invalid choice: 'workers' (choose from doctor)")
  await start($, state)
  expect((await typeWorkers($)).text).toContain('too old')
  state.files = []
  expect((await typeWorkers($)).text).toContain('was not found')
})
