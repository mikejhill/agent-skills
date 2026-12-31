import { expect, mock, test } from 'claude-code/testing'
import type { Engine, MockClock } from 'claude-code/testing'
import type { CommandRunInput, On, PaneOpenArgs } from 'claude-code'

import { contextLines, leadMs } from '../hooks/compact'
import { amount, dollars, price } from '../hooks/costs'
import { keyIn } from '../hooks/keys'
import { register } from '../hooks/register'
import { fit } from '../hooks/search'
import type { Board, Finding, Worker } from '../types'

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
    harness: 'claude', backend: 'claude', model: 'opus', pr: null, address: null, branch: null, undelivered: 0, revision: 3, ...more,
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
  surface: 'terminal' | 'desktop' | 'vscode' | null
  platform: 'linux' | 'windows' | 'macos'
  files: string[]
  /** Session files by full path. */
  texts: Record<string, string>
  onRead?: (path: string) => void
  /** The folder of the coordinator's session. */
  cwd: string
  /** What was read of them. */
  reads: { path: string; offset: number; length: number }[]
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
  /** What happens while a toast goes out. */
  onToast?: () => Promise<void>
  /** What happens while the mod asks for the session. */
  onSession?: () => Promise<void>
  copied: string[]
  copiedOn: (string | undefined)[]
  /** Apps attached after the first. */
  others: ('vscode' | 'mobile')[]
  prompts: { text: string; asUser?: boolean; consent?: string }[]
  /** What the prompt box holds, or null where it cannot be filled. */
  draft: string | null
  /** What happens while the mod reads the prompt box. */
  onPromptRead?: () => void
  isOpen: boolean
  /** Whether the panel is without the keyboard. */
  isUnfocused?: boolean
  /** What the highlight moved to. */
  focused: string[]
  isFocusDenied?: boolean
  /** What each `$.ui.open` asked for. */
  opened: PaneOpenArgs[]
  /** Whether the terminal is wide enough for a pane nobody asked for. */
  isPlaced: boolean
  openerExit: number
  /** What the helper says about a background session that VS Code is to open. */
  release: { released?: boolean; was?: string; reason?: string; error?: string }
  openerError: string
  /** What the helper answers to Resolve and Reopen, or its error, and what happens while it works. */
  settled: Record<string, string> | string
  onSettle?: () => Promise<void> | void
  /** Runs when VS Code is asked to show a folder. */
  onShow?: () => void
  /** What the helper answers to Status Update, or its error, and what happens while it works. */
  checked: { workers: Record<string, Finding>; problem?: string } | string
  onCheck?: () => Promise<void> | void
  /** Why no program but the helper can start. */
  openerDenied: string
  isCopyRefused: boolean
  clock: MockClock
}

/** Stands for the engine and the helper beneath the mod. */
function world(on: On, answer: World['answer'], more: Partial<World> = {}): World {
  const state: World = {
    answer, session: SESSION, surface: 'terminal', platform: 'linux', texts: {}, cwd: '/home/me/repo', reads: [], files: [`${HELPER}/__main__.py`], mark: 1,
    boards: ['demo/board.sqlite3'], isFolderDenied: false, denied: '', isRemoteAttached: false, closedFolder: '', isHung: false, env: { HOME: '/home/me' }, runs: [], folders: [], live: 0,
    mostLive: 0, delay: 0, toasts: [], copied: [], copiedOn: [], others: [], prompts: [], draft: '', isOpen: false, focused: [], opened: [], isPlaced: true, openerExit: 0, release: { released: true, was: 'background' }, settled: {}, checked: { workers: {} }, openerError: '', openerDenied: '', isCopyRefused: false,
    clock: mock.clock(on, { now: NOW }), ...more,
  }
  mock.env(on, state.env)
  on('session.id', async () => {
    await state.onSession?.()
    return { value: state.session }
  })
  on('session.surface', () => ({ value: state.surface }))
  on('session.attach', () => ({ clientId: 'one' }) as never)
  on('session.surfaces', () => ({ value: [...(state.surface ? [state.surface] : []), ...state.others, ...(state.isRemoteAttached ? ['mobile' as const] : [])] }))
  on('session.cwd', () => ({ value: state.cwd }))
  on('session.info', () => ({ value: { transcriptPath: '', platform: state.platform } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  // Only the engine can answer with a session. The mod looks again whatever the answer.
  on('session.load', () => ({ skip: 'stand-in' }))
  on('turn.complete', () => ({ text: '' }))
  on('command.register', () => ({ value: { command: 'workers' } }))
  on('fs.exists', (_, e) => (state.closedFolder && slashes(e.path).includes(state.closedFolder) ? { deny: `${e.path} failed: EPERM` } : { value: slashes(e.path) in state.texts || state.files.some(file => slashes(e.path).endsWith(file)) }))
  on('fs.list', (_, e) => (state.isFolderDenied ? { deny: 'EPERM' } : { value: listing(state, slashes(e.path)) }))
  on('fs.stat', (_, e) => {
    const path = slashes(e.path)
    const text = state.texts[path]
    if (text !== undefined) return { value: { kind: 'file', size: new TextEncoder().encode(text).length, mtimeMs: 0, isLink: false } }
    if (state.denied && path.includes(`/${state.denied}/`)) return { deny: `${e.path} failed: EPERM` }
    if (Object.keys(state.texts).some(file => file.startsWith(`${path}/`))) return { value: { kind: 'dir', size: 0, mtimeMs: 0, isLink: false } }
    if (path === slashes(TREE) && state.files.includes(path)) return { value: { kind: 'dir', size: 0, mtimeMs: 0, isLink: false } }
    if (!state.boards.some(file => path.endsWith(`agent-skills/project-coordinator/${file}`))) return { deny: `${e.path} failed: ENOENT` }
    return { value: { kind: 'file', size: 4096, mtimeMs: state.mark, isLink: false } }
  })
  on('fs.read', (_, e) => {
    const path = slashes(e.path)
    if (path.endsWith('/keybindings.json')) return path in state.texts ? { value: state.texts[path] ?? '' } : { deny: `${e.path} failed: ENOENT` }
    const { offset = 0, length = 0 } = e
    state.reads.push({ path, offset, length })
    state.onRead?.(path)
    return { value: new TextDecoder().decode(new TextEncoder().encode(state.texts[path] ?? '').slice(offset, offset + length)) }
  })
  on('process.run', async (_, e) => {
    const argv = [...e.argv]
    state.runs.push(argv)
    state.folders.push(e.init?.cwd ?? '')
    if (argv.includes('release')) return { value: result(state.release.error === undefined ? 0 : 1, JSON.stringify(state.release), state.release.error) }
    if (argv.includes('button')) {
      await state.onSettle?.()
      return { value: typeof state.settled === 'string' ? result(1, '', state.settled) : result(0, JSON.stringify(state.settled)) }
    }
    if (argv.includes('check')) {
      await state.onCheck?.()
      return { value: typeof state.checked === 'string' ? result(1, '', state.checked) : result(0, JSON.stringify(state.checked)) }
    }
    if (argv[0]?.endsWith('Code.exe')) state.onShow?.()
    if (!argv.includes('workers') && state.openerDenied) return { deny: state.openerDenied }
    if (!argv.includes('workers')) return { value: result(state.openerExit, '', state.openerError) }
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
  on('ui.toast', async (_, e) => {
    state.toasts.push(e.text ?? '')
    await state.onToast?.()
    return { value: undefined }
  })
  on('ui.copy', (_, e) => {
    state.copied.push(e.text)
    state.copiedOn.push(e.surface)
    return { value: state.isCopyRefused ? { isCopied: false, reason: 'refused' } : { isCopied: true } }
  })
  on('ui.focus', { plugin: '*' }, (_, e) => {
    state.focused.push(e.element ?? '')
    return state.isFocusDenied ? { deny: 'elsewhere' } : {}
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
    value: state.isOpen ? [{ id: 'workers', title: 'Workers', isShown: true, isFocused: !state.isUnfocused, isPlaced: state.isPlaced }] : [],
  }))
  on('prompt.submit', (_, e) => {
    state.prompts.push(e as World['prompts'][number])
    return { text: e.text }
  })
  on('prompt.read', () => {
    state.onPromptRead?.()
    return { value: { text: state.draft ?? '', cursor: 0 } }
  })
  on('prompt.fill', (_, e) => {
    if (state.draft === null) return { isFilled: false, refusal: 'no_composer' }
    state.draft = e.mode === 'append' ? state.draft + e.text : e.text
    return { isFilled: true }
  })
  return state
}

/** As the tests write a path: on the other system, the engine puts its own folder or drive in front. */
const slashes = (path: string) => path.replaceAll('\\', '/').replace(/^\/.*\/(?=[a-z]:\/)/i, '').replace(/^[a-z]:(?=\/home\/)/i, '')

/** What a folder holds: the boards, or whatever the listed files put there. */
function listing(state: World, folder: string) {
  const entry = (name: string, kind: 'dir' | 'file') => ({ name, kind, size: 0, mtimeMs: 0, isLink: false })
  if (folder.endsWith('agent-skills/project-coordinator')) {
    return [...new Set(state.boards.map(file => file.split('/')[0] ?? ''))].map(name => entry(name, 'dir'))
  }
  const texts = Object.keys(state.texts).filter(file => file.startsWith(`${folder}/`)).map(file => file.slice(folder.length + 1).split('/'))
  if (texts.length) return texts.map(([name = '', ...rest]) => entry(name, rest.length ? 'dir' : 'file'))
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

/** What was resolved and reopened: the arguments after the project. */
const presses = (state: World) => state.runs.filter(argv => argv.includes('button')).map(argv => argv.slice(argv.indexOf('button') + 1).join(' '))
const helperRuns = (state: World) => state.runs.filter(argv => argv.includes('workers')).length

async function start($: Engine, state: World) {
  await $.session.start({ cwd: '/work', surface: state.surface ?? 'terminal', isInteractive: true } as never)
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

/** Moves the highlight. The test engine passes on what it gets, while a session's names the element. */
const highlight = ($: Engine, name: string) => {
  const key = `worker:${name}`
  return $.ui.focus({ requestId: 'workers', key, element: key } as never)
}

/** The buttons that are not workers. */
type Buttons = { findAll: (query: { type: 'Button' }) => Promise<{ key?: string; text: string; props: Record<string, unknown> }[]> }
const keysOf = async (ui: Buttons) => (await ui.findAll({ type: 'Button' })).filter(button => !/^(?:worker|group):/.test(button.key ?? ''))
/** Whether the button with this label is drawn as one that cannot do anything now. */
const isDim = async (ui: { findAll: (query: { type: 'Text' }) => Promise<{ text: string; props: Record<string, unknown> }[]> }, label: string) => {
  const found = (await ui.findAll({ type: 'Text' })).find(({ text }) => text === label)
  if (!found) throw new Error(`No ${label}`)
  return found.props.dimColor === true
}
const rowsOf = async (ui: Buttons) => (await ui.findAll({ type: 'Button' })).filter(button => button.key?.startsWith('worker:'))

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
  state.isPlaced = false // The band shows only without the pane.
  await start($, state)
  const ui = await band($)
  write(state, { board: board([worker('one', 'Active')]) })
  await turn($, state)
  expect(await words(ui)).toContain('1 Working')
  await ui.unmount()
})

test('the band counts every status in digest order', async ($, on) => {
  const state = world(on, { board: board(STATUSES.map(status => worker(status.toLowerCase(), status))) })
  state.isPlaced = false // The band shows only without the pane.
  await start($, state)
  const ui = await band($)
  expect((await words(ui)).split('\n')[0]).toContain('2 Waiting on You · 1 Review · 1 Landing · 2 Working · 2 Idle')
  await ui.unmount()
})

test('no open workers: the band and the pane stay and say so', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) })
  state.isPlaced = false // The band shows only without the pane.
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
  state.isPlaced = false // The band shows only without the pane.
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

test('the band shows only while the pane is not on screen, and names the way to it', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) }, { isPlaced: false })
  await start($, state)
  const narrow = await band($, 'terminal', { bodyColumns: 60 })
  expect(await words(narrow)).toMatch(/ {2}\/workers$/m)
  // The user makes the terminal wider, and the pane appears without an event.
  state.isPlaced = true
  await state.clock.advance(5000)
  await state.clock.settle()
  expect(await words(narrow)).not.toContain('Workers')
  state.isPlaced = false
  await state.clock.advance(5000)
  await state.clock.settle()
  expect(await words(narrow)).toContain('1 Working')
  await narrow.unmount()
  const wide = await band($)
  expect(await words(wide)).toMatch(/ {2}\/workers: panel$/m)
  await wide.unmount()
})

test('one press resolves a worker without the coordinator', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Idle'), worker('two', 'Idle')]) }, { settled: { undelivered: 2 } as never })
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'worker:one' })
  state.onSettle = async () => {
    // The list says what is under way, and a second press does nothing.
    expect(await words(ui)).toContain('Resolving')
    await highlight($, 'one')
    await ui.press({ key: 'resolve' })
    write(state, { board: board([worker('two', 'Idle')], { resolved: 1 }) })
  }
  await ui.press({ key: 'resolve' })
  expect(state.runs.filter(argv => argv.includes('button'))).toEqual([
    ['python3', '-B', '.', '--project', 'demo', 'button', 'resolve', SESSION, 'one', '3'],
  ])
  expect(state.prompts).toEqual([])
  expect(state.toasts).toEqual(['one is resolved. 2 undelivered messages stay with it.'])
  expect(await ui.find({ key: 'worker:one' })).toBeUndefined()
  expect(await words(ui)).not.toContain('Resolving')
  await ui.unmount()
})

test('a press says why nothing was done, or what is left over', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Review')]) })
  await start($, state)
  const ui = await pane($)
  const said = async (settled: World['settled']) => {
    state.settled = settled
    await ui.press({ key: 'resolve' })
    return state.toasts.at(-1)
  }
  expect(await said('Coordinator error: It is still working or waits for an answer.\n')).toBe('one was not resolved. It is still working or waits for an answer.')
  expect(await said("argument action: invalid choice: 'button' (choose from doctor)")).toContain('too old')
  expect(await said({ kept: 'it has uncommitted changes', workspace: '/trees/one' })).toBe(
    'one is resolved. Its worktree stays, because it has uncommitted changes. /trees/one Its pull request stays as it is.')
  write(state, { board: board([worker('one', 'Idle', { revision: undefined })]) })
  await turn($, state)
  await words(ui)
  await state.clock.advance(100)
  await state.clock.settle()
  const before = presses(state).length
  expect(await said({})).toContain('too old')
  expect(presses(state)).toHaveLength(before)
  await ui.unmount()
})

test('a resolved worker is reopened with one press, and an unusable name never reaches the helper', async ($, on) => {
  const listed = { ...board([worker('Bad "name"', 'Idle')]), resolved: 1, resolved_workers: [worker('done', 'Resolved')] }
  const state = world(on, { board: listed }, { settled: { branch: 'demo/done-2' } })
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'resolved' })
  await state.clock.advance(100)
  for (const [key, label] of [['resolve', '[R]esolve'], ['ask', '[A]sk']] as const) {
    expect(await isDim(ui, label)).toBe(true)
    await ui.press({ key })
    expect(state.toasts.at(-1)).toContain('unexpected form')
  }
  expect(presses(state)).toEqual([])
  await highlight($, 'done')
  expect((await ui.find({ key: 'resolve' }))?.props.label).toBe('Reopen')
  await ui.press({ key: 'resolve' })
  expect(presses(state)).toEqual([`reopen ${SESSION} done 3`])
  expect(state.toasts.at(-1)).toContain('It is on a new branch, demo/done-2')
  expect(state.prompts).toEqual([])
  await ui.unmount()
})

test('the keys act on the highlighted worker without opening it', async ($, on) => {
  const workers = [worker('one', 'Review', { pr: 'https://github.com/o/r/pull/1' }), worker('two', 'Active', { address: ID }), worker('three', 'Idle')]
  const state = world(on, { board: board(workers) }, windows())
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'pull' })
  expect(state.runs.at(-1)?.at(-1)).toBe('https://github.com/o/r/pull/1')
  await highlight($, 'two')
  await ui.press({ key: 'pull' })
  expect(state.toasts.at(-1)).toBe('two has no pull request.')
  await ui.press({ key: 'copy' })
  expect(state.copied).toEqual(['claude attach 0123abcd'])
  await highlight($, 'three')
  await ui.press({ key: 'resolve' })
  expect(presses(state)).toEqual([`resolve ${SESSION} three 3`])
  expect(await ui.find({ key: 'back' })).toBeUndefined()
  await ui.unmount()
})

test('the highlight stays with its worker when the list changes, and never passes to another', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active'), worker('two', 'Active')]) })
  await start($, state)
  const ui = await pane($)
  await highlight($, 'two')
  await state.clock.advance(100)
  state.focused = []
  write(state, { board: board([worker('one', 'Active'), worker('two', 'Blocked')]) })
  await state.clock.advance(5000)
  await state.clock.settle()
  expect(await words(ui)).toContain('Waiting on You (1)')
  await state.clock.advance(100)
  await state.clock.settle()
  expect(state.focused).toEqual(['worker:two'])
  write(state, { board: board([worker('one', 'Active')]) })
  await state.clock.advance(5000)
  await state.clock.settle()
  expect(await ui.find({ key: 'resolve' })).toBeUndefined()
  // The same name in another project is another worker.
  await highlight($, 'one')
  write(state, { board: { ...board([worker('zero', 'Blocked'), worker('one', 'Active')]), project: 'second' }, other_projects: ['demo'] })
  await turn($, state)
  await words(ui)
  await state.clock.advance(100)
  await ui.press({ key: 'ask' })
  expect(state.draft).toContain('worker "zero" in project "second"')
  await ui.unmount()
})

/** What a key does in the pane: the worker it highlights, or that it keeps its own meaning. A test cannot press keys. */
async function strike(key: string, selected: string | null, more: { worker?: string; shift?: true; search?: string; isTyping?: true } = {}): Promise<string> {
  type Press = ($: unknown, e: unknown, next: () => Promise<unknown>) => Promise<unknown>
  const hooks: Press[] = []
  register(((name: string, ...rest: unknown[]) => {
    if (name === 'ui.key') hooks.push(rest.at(-1) as Press)
  }) as never, {} as never)
  const held: Record<string, unknown> = {
    view: { shape: 'view-1', value: { board: board([worker('one', 'Review'), worker('two', 'Active'), worker('three', 'Idle')]) } },
    page: { shape: 'page-8', value: { project: 'demo', worker: more.worker ?? null, selected, isResolvedShown: false, folded: [], search: more.search ?? '', isTyping: more.isTyping ?? false, report: null } },
  }
  let done = 'nothing'
  const engine = {
    state: { get: async (address: { key: string }) => ({ value: held[address.key], version: 1 }) },
    ui: { focus: async (to: { key: string }) => { done = to.key } },
  }
  await hooks[0]?.(engine, { key, ...(more.shift && { shift: true }) }, async () => { done = 'passed on' })
  return done
}

test('a list of the same names in another project takes the highlight anew, and no key acts before that', async ($, on) => {
  const names = () => [worker('one', 'Active'), worker('two', 'Active')]
  const state = world(on, { board: board(names()), other_projects: ['second'] })
  await start($, state)
  const ui = await pane($)
  await highlight($, 'one')
  state.focused = []
  write(state, { board: { ...board(names()), project: 'second' }, other_projects: ['demo'] })
  await turn($, state)
  expect(await words(ui)).toContain('second')
  await ui.press({ key: 'ask' })
  expect(state.prompts).toEqual([])
  expect(state.draft).toBe('')
  expect(state.toasts.at(-1)).toContain('just changed')
  await state.clock.advance(100)
  await state.clock.settle()
  expect(state.focused.at(-1)).toBe('worker:one')
  await ui.press({ key: 'ask' })
  expect(state.draft).toContain('worker "one" in project "second"')
  await ui.unmount()
})

test('the keys wait until the highlight is back, and a press tries again', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active'), worker('two', 'Active')]) })
  await start($, state)
  const ui = await pane($)
  await highlight($, 'two')
  state.isFocusDenied = true
  write(state, { board: board([worker('one', 'Active'), worker('two', 'Blocked')]) })
  await turn($, state)
  await words(ui)
  await state.clock.advance(100)
  await state.clock.settle()
  await ui.press({ key: 'ask' })
  expect(state.prompts).toEqual([])
  expect(state.draft).toBe('')
  state.isFocusDenied = false
  await ui.press({ key: 'ask' })
  expect(state.prompts).toEqual([])
  expect(state.draft).toBe('')
  await ui.press({ key: 'ask' })
  expect(state.draft).toContain('worker "two"')
  await ui.unmount()
})

test('the arrows move the highlight in the list, and keep their own meaning elsewhere', async () => {
  expect(await strike('down', null)).toBe('worker:two')
  expect(await strike('down', 'two')).toBe('worker:three')
  expect(await strike('up', 'two')).toBe('worker:one')
  expect(await strike('down', 'three')).toBe('nothing')
  expect(await strike('up', null)).toBe('nothing')
  expect(await strike('down', 'gone')).toBe('worker:one')
  expect(await strike('down', 'one', { shift: true })).toBe('passed on')
  expect(await strike('pagedown', 'one')).toBe('passed on')
  expect(await strike('down', 'one', { worker: 'one' })).toBe('passed on')
})

/** Opens the search. */
async function search($: Engine) {
  const ui = await pane($, 54)
  await ui.press({ key: 'find' })
  expect(await words(ui)).toContain('Enter to the list · Esc clears')
  const type = async (text: string, kind: 'change' | 'submit' = 'change') => {
    const field = await ui.find({ type: 'Input' })
    await ui.input({ key: field?.key ?? '', text, kind })
  }
  return { ui, type }
}

test('the arrows move through what was found, and typing and the details keep their keys', async () => {
  const typing = { search: 'o', isTyping: true } as const
  expect(await strike('up', 'one', typing)).toBe('passed on')
  expect(await strike('escape', 'one', { worker: 'one', search: 'o' })).toBe('passed on')
  expect(await strike('escape', 'one')).toBe('passed on')
  expect(await strike('down', 'one', { search: 't' })).toBe('worker:two')
  expect(await strike('down', 'two', { search: 't' })).toBe('worker:three')
  expect(await strike('down', 'two', { search: 'tw' })).toBe('nothing')
})

test('a search shows what fits, and the keys then act on the best one', async ($, on) => {
  const workers = [worker('api-docs', 'Review', { pr: 'https://github.com/o/r/pull/7' }), worker('login-fix', 'Active'), worker('fix', 'Active')]
  const state = world(on, { board: board(workers) })
  await start($, state)
  const { ui, type } = await search($)
  const names = async () => (await rowsOf(ui)).map(row => row.key?.replace('worker:', ''))
  expect(await names()).toEqual(['api-docs', 'login-fix', 'fix'])
  expect(await keysOf(ui)).toEqual([])
  await type('fix')
  expect(await names()).toEqual(['login-fix', 'fix'])
  state.focused = []
  await type('fix', 'submit')
  expect(await ui.find({ type: 'Input' })).toBeUndefined()
  expect(await words(ui)).toContain('/fix · 2 of 3 match · Esc clears')
  await state.clock.advance(100)
  await state.clock.settle()
  expect(state.focused).toEqual(['worker:fix'])
  await ui.press({ key: 'ask' })
  expect(state.draft).toContain('worker "fix"')
  await ui.unmount()
})

test('a search without a result says so and keeps the field on Enter', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  const { ui, type } = await search($)
  await type('zzz')
  await type('zzz', 'submit')
  expect(await words(ui)).toContain('No open workers match.')
  expect(await ui.find({ type: 'Input' })).toBeDefined()
  await type('')
  expect(await rowsOf(ui)).toHaveLength(1)
  await ui.unmount()
})

test('a search counts only what it found beyond the end of the list', async ($, on) => {
  const many = Array.from({ length: 80 }, (_, index) => worker(`idle-${index}`, 'Idle'))
  const state = world(on, { board: board([...many, worker('stuck', 'Blocked')]) })
  await start($, state)
  const { ui, type } = await search($)
  await type('idle-')
  expect(await rowsOf(ui)).toHaveLength(75)
  expect(await words(ui)).toContain('5 more not shown')
  await type('idle-79')
  expect((await rowsOf(ui)).map(row => row.key)).toEqual(['worker:idle-79'])
  expect(await words(ui)).not.toContain('not shown')
  await ui.unmount()
})

test('a search in a long list keeps the best match, whatever its group', async ($, on) => {
  const many = Array.from({ length: 80 }, (_, index) => worker(`prefix-${index}`, 'Active'))
  const state = world(on, { board: board([...many, worker('fix', 'Idle')]) })
  await start($, state)
  const { ui, type } = await search($)
  expect(await words(ui)).toContain('6 more not shown')
  await type('fix')
  expect(await ui.find({ key: 'worker:fix' })).toBeDefined()
  expect(await words(ui)).toContain('6 more not shown')
  await type('fix', 'submit')
  await ui.press({ key: 'ask' })
  await state.clock.advance(100)
  await state.clock.settle()
  expect(state.focused.at(-1)).toBe('worker:fix')
  await ui.unmount()
})

test('Enter goes to the next best match when the best one left the list', async ($, on) => {
  const state = world(on, { board: board([worker('fix', 'Active'), worker('login-fix', 'Active')]) })
  await start($, state)
  const { ui, type } = await search($)
  await type('fix')
  write(state, { board: board([worker('login-fix', 'Active')]) })
  await turn($, state)
  await type('fix', 'submit')
  await words(ui)
  await state.clock.advance(100)
  await state.clock.settle()
  expect(state.focused.at(-1)).toBe('worker:login-fix')
  await ui.unmount()
})

test('a search ends with its project', async ($, on) => {
  const state = world(on, { board: board([worker('fix', 'Active')]), other_projects: ['second'] })
  await start($, state)
  const { ui, type } = await search($)
  await type('fix')
  write(state, { board: { ...board([worker('deploy', 'Active')]), project: 'second' }, other_projects: ['demo'] })
  await turn($, state)
  expect(await ui.find({ type: 'Input' })).toBeUndefined()
  expect((await rowsOf(ui)).map(row => row.key)).toEqual(['worker:deploy'])
  write(state, { board: board([worker('one', 'Active')]), other_projects: ['second'] })
  await turn($, state)
  expect(await ui.find({ type: 'Input' })).toBeUndefined()
  expect((await rowsOf(ui)).map(row => row.key)).toEqual(['worker:one'])
  await ui.unmount()
})

test('Enter goes to the best match also when it came after the typing', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  const { ui, type } = await search($)
  await type('fixed')
  write(state, { board: board([worker('prefixed', 'Active'), worker('fixed', 'Idle')]) })
  await turn($, state)
  await type('fixed', 'submit')
  await words(ui)
  await state.clock.advance(100)
  await state.clock.settle()
  expect(state.focused.at(-1)).toBe('worker:fixed')
  await ui.unmount()
})

test('a search that starts right after the list changed keeps the keyboard', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active'), worker('two', 'Active')]) })
  await start($, state)
  const ui = await pane($)
  await highlight($, 'two')
  write(state, { board: board([worker('one', 'Active'), worker('two', 'Blocked')]) })
  await turn($, state)
  await words(ui)
  state.focused = []
  await ui.press({ key: 'find' })
  await state.clock.advance(100)
  await state.clock.settle()
  expect(state.focused).toHaveLength(1)
  expect(state.focused[0]).toContain('search:')
  expect(await ui.find({ type: 'Input' })).toBeDefined()
  await ui.unmount()
})

test('a name fits with letters left out, other texts only as they are', () => {
  const one = worker('login-fix', 'Active', { role: 'Repair the sign-in page', branch: 'feature/auth', pr: 'https://github.com/o/r/pull/12' })
  for (const search of ['login', 'lgfx', 'LOGIN', 'fix login', 'active', 'sign-in', 'auth', '#12', 'o/r', 'fix #12', '']) expect(fit(one, search)).toBeGreaterThan(0)
  for (const search of ['xfl', 'rpr', 'login zzz']) expect(fit(one, search)).toBe(0)
  const best = (search: string, names: string[]) => names.map(name => worker(name, 'Active')).sort((a, b) => fit(b, search) - fit(a, search))[0]?.name
  expect(best('fix', ['prefix', 'f-i-x', 'login-fix', 'fix-login'])).toBe('fix-login')
  expect(best('fix', ['prefix', 'f-i-x', 'login-fix'])).toBe('login-fix')
  expect(best('ab', ['a-long-b', 'a-b'])).toBe('a-b')
})

test('the hint names the key that the user bound', async ($, on) => {
  const bindings = [{ context: 'Chat', bindings: { 'alt+w': 'abovePrompt:focus' } }]
  const state = world(on, { board: board([worker('one', 'Active')]) }, { texts: { '/home/me/.claude/keybindings.json': JSON.stringify({ bindings }) } })
  await start($, state)
  const ui = await pane($, 54, false)
  expect(await words(ui)).toContain('Alt+W or click to enter')
  await ui.unmount()
})

test('only a key for the way to the panel is named, and Claude Code\'s own without one', () => {
  const named = (...bindings: object[]) => keyIn(JSON.stringify({ bindings }))
  expect(named({ context: 'Chat', bindings: { 'ctrl+x w': 'abovePrompt:focus', 'alt+q': 'chat:submit' } })).toBe('Ctrl+X W')
  expect(named({ context: 'Chat', bindings: { 'ctrl+x w': 'abovePrompt:focus', 'alt+w': 'abovePrompt:focus' } })).toBe('Alt+W')
  expect(named({ context: 'Chat', bindings: { 'alt+w': null } }, { context: 'Global' })).toBe('Ctrl+X Tab')
  expect(named({ context: 'Chat', bindings: { 'Ctrl+X Tab': null } })).toBeNull()
  expect(named({ context: 'Chat', bindings: { 'control+x tab': null } })).toBeNull()
  expect(named({ context: 'Chat', bindings: { 'ctrl+shift+f2': 'abovePrompt:focus' } })).toBe('Ctrl+Shift+F2')
  expect(named({ context: 'Chat', bindings: { '\u001b[31m': 'abovePrompt:focus' } })).toBe('Ctrl+X Tab')
  expect(keyIn('{}')).toBe('Ctrl+X Tab')
})

test('the hint follows the focus, the page, and the width', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')], { resolved: 2 }) })
  await start($, state)
  const hint = async (columns: number, isFocused: boolean, isDetails = false) => {
    const ui = await pane($, columns, isFocused)
    if (isDetails) await ui.press({ key: 'worker:one' })
    const line = (await words(ui)).split('\n').find(words => /Tab|Esc|↑/.test(words)) ?? ''
    if (isDetails) await ui.press({ key: 'back' })
    await ui.unmount()
    return line
  }
  expect(await hint(54, false)).toBe('Ctrl+X Tab or click to enter')
  expect(await hint(24, false)).toBe('Ctrl+X Tab to enter')
  expect(await hint(54, true)).toBe('↑↓ move · Enter details · h resolved · Esc to prompt')
  expect(await hint(40, true)).toBe('↑↓ · Enter · h · Esc')
  expect(await hint(24, true)).toBe('↑↓ · Enter · h · Esc')
  expect(await hint(54, true, true)).toBe('↑↓ scroll · Esc to prompt')
})

test('each action has a key of its own, the same in the list and the details, on one line', async ($, on) => {
  const more = { pr: 'https://github.com/o/r/pull/7', address: ID }
  const state = world(on, { board: board([worker('one', 'Review', more)], { resolved: 1 }) }, terminals())
  await start($, state)
  const ui = await pane($, 54)
  const legend = async () => {
    const buttons = await keysOf(ui)
    for (const { text, props } of buttons) expect(/\[(.)\]/.exec(text)?.[1]?.toLowerCase()).toBe(String(props.hotkey))
    return buttons.map(button => button.text)
  }
  const actions = ['[O]pen', '[S]ide', '[C]opy', '[P]R', '[A]sk', '[R]esolve']
  expect((await legend()).sort()).toEqual([...actions, '[/] Search', 'Stat[u]s Update', 'S[h]ow Resolved: 1'].sort())
  expect(await isDim(ui, '[O]pen')).toBe(false)
  await ui.press({ key: 'worker:one' })
  expect(await legend()).toEqual(['[B]ack', ...actions])
  expect((await legend()).join(' ').length).toBeLessThan(50)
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

const finding = (need: string, reason = `Reason ${need}`, revision = 3): Finding => ({ need, reason, revision, undelivered: 0 })

for (const mount of [pane, editorPane]) {
  test(`${mount.name}: a status update groups every worker by what it needs, without a prompt to the coordinator`, async ($, on) => {
    const workers = ['asks', 'merged', 'stuck', 'old', 'busy', 'moved'].map(name => worker(name, 'Idle'))
    const state = world(on, { board: board(workers) }, { surface: mount === pane ? 'terminal' : 'vscode' })
    state.checked = { workers: {
      asks: finding('needs_you'), merged: finding('ready'), stuck: finding('coordinator'), old: finding('unclear'), busy: finding('in_progress'), moved: finding('ready', 'Outdated', 2),
    } }
    await start($, state)
    const ui = await mount($)
    expect(await ui.find({ key: 'follow' })).toBeUndefined()
    let during = ''
    state.onCheck = async () => {
      during = await words(ui)
      expect(await ui.find({ key: 'update' })).toBeDefined()
    }
    await ui.press({ key: 'update' })
    expect(during).toContain('checking every open worker')
    expect(state.runs.filter(argv => argv.includes('check'))).toEqual([['python3', '-B', '.', '--project', 'demo', 'check', SESSION]])
    const shown = await words(ui)
    for (const heading of ['Needs You', 'Ready to Resolve', 'Needs the Coordinator', 'Unclear If Finished', 'In Progress', 'Changed Since the Update']) {
      expect(shown).toContain(`${heading} (1)`)
    }
    expect(shown).toContain('Reason ready')
    expect(shown).not.toContain('Outdated')
    expect(shown).toContain('made just now')
    expect(state.toasts.at(-1)).toContain('1 Needs You · 1 Ready to Resolve')
    await ui.press({ key: 'follow' })
    expect(state.draft).toContain('going again: stuck.')
    expect(state.draft).toContain('and why: old.')
    expect(state.prompts).toEqual([])
    await typeWorkers($)
    expect(await words(ui)).toContain('Ready to Resolve (1)')
    await ui.press({ key: 'all' })
    expect(await words(ui)).toContain('Idle (6)')
    expect(await words(ui)).not.toContain('Reason ready')
    await ui.unmount()
  })
}

test('a worker leaves its place in a status update once its record changes', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Idle'), worker('two', 'Idle')]) })
  state.checked = { workers: { one: finding('unclear'), two: finding('unclear') } }
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'update' })
  expect(await words(ui)).toContain('Unclear If Finished (2)')
  write(state, { board: board([worker('one', 'Active', { revision: 4 }), worker('two', 'Idle'), worker('new', 'Active')]) })
  await state.clock.advance(5000)
  expect(await words(ui)).toContain('Unclear If Finished (1)')
  expect(await words(ui)).toContain('Changed Since the Update (2)')
  await ui.unmount()
})

test('VS Code: a click right after a status update changed the reasons resolves nobody', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Idle'), worker('two', 'Idle')]) }, { surface: 'vscode' })
  state.checked = { workers: { one: finding('ready'), two: finding('ready') } }
  await start($, state)
  const ui = await editorPane($)
  await ui.press({ key: 'update' })
  await state.clock.advance(1000)
  state.checked = { workers: { one: finding('ready', 'A much longer reason'), two: finding('ready') } }
  await ui.press({ key: 'update' })
  await words(ui)
  await ui.press({ key: 'resolve:two' })
  expect(presses(state)).toEqual([])
  await state.clock.advance(1000)
  await ui.press({ key: 'resolve:two' })
  expect(presses(state)).toHaveLength(1)
  await ui.unmount()
})

test('Back while a status update runs stays on the list by status', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Idle')]) })
  state.checked = { workers: { one: finding('ready') } }
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'update' })
  state.onCheck = async () => { await ui.press({ key: 'all' }) }
  await ui.press({ key: 'update' })
  expect(await words(ui)).toContain('Idle (1)')
  await ui.unmount()
})

test('a worker with a new message is not shown as ready any more', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Idle')]) })
  state.checked = { workers: { one: finding('ready') } }
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'update' })
  write(state, { board: board([worker('one', 'Idle', { undelivered: 1 })]) })
  await state.clock.advance(5000)
  expect(await words(ui)).toContain('Changed Since the Update (1)')
  await ui.unmount()
})

test('a status update that fails says why and keeps the list, and a second press does not start another', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Idle')]) })
  await start($, state)
  const ui = await pane($)
  state.checked = 'Coordinator error: Another session coordinates this project now.'
  state.onCheck = async () => { await ui.press({ key: 'update' }) }
  await ui.press({ key: 'update' })
  expect(state.runs.filter(argv => argv.includes('check'))).toHaveLength(1)
  expect(state.toasts.at(-1)).toBe('The status update failed. Another session coordinates this project now.')
  expect(await words(ui)).toContain('Idle (1)')
  state.onCheck = undefined
  state.checked = "error: argument action: invalid choice: 'check'"
  await ui.press({ key: 'update' })
  expect(state.toasts.at(-1)).toContain('too old for this mod')
  state.checked = { workers: { one: finding('in_progress') }, problem: 'Claude Code did not answer.' }
  await ui.press({ key: 'update' })
  expect(state.toasts.at(-1)).toBe('1 In Progress. Claude Code did not answer.')
  expect(await ui.find({ key: 'follow' })).toBeUndefined()
  await ui.unmount()
})

test('a status update that ends in another session is dropped', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Idle')]) })
  await start($, state)
  const ui = await pane($)
  state.checked = { workers: { one: finding('ready') } }
  state.onCheck = () => { state.session = OTHER }
  const said = state.toasts.length
  await ui.press({ key: 'update' })
  expect(state.toasts).toHaveLength(said)
  expect(await words(ui)).not.toContain('Ready to Resolve')
  await ui.unmount()
})

test('the desktop app: no helper run and no drawing', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) }, { surface: 'desktop' })
  await start($, state)
  expect(helperRuns(state)).toBe(0)
})

/** The panel as the VS Code extension draws it: a button shows only its label there and has no key. */
function editorPane($: Engine, bodyColumns = 50) {
  return $.ui.mount({
    plugin: 'coordinator-workers', surface: 'vscode', component: 'Pane', requestId: 'workers',
    props: { title: 'Workers', isFocused: false, bodyColumns, placement: 'dock', scroll: SCROLL, view: {} },
  })
}
const labels = async (ui: Buttons) => (await ui.findAll({ type: 'Button' })).map(button => button.props.label)

test('VS Code: a click on a worker shows its details with the actions that it has', async ($, on) => {
  const more = { pr: 'https://github.com/o/r/pull/7', address: ID }
  const state = world(on, { board: board([worker('one', 'Review', more), worker('two', 'Reserved')], { resolved: 1 }) }, { ...terminals(), surface: 'vscode' })
  await start($, state)
  expect(state.opened).toHaveLength(1)
  const ui = await editorPane($)
  expect(await labels(ui)).toEqual(['Status Update', '▼', 'Details', 'Resolve', '▼', 'Details', 'Resolve', '▶'])
  expect(await words(ui)).toContain('Project: demo')
  expect(await words(ui)).toContain('Resolved (1)')
  expect(await words(ui)).toContain('Review · Updated 30m ago · #7')
  expect(await words(ui)).not.toMatch(/Esc|Tab|click to enter/)
  await ui.press({ key: 'worker:one' })
  expect(await labels(ui)).toEqual(['Back', 'Copy Command', 'Open PR', 'Ask Coordinator', 'Resolve'])
  await ui.press({ key: 'ask' })
  expect(state.draft).toContain('worker "one"')
  await ui.press({ key: 'copy' })
  expect(state.copied).toHaveLength(1)
  await ui.press({ key: 'back' })
  await ui.press({ key: 'worker:two' })
  expect(await labels(ui)).toEqual(['Back', 'Ask Coordinator', 'Resolve'])
  await ui.unmount()
})

/** How often /workers has asked for the keyboard. */
const asked = (state: World) => state.opened.filter(pane => pane.focus).length

test('VS Code: /workers asks for the keyboard again after the command, until the panel had it', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) }, { surface: 'vscode', isUnfocused: true })
  await start($, state)
  await typeWorkers($)
  expect(asked(state)).toBe(1)
  await state.clock.advance(300)
  expect(asked(state)).toBe(2)
  state.isUnfocused = false
  await state.clock.advance(300)
  state.isUnfocused = true // Esc
  await state.clock.advance(5000)
  expect(asked(state)).toBe(2)
})

test('VS Code: a refused keyboard is asked for only a few times, by the last command alone', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) }, { surface: 'vscode', isUnfocused: true })
  await start($, state)
  await typeWorkers($)
  await typeWorkers($)
  await state.clock.advance(5000)
  expect(asked(state)).toBe(2 + 3)
})

test('/workers does not ask again while a terminal is attached', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) }, { others: ['vscode'], isUnfocused: true })
  await start($, state)
  await typeWorkers($)
  await state.clock.advance(5000)
  expect(asked(state)).toBe(1)
})

/** A repository with a worktree, by their folders. */
const repository = (main: string, tree: string) => ({ [`${main}/.git/HEAD`]: '', [`${slashes(tree)}/.git`]: `gitdir: ${main.replace('C:', 'c:')}/.git/worktrees/one\n` })

/** The start of a session file that names this client, after a line that names none. */
const startedBy = (client: string) => `{"type":"mode"}\n${JSON.stringify({ type: 'user', message: { content: '"entrypoint":"cli"' }, entrypoint: client })}\n{"entrypoint":"cli"}\n`

test('VS Code: only a managed Claude worker that the extension lists opens in a tab of it', async ($, on) => {
  const ids = ['1', '2', '3', '4', '6'].map(digit => ID.replace(/.$/, digit)) as [string, string, string, string, string]
  const managed = { backend: 'managed', workspace: TREE }
  const workers = [
    worker('shown', 'Idle', { ...managed, address: ids[0] }), worker('hidden', 'Idle', { ...managed, address: ids[1] }),
    worker('codex', 'Idle', { ...managed, address: ids[2], harness: 'codex' }), worker('native', 'Idle', { address: ids[1], workspace: TREE }),
    worker('unknown', 'Idle', { ...managed, address: ids[3] }), worker('late', 'Idle', { ...managed, address: ids[4] }),
  ]
  const folder = `C:/Users/me/.claude/projects/${TREE.replace(/[^A-Za-z0-9]/g, '-')}`
  const brief = JSON.stringify({ type: 'user', message: 'x'.repeat(70_000), entrypoint: 'project-coordinator' })
  const texts = {
    ...repository('C:/Users/me/repo', TREE),
    [`${folder}/${ids[0]}.jsonl`]: startedBy('project-coordinator'), [`${folder}/${ids[1]}.jsonl`]: startedBy('sdk-cli'),
    [`${folder}/${ids[4]}.jsonl`]: `${brief}\n${'{}\n'.repeat(30_000)}{"entrypoint":"sdk-cli"}\n`,
  }
  const state = world(on, { board: board(workers) }, { ...terminals(), surface: 'vscode', texts, cwd: 'C:\\Users\\me\\repo\\src' })
  await start($, state)
  const ui = await editorPane($)
  const open = async (name: string) => {
    await ui.press({ key: `worker:${name}` })
    const isOffered = (await labels(ui)).includes('Open')
    if (isOffered) await ui.press({ key: 'session' })
    await ui.press({ key: 'back' })
    return isOffered ? state.runs.at(-1)?.[0] : null
  }
  expect(await open('shown')).toBe('rundll32.exe')
  expect(state.runs.at(-1)).toEqual(['rundll32.exe', 'url.dll,FileProtocolHandler', `vscode://anthropic.claude-code/open?session=${ids[0]}`])
  expect(state.toasts.at(-1)).toBe('Close the tab of shown before the coordinator gives it more work.')
  for (const name of ['hidden', 'codex', 'native', 'unknown', 'late']) expect([name, await open(name)]).toEqual([name, null])
  state.openerExit = 1
  await open('shown')
  expect(state.toasts.at(-1)).toBe(`VS Code could not be reached. Copied: claude --resume ${ids[0]}`)
  state.texts[`${folder}/${ids[4]}.jsonl`] = `${brief}\n`
  expect(await open('late')).toBe('rundll32.exe')
  // The extension also lists a session that names no client, and allows a space before the name.
  state.texts[`${folder}/${ids[3]}.jsonl`] = '{}\n'
  expect(await open('unknown')).toBe(null) // It is not looked for again at once.
  await state.clock.advance(31_000)
  expect(await open('unknown')).toBe('rundll32.exe')
  state.texts[`${folder}/${ids[3]}.jsonl`] = '{"entrypoint": "sdk-ts"}\n'
  expect(await open('unknown')).toBe(null)
  expect(tabs(state)).toEqual([])
  await ui.unmount()
})

const CODE = 'C:\\Users\\me\\AppData\\Local\\Programs\\Microsoft VS Code'

for (const where of ['PATH', 'its usual folder', 'nowhere']) {
  test(`VS Code on Windows: a worker in a folder of its own opens in a window for it, with the program from ${where}`, async ($, on) => {
    const base = terminals()
    const log = `C:/Users/me/.claude/projects/${TREE.replace(/[^A-Za-z0-9]/g, '-')}/${ID}.jsonl`
    const one = worker('one', 'Active', { address: ID, workspace: TREE })
    const program = where === 'PATH' ? 'D:\\apps\\Microsoft VS Code' : CODE
    const state = world(on, { board: board([one]) }, {
      ...base, surface: 'vscode', texts: { [log]: startedBy('cli') }, cwd: 'C:/Users/me/other',
      env: { ...base.env, LOCALAPPDATA: 'C:\\Users\\me\\AppData\\Local', PATH: `${where === 'PATH' ? `${program}\\bin;` : ''}${base.env?.PATH}` },
      files: [...(base.files ?? []), ...(where === 'nowhere' ? [] : [slashes(`${program}\\Code.exe`)])],
    })
    await start($, state)
    const ui = await editorPane($)
    // A process must not be ended for a window that cannot open.
    expect(await ui.find({ key: 'open:one' }) !== undefined).toBe(where !== 'nowhere')
    if (where !== 'nowhere') {
      await ui.press({ key: 'open:one' })
      const runs = state.runs.filter(argv => !argv.includes('workers'))
      expect(runs[0]).toContain('release')
      expect(runs.slice(1)).toEqual([[`${program}\\Code.exe`, '--new-window', TREE], ['rundll32.exe', 'url.dll,FileProtocolHandler', linkTo(ID)]])
      expect(state.toasts.at(-1)).toContain('one opens in a VS Code window of its own folder.')
      state.release = { released: true, was: 'open' }
      await ui.press({ key: 'open:one' })
      expect(state.toasts.at(-1)).toContain('one is open already.')
      state.release = { released: true, was: 'background' }
      state.openerExit = 1
      await ui.press({ key: 'open:one' })
      expect(state.toasts.at(-1)).toContain('Its background process has ended')
    }
    // A folder that is gone has no window.
    state.files = state.files.filter(file => file !== slashes(TREE))
    await ui.press({ key: 'worker:one' })
    expect(await labels(ui)).not.toContain('Open')
    await ui.unmount()
  })
}

/** An idle background worker whose session VS Code lists. */
function background($: Engine, on: On, more: Partial<World> = {}) {
  const tree = '/home/me/tree'
  const one = worker('one', 'Active', { address: ID, workspace: tree })
  const texts = { ...repository('/home/me/repo', tree), [`/home/me/.claude/projects/-home-me-tree/${ID}.jsonl`]: startedBy('cli') }
  return world(on, { board: board([one, worker('two', 'Reserved')]) }, { surface: 'vscode', texts, ...more })
}
const linkTo = (id: string) => `vscode://anthropic.claude-code/open?session=${id}`

test('VS Code: a background worker is released, then opens in a tab with one click on its row', async ($, on) => {
  const state = background($, on)
  await start($, state)
  const ui = await editorPane($)
  expect((await labels(ui)).filter(label => label === 'Open')).toHaveLength(1)
  await ui.press({ key: 'open:one' })
  expect(state.runs.slice(-2)).toEqual([['python3', '-B', '.', 'release', ID], ['xdg-open', linkTo(ID)]])
  expect(state.toasts.at(-1)).toBe('one moves from the background to a tab.')
  state.release = { released: true, was: 'open' }
  await ui.press({ key: 'worker:one' })
  await ui.press({ key: 'session' })
  expect(state.runs.at(-1)).toEqual(['xdg-open', linkTo(ID)])
  expect(state.toasts.at(-1)).toContain('one is open already.')
  await ui.unmount()
})

test('VS Code: a row shows the whole name and the last checkpoint, with Open as its main button', async ($, on) => {
  const state = background($, on)
  const long = { address: ID, workspace: '/home/me/tree', updated: '2026-09-01 12:00:00', pr: 'https://github.com/o/r/pull/7', checkpoint: 'DONE\nAll merged' }
  write(state, { board: board([worker('coordinator-workers-feature-branch', 'Idle', long)]) })
  await start($, state)
  for (const columns of [20, 40, 100]) {
    const ui = await editorPane($, columns)
    const shown = await words(ui)
    for (const part of ['coordinator-workers-feature-branch', 'Idle · Updated 112d ago · #7 · Stale', 'DONE All merged']) expect(shown).toContain(part)
    expect((await ui.find({ key: 'open:coordinator-workers-feature-branch' }))?.props.dimColor).not.toBe(true)
    expect((await ui.find({ key: 'worker:coordinator-workers-feature-branch' }))?.props.dimColor).toBe(true)
    await ui.unmount()
  }
})

test('VS Code: a press that replaces the panel asks for the keyboard, since the button is gone', async ($, on) => {
  const state = background($, on)
  await start($, state)
  const ui = await editorPane($)
  const before = asked(state)
  await ui.press({ key: 'worker:one' })
  expect(asked(state)).toBe(before + 1)
  await ui.press({ key: 'resolve' })
  expect(asked(state)).toBe(before + 2)
  expect(await ui.find({ key: 'back' })).toBeUndefined()
  await ui.unmount()
})

test('a question joins what is already in the prompt, and is copied where there is none', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) }, { draft: 'My notes' })
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'ask' })
  expect(state.draft).toMatch(/^My notes\n\nWhat is the state of worker "one"/)
  state.draft = null
  await ui.press({ key: 'ask' })
  expect(state.copied[0]).toMatch(/^What is the state/)
  expect(state.toasts.at(-1)).toContain('could not be put in the prompt. Copied:')
  expect(state.prompts).toEqual([])
  await ui.unmount()
})

test('VS Code: a row resolves and reopens its worker with one press', async ($, on) => {
  const open = [worker('one', 'Idle'), worker('two', 'Idle')]
  const state = world(on, { board: board(open, { resolved: 1, resolved_workers: [worker('done', 'Resolved')] }) }, { surface: 'vscode' })
  await start($, state)
  const ui = await editorPane($)
  await ui.press({ key: 'resolve:two' })
  expect(presses(state)).toEqual([`resolve ${SESSION} two 3`])
  await ui.press({ key: 'group:resolved' })
  await words(ui)
  await state.clock.advance(1000)
  await Promise.all([ui.press({ key: 'resolve:done' }), ui.press({ key: 'resolve:done' })])
  expect(presses(state).slice(1)).toEqual([`reopen ${SESSION} done 3`])
  expect(state.prompts).toEqual([])
  await ui.unmount()
})

test('VS Code: a click right after the rows moved does not reach the worker that is there now', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Idle'), worker('two', 'Idle')]) }, { surface: 'vscode' })
  await start($, state)
  const ui = await editorPane($)
  state.onSettle = () => write(state, { board: board([worker('two', 'Idle')], { resolved: 1 }) })
  await ui.press({ key: 'resolve:one' })
  expect(await ui.find({ key: 'worker:one' })).toBeUndefined()
  await ui.press({ key: 'resolve:two' })
  expect(presses(state)).toHaveLength(1)
  expect(state.toasts.at(-1)).toBe('The list has just changed. Press the button again.')
  await state.clock.advance(1000)
  await ui.press({ key: 'resolve:two' })
  expect(presses(state)).toHaveLength(2)
  await ui.unmount()
})

for (const mount of [pane, editorPane]) {
  test(`${mount.name}: a group folds, stays folded after /workers, and a search looks into it`, async ($, on) => {
    const state = world(on, { board: board([worker('one', 'Active'), worker('two', 'Idle')]) }, { surface: mount === pane ? 'terminal' : 'vscode' })
    await start($, state)
    const ui = await mount($)
    await ui.press({ key: 'group:idle' })
    expect(await ui.find({ key: 'worker:two' })).toBeUndefined()
    expect(await words(ui)).toMatch(/Idle \(1\)/)
    expect(await words(ui)).not.toContain('more not shown')
    expect(state.focused.at(-1)).toBe(mount === pane ? 'group:idle' : undefined)
    await typeWorkers($)
    expect(await ui.find({ key: 'worker:two' })).toBeUndefined()
    expect(await ui.find({ key: 'worker:one' })).toBeDefined()
    if (mount === editorPane) {
      await ui.input({ key: (await ui.find({ type: 'Input' }))?.key ?? '', text: 'two', kind: 'change' })
      expect(await ui.find({ key: 'worker:two' })).toBeDefined()
      await ui.press({ key: 'clear' })
    }
    await ui.press({ key: 'group:idle' })
    expect(await ui.find({ key: 'worker:two' })).toBeDefined()
    await ui.unmount()
  })
}

test('VS Code: Resolved keeps its heading in a search and after it was folded in a terminal', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Idle')], { resolved: 1, resolved_workers: [worker('done', 'Resolved')] }) }, { others: ['vscode'] })
  await start($, state)
  const terminal = await pane($)
  await terminal.press({ key: 'resolved' })
  await terminal.press({ key: 'group:resolved' })
  const ui = await editorPane($)
  const arrow = async () => (await ui.find({ key: 'group:resolved' }))?.props.label
  expect(await arrow()).toBe('▶')
  await ui.press({ key: 'group:resolved' })
  expect(await arrow()).toBe('▼')
  expect(await ui.find({ key: 'worker:done' })).toBeDefined()
  await ui.input({ key: (await ui.find({ type: 'Input' }))?.key ?? '', text: 'zzz', kind: 'change' })
  expect(await words(ui)).toContain('Resolved (0)')
  await ui.press({ key: 'group:resolved' })
  expect(await arrow()).toBe('▶')
  await ui.unmount()
  await terminal.unmount()
})

test('no key acts after a fold until the highlight is on the heading', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active'), worker('two', 'Idle')]) }, { isFocusDenied: true })
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'group:idle' })
  await ui.press({ key: 'resolve' })
  expect(state.toasts.at(-1)).toBe('The list has just changed. Press the key again.')
  expect(presses(state)).toEqual([])
  state.isFocusDenied = false
  await ui.press({ key: 'resolve' })
  await ui.press({ key: 'resolve' })
  expect(presses(state)).toHaveLength(1)
  await ui.unmount()
})

test('the highlight stays on a heading when the list changes', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active'), worker('two', 'Idle')]) })
  await start($, state)
  const ui = await pane($)
  await $.ui.focus({ requestId: 'workers', key: 'group:idle', element: 'group:idle' } as never)
  state.focused = []
  write(state, { board: board([worker('three', 'Review'), worker('one', 'Active'), worker('two', 'Idle')]) })
  await state.clock.advance(5000)
  await words(ui)
  await state.clock.advance(100)
  await state.clock.settle()
  expect(state.focused).toEqual(['group:idle'])
  await ui.unmount()
})

test('a new group puts the highlight back on its worker', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active'), worker('two', 'Active')]) })
  await start($, state)
  const ui = await pane($)
  await highlight($, 'one')
  state.focused = []
  write(state, { board: board([worker('one', 'Active'), worker('two', 'Idle')]) })
  await state.clock.advance(5000)
  await words(ui)
  await state.clock.advance(100)
  await state.clock.settle()
  expect(state.focused).toEqual(['worker:one'])
  await ui.unmount()
})

test('a question never reaches another session', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Idle')]) })
  await start($, state)
  const ui = await pane($)
  state.onPromptRead = () => { state.session = OTHER }
  await ui.press({ key: 'ask' })
  expect(state.draft).toBe('')
  await ui.unmount()
})

test('VS Code: a background worker that is not released stays with its process', async ($, on) => {
  const state = background($, on, { release: { released: false, reason: 'It is working.' } })
  await start($, state)
  const ui = await editorPane($)
  await ui.press({ key: 'open:one' })
  expect(state.toasts.at(-1)).toBe('Not opened in VS Code. It is working. Copied: claude attach 0123abcd')
  state.release = { error: "invalid choice: 'release'" }
  await ui.press({ key: 'open:one' })
  expect(state.toasts.at(-1)).toContain('Update the skill. Copied: claude attach')
  for (const answer of [{ error: ' ' }, { released: false, reason: '' }, {}]) {
    state.release = answer
    await ui.press({ key: 'open:one' })
    expect(state.toasts.at(-1)).toContain('could not be ended. Copied: claude attach')
  }
  expect(state.runs.flat()).not.toContain(linkTo(ID))
  await ui.unmount()
})

test('VS Code on Windows: a working background worker opens nothing, and says why', async ($, on) => {
  const log = `C:/Users/me/.claude/projects/${TREE.replace(/[^A-Za-z0-9]/g, '-')}/${ID.replace('1111', '5555')}.jsonl`
  const one = worker('one', 'Active', { address: ID.replace('1111', '5555'), workspace: TREE })
  const more = { texts: { [log]: startedBy('cli') }, cwd: TREE, release: { released: false, reason: 'It is working.' } }
  const state = world(on, { board: board([one]) }, { ...terminals(), surface: 'vscode', ...more })
  await start($, state)
  const ui = await editorPane($)
  await ui.press({ key: 'open:one' })
  expect(tabs(state)).toEqual([])
  expect(state.toasts.at(-1)).toMatch(/^Not opened in VS Code\. It is working\. Copied: claude attach /)
  await ui.unmount()
})

test('the terminal opens a background worker without releasing it, and has no button in a row', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active', { address: ID, workspace: TREE })]) }, terminals())
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'worker:one' })
  await ui.press({ key: 'session' })
  expect(state.runs.flat()).not.toContain('release')
  expect(tabs(state)).toHaveLength(1)
  await ui.unmount()
})

test('VS Code: a session is looked for in the folder of the window and at the top of its worktrees only', async ($, on) => {
  const folders = {
    '/home/me/repo': true, '/home/me/repo/src': true, '/home/me/repo/packages/api': false, '/home/me/near': true, '/home/me/near/api': false,
    '/work/repo': false, '/work/near': false, '/home/me/module': false,
  }
  const entries = Object.entries(folders).map(([folder, isFound], index) => ({ folder, isFound, name: `w${index}`, address: ID.replace(/.$/, String(index)).replace('1111', '2222') }))
  const texts = {
    '/home/me/repo/.git/HEAD': '', '/home/me/near/.git': 'gitdir: ../repo/.git/worktrees/near\n',
    '/work/repo/.git/HEAD': '', '/work/near/.git': 'gitdir: ../repo/.git/worktrees/near\n',
    '/home/me/module/.git': 'gitdir: ../repo/.git/modules/module\n',
    ...Object.fromEntries(entries.map(({ folder, address }) => [`/home/me/.claude/projects/${folder.replace(/\W/g, '-')}/${address}.jsonl`, startedBy('claude-vscode')])),
  }
  const workers = entries.map(({ name, address, folder }) => worker(name, 'Idle', { backend: 'managed', address, workspace: folder }))
  const state = world(on, { board: board(workers) }, { surface: 'vscode', texts, cwd: '/home/me/repo/src' })
  await start($, state)
  const ui = await editorPane($)
  for (const { name, folder, isFound } of entries) {
    await ui.press({ key: `worker:${name}` })
    expect([folder, (await labels(ui)).includes('Open')]).toEqual([folder, isFound])
    await ui.press({ key: 'back' })
  }
  // A deleted session is not there any more, also when it was found before.
  delete state.texts[`/home/me/.claude/projects/-home-me-repo/${entries[0]?.address}.jsonl`]
  await ui.press({ key: 'worker:w0' })
  expect(await labels(ui)).not.toContain('Open')
  await ui.press({ key: 'back' })
  state.texts[`/home/me/.claude/projects/-home-me-repo/${entries[0]?.address}.jsonl`] = startedBy('sdk-cli')
  await ui.press({ key: 'worker:w0' })
  expect(await labels(ui)).not.toContain('Open')
  await ui.unmount()
})

test('VS Code: a turn that started since the panel was drawn keeps the session closed', async ($, on) => {
  const more = { backend: 'managed', address: ID.replace('1111', '4444'), workspace: TREE }
  const log = `C:/Users/me/.claude/projects/${TREE.replace(/[^A-Za-z0-9]/g, '-')}/${more.address}.jsonl`
  const state = world(on, { board: board([worker('one', 'Idle', more)]) }, { ...terminals(), surface: 'vscode', texts: { [log]: startedBy('project-coordinator'), ...repository('C:/Users/me/repo', TREE) }, cwd: 'C:/Users/me/repo' })
  await start($, state)
  const ui = await editorPane($)
  await ui.press({ key: 'worker:one' })
  state.answer = { board: board([worker('one', 'Active', more)]) }
  await ui.press({ key: 'session' })
  expect(state.runs.filter(argv => !argv.includes('workers'))).toEqual([])
  expect(state.toasts.at(-1)).toContain('turn is still running')
  await ui.unmount()
})

test('VS Code on Windows: a managed turn that starts while the window opens keeps the session closed', async ($, on) => {
  const base = terminals()
  const more = { backend: 'managed', address: ID.replace('1111', '6666'), workspace: TREE }
  const log = `C:/Users/me/.claude/projects/${TREE.replace(/[^A-Za-z0-9]/g, '-')}/${more.address}.jsonl`
  const state = world(on, { board: board([worker('one', 'Idle', more)]) }, {
    ...base, surface: 'vscode', texts: { [log]: startedBy('claude-vscode') }, cwd: 'C:/Users/me/other',
    env: { ...base.env, LOCALAPPDATA: 'C:\\Users\\me\\AppData\\Local' }, files: [...(base.files ?? []), slashes(`${CODE}\\Code.exe`)],
  })
  state.onShow = () => write(state, { board: board([worker('one', 'Active', more)]) })
  await start($, state)
  const ui = await editorPane($)
  await ui.press({ key: 'open:one' })
  expect(state.runs.some(argv => argv[0]?.endsWith('Code.exe'))).toBe(true)
  expect(state.runs.flat()).not.toContain('rundll32.exe')
  expect(state.toasts.at(-1)).toContain('has just started to work')
  await ui.unmount()
})

test('VS Code on Linux has Open only for what the extension can open', async ($, on) => {
  const other = ID.replace(/.$/, '5')
  const managed = { backend: 'managed', workspace: '/home/me/tree' }
  const workers = [worker('shown', 'Idle', { ...managed, address: ID }), worker('hidden', 'Idle', { ...managed, address: other })]
  const folder = '/home/me/.claude/projects/-home-me-tree'
  const texts = { ...repository('/home/me/repo', '/home/me/tree'), [`${folder}/${ID}.jsonl`]: startedBy('project-coordinator'), [`${folder}/${other}.jsonl`]: startedBy('sdk-cli') }
  const state = world(on, { board: board(workers) }, { surface: 'vscode', texts })
  await start($, state)
  const ui = await editorPane($)
  await ui.press({ key: 'worker:shown' })
  expect(await labels(ui)).toContain('Open')
  await ui.press({ key: 'back' })
  await ui.press({ key: 'worker:hidden' })
  expect(await labels(ui)).not.toContain('Open')
  await ui.unmount()
})

test('VS Code: the search is always there, counts what it finds, and lasts through the details', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active'), worker('two', 'Active')]) }, { surface: 'vscode' })
  await start($, state)
  const ui = await editorPane($)
  const field = async () => (await ui.find({ type: 'Input' }))
  const type = async (text: string, kind: 'change' | 'submit') => ui.input({ key: (await field())?.key ?? '', text, kind })
  const empty = (await field())?.key
  await type('two', 'change')
  expect((await field())?.key).toBe(empty)
  expect(await labels(ui)).toEqual(['Clear Search', 'Status Update', 'Details', 'Resolve'])
  expect(await words(ui)).toContain('1 of 2 open workers match')
  await type('two', 'submit')
  expect(await words(ui)).toContain('Role of two')
  await ui.press({ key: 'back' })
  expect((await field())?.props.value).toBe('two')
  expect(await labels(ui)).toEqual(['Clear Search', 'Status Update', 'Details', 'Resolve'])
  await type('zzz', 'change')
  const late = (await field())?.key ?? ''
  const before = asked(state)
  await type('zzz', 'submit')
  expect(await words(ui)).toContain('No open workers match.')
  expect((await field())?.props.value).toBe('zzz')
  expect((await field())?.key).not.toBe(late)
  expect(asked(state)).toBe(before + 1)
  const typed = (await field())?.key
  await ui.press({ key: 'clear' })
  expect((await field())?.key).not.toBe(typed)
  expect((await field())?.props.value).toBe('')
  expect(asked(state)).toBe(before + 2)
  expect(await labels(ui)).toEqual(['Status Update', '▼', 'Details', 'Resolve', 'Details', 'Resolve'])
  await ui.unmount()
})

test('VS Code that connects after the start of the session gets the panel', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) }, { surface: null })
  await start($, state)
  expect(state.opened).toEqual([])
  state.surface = 'vscode'
  await $.session.attach({ surface: 'vscode' } as never)
  await state.clock.settle()
  expect(state.opened).toHaveLength(1)
})

test('VS Code: a button that was drawn for another worker does nothing', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active'), worker('two', 'Active')]) }, { surface: 'vscode' })
  await start($, state)
  const ui = await editorPane($)
  await ui.press({ key: 'worker:two' })
  // The press is under way when another press moves on to the other worker.
  state.onSession = async () => {
    state.onSession = undefined
    await ui.press({ key: 'back' })
    await ui.press({ key: 'worker:one' })
  }
  await ui.press({ key: 'ask' })
  expect(state.toasts).toEqual(['The panel has just changed. Press the button again.'])
  expect(state.prompts).toEqual([])
  expect(state.draft).toBe('')
  await ui.unmount()
})

test('a Resolve button does not reopen a worker that was resolved just before the press', async ($, on) => {
  const one = worker('one', 'Active')
  const state = world(on, { board: board([one], { resolved: 1, resolved_workers: [worker('two', 'Resolved')] }) }, { surface: 'vscode' })
  await start($, state)
  const ui = await editorPane($)
  await ui.press({ key: 'group:resolved' })
  await ui.press({ key: 'worker:one' })
  state.onSession = async () => {
    state.onSession = undefined
    write(state, { board: board([], { resolved: 2, resolved_workers: [{ ...one, status: 'Resolved' }, worker('two', 'Resolved')] }) })
    await turn($, state)
  }
  await ui.press({ key: 'resolve' })
  // The helper refuses it, because the worker has another revision by now.
  expect(presses(state)).toEqual([`resolve ${SESSION} one 3`])
  await ui.unmount()
})

test('nothing is read while only apps without the panel are attached', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) }, { surface: 'desktop', others: ['vscode'] })
  await start($, state)
  state.others = []
  write(state, { board: board([worker('one', 'Idle')]) })
  await state.clock.advance(15_000)
  expect(helperRuns(state)).toBe(1)
  state.others = ['vscode']
  await state.clock.advance(5000)
  expect(helperRuns(state)).toBe(2)
})

test('VS Code after another app: the panel opens, and a press is answered', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active', { address: ID })]) }, { surface: 'desktop', others: ['vscode'] })
  await start($, state)
  expect(state.opened).toHaveLength(1)
  const ui = await editorPane($)
  await ui.press({ key: 'worker:one' })
  await ui.press({ key: 'copy' })
  expect(state.copiedOn).toEqual(['vscode'])
  expect(state.toasts[0]).toContain('Copied')
  await ui.unmount()
})

test('/workers says where it draws in an app that shows nothing', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) }, { surface: 'desktop' })
  await start($, state)
  expect((await typeWorkers($)).text).toContain('only in a terminal and in the VS Code extension')
  expect(state.opened).toEqual([])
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
  state.delay = 0
  await state.clock.advance(12_000) // Lets the last read end inside the test.
  await state.clock.settle()
  expect(state.live).toBe(0)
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
  state.isPlaced = false // The band shows only without the pane.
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
  state.isPlaced = false // The band shows only without the pane.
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
  expect(await ui.find({ key: 'back' })).toBeUndefined()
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
  state.isPlaced = false // The band shows only without the pane.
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
  state.isPlaced = false // The band shows only without the pane.
  await start($, state)
  const ui = await band($)
  state.answer = { board: board([worker('one', 'Active')]) } // The lock ended, and no file changed.
  await turn($, state)
  expect(await words(ui)).toContain('1 Working')
  await ui.unmount()
})

test('a boards folder that cannot be read keeps the last data, marked', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) })
  state.isPlaced = false // The band shows only without the pane.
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
  state.isPlaced = false // The band shows only without the pane.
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
  expect(await rowsOf(ui)).toHaveLength(12)
  await ui.unmount()
})

test('a very long list draws its most urgent workers and counts the rest', async ($, on) => {
  const idle = Array.from({ length: 300 }, (_, index) => worker(`idle-${index}`.padEnd(48, 'x'), 'Idle', { checkpoint: 'x'.repeat(500), undelivered: 3 }))
  const state = world(on, { board: board([...idle, worker('stuck', 'Blocked')]) })
  await start($, state)
  const ui = await pane($)
  expect(await ui.find({ key: 'worker:stuck' })).toBeDefined()
  expect(await rowsOf(ui)).toHaveLength(75)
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
  expect(state.draft).toBe('')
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
    const buttons = await rowsOf(ui)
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
  expect(state.prompts).toEqual([])
  expect(state.draft).toMatch(/^What is the state of worker "one" in project "demo"/)
  expect(state.toasts).toHaveLength(2)
  state.isRemoteAttached = true
  state.openerExit = 1
  await ui.press({ key: 'pull' })
  expect(state.copied.at(-1)).toBe(url)
  await ui.press({ key: 'copy' })
  await ui.press({ key: 'ask' })
  // Another app sees the answers too, which is better than none here.
  expect(state.toasts).toHaveLength(5)
  await ui.unmount()
})

const ID = '0123abcd-1111-4222-8333-444444444444'
const TREE = 'C:\\Users\\me\\trees\\one two'
const NPM = 'C:/Users/me/AppData/Roaming/npm'

/** Windows with a full install of Claude Code and Codex, and with a Copilot from npm alone. */
function terminals(): Partial<World> {
  const base = windows()
  return {
    ...base,
    env: { ...base.env, WT_SESSION: 'a', PATH: `tools;${NPM};C:\\Program Files\\Claude\\;${base.env?.PATH}` },
    files: [
      ...(base.files ?? []), 'tools/claude.exe', 'C:/Program Files/Claude/claude.exe', 'C:/Program Files/Claude/codex.exe', `${NPM}/copilot.cmd`,
      slashes(TREE), 'C:/Users/me/AppData/Local/Microsoft/WindowsApps/wt.exe',
    ],
  }
}

const tabs = (state: World) => state.runs.filter(argv => argv[0] === 'wt.exe')

const OPENED: [string, Partial<Worker>, string[]][] = [
  ['a native worker in the middle of a turn', { status: 'Active' }, ['-d', 'C:/Users/me', 'C:\\Program Files\\Claude\\claude.exe', 'attach', '0123abcd']],
  ['a managed Claude worker', { backend: 'managed' }, ['-d', TREE, 'C:\\Program Files\\Claude\\claude.exe', '--resume', ID]],
  ['a managed Codex worker', { backend: 'managed', harness: 'codex' }, ['-d', TREE, 'C:\\Program Files\\Claude\\codex.exe', 'resume', ID]],
  ['a managed worker of the first boards', { backend: 'managed', harness: null }, ['-d', TREE, 'C:\\Program Files\\Claude\\codex.exe', 'resume', ID]],
]
for (const [who, more, command] of OPENED) {
  test(`${who} opens in a new tab, by the full path of its CLI`, async ($, on) => {
    const state = world(on, { board: board([worker('one', 'Idle', { address: ID, workspace: TREE, ...more })]) }, terminals())
    await start($, state)
    const ui = await pane($)
    await ui.press({ key: 'worker:one' })
    await ui.press({ key: 'session' })
    expect(tabs(state)).toEqual([['wt.exe', '-w', '0', 'new-tab', '--reloadEnvironment', ...command]])
    expect(state.copied).toEqual([])
    await ui.unmount()
  })
}

test('Side opens the session in a pane on the right', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active', { address: ID })]) }, terminals())
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'side' })
  expect(tabs(state)).toEqual([[
    'wt.exe', '-w', '0', 'split-pane', '--vertical', '--reloadEnvironment', '-d', 'C:/Users/me',
    'C:\\Program Files\\Claude\\claude.exe', 'attach', '0123abcd',
  ]])
  await ui.unmount()
})

const ELSEWHERE: [string, Record<string, string>][] = [
  ['another terminal', { WT_SESSION: '' }],
  ['an editor started from Windows Terminal', { TERM_PROGRAM: 'vscode' }],
]
for (const [where, env] of ELSEWHERE) {
  test(`${where} has no Side, only Open`, async ($, on) => {
    const base = terminals()
    const state = world(on, { board: board([worker('one', 'Active', { address: ID })]) }, { ...base, env: { ...base.env, ...env } })
    await start($, state)
    const ui = await pane($)
    expect(await ui.find({ key: 'session' })).toBeDefined()
    expect(await ui.find({ key: 'side' })).toBeUndefined()
    await ui.unmount()
  })
}

test('a background session, which cannot tell its terminal, has Side', async ($, on) => {
  const base = terminals()
  const state = world(on, { board: board([worker('one', 'Active', { address: ID })]) }, { ...base, env: { ...base.env, WT_SESSION: '', CLAUDE_JOB_DIR: 'C:/Users/me/.claude/jobs/a' } })
  await start($, state)
  const ui = await pane($)
  expect(await ui.find({ key: 'side' })).toBeDefined()
  await ui.unmount()
})

test('Side can be forced on where Windows Terminal does not name itself', { options: { side: 'Always' } }, async ($, on) => {
  const base = terminals()
  const state = world(on, { board: board([worker('one', 'Active', { address: ID })]) }, { ...base, env: { ...base.env, WT_SESSION: '' } })
  await start($, state)
  const ui = await pane($)
  expect(await ui.find({ key: 'side' })).toBeDefined()
  await ui.unmount()
})

test('Side can be turned off in the settings', { options: { side: 'Never' } }, async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active', { address: ID })]) }, terminals())
  await start($, state)
  const ui = await pane($)
  expect(await ui.find({ key: 'session' })).toBeDefined()
  expect(await ui.find({ key: 'side' })).toBeUndefined()
  await ui.unmount()
})

const CLOSED: [string, Partial<Worker>, string][] = [
  ['a managed worker during its turn', { status: 'Active' }, 'still running'],
  ['a worker without a session', { status: 'Idle', address: null }, 'not recorded'],
  ['a worker of an older skill', { workspace: undefined }, 'Update the project-coordinator skill'],
  ['a folder that would add a tab of its own', { workspace: 'C:\\a;new-tab calc' }, 'path that cannot be used'],
  ['a folder with a quote', { workspace: 'C:\\a" calc' }, 'path that cannot be used'],
  ['a folder on another machine, in mixed spelling', { workspace: '/\\server\\share' }, 'path that cannot be used'],
  ['a folder on another machine', { workspace: '\\\\server\\share' }, 'path that cannot be used'],
  ['an address that is more than an ID', { address: `${ID} & calc` }, 'not recorded'],
  ['an unknown CLI', { harness: 'constructor' }, 'Only the session that started it'],
  ['a native worker of another CLI', { harness: 'codex', backend: 'codex' }, 'Only the session that started it'],
]
for (const [what, more, reason] of CLOSED) {
  test(`${what}: the keys are dim and say why, and so do the details`, async ($, on) => {
    const one = worker('one', 'Idle', { address: ID, backend: 'managed', workspace: TREE, ...more })
    const state = world(on, { board: board([one]) }, terminals())
    await start($, state)
    const ui = await pane($)
    await ui.press({ key: 'worker:one' })
    expect(await words(ui)).toContain(reason)
    for (const [key, label] of [['session', '[O]pen'], ['side', '[S]ide'], ['copy', '[C]opy']] as const) {
      expect(await isDim(ui, label)).toBe(true)
      await ui.press({ key })
      expect(state.toasts.at(-1)).toContain(reason)
    }
    expect(tabs(state)).toEqual([])
    expect(state.copied).toEqual([])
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
  await ui.press({ key: 'copy' })
  expect(state.copied).toEqual([])
  expect(state.toasts.at(-1)).toContain('still running')
  write(state, one('Idle'))
  await state.clock.advance(5000)
  await state.clock.settle()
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

test('Windows Terminal is found without its folder in PATH', async ($, on) => {
  const base = terminals()
  const env = { ...base.env, PATH: 'tools;C:\\Program Files\\Claude' }
  const state = world(on, { board: board([worker('one', 'Idle', { address: ID, backend: 'managed', workspace: TREE })]) }, { ...base, env })
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'worker:one' })
  await ui.press({ key: 'session' })
  expect(state.runs.at(-1)?.slice(0, 4)).toEqual(['C:\\Users\\me\\AppData\\Local\\Microsoft\\WindowsApps\\wt.exe', '-w', '0', 'new-tab'])
  expect(state.copied).toEqual([])
  await ui.unmount()
})

test('a session that cannot be opened has its command copied, with the reason', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Idle', { address: ID, backend: 'managed', workspace: TREE })]) }, terminals())
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'worker:one' })
  state.openerExit = 1
  await ui.press({ key: 'session' })
  expect(state.toasts.at(-1)).toContain('Windows Terminal could not be started. It ended with code 1.')
  state.openerError = `Bad\r\n  option ${'x'.repeat(300)}`
  await ui.press({ key: 'session' })
  expect(state.toasts.at(-1)).toMatch(/It ended with code 1\. Bad option x{100,200}… Copied: claude/)
  state.openerDenied = 'ENOENT: wt.exe'
  await ui.press({ key: 'session' })
  expect(state.toasts.at(-1)).toMatch(/Windows Terminal could not be started\. .*ENOENT: wt\.exe\. Copied: claude/)
  state.isCopyRefused = true
  await ui.press({ key: 'session' })
  expect(state.toasts.at(-1)).toMatch(/Windows Terminal could not be started\. .*ENOENT: wt\.exe\. Nothing was copied\. Use this: claude/)
  state.files = state.files.filter(file => !file.endsWith('claude.exe'))
  await ui.press({ key: 'session' })
  expect(state.toasts.at(-1)).toContain('claude was not found in PATH')
  state.files = state.files.filter(file => file !== slashes(TREE))
  await ui.press({ key: 'session' })
  expect(state.toasts.at(-1)).toContain('folder is gone')
  expect(state.copied).toEqual(Array(6).fill(`claude --resume ${ID}`))
  expect(tabs(state)).toHaveLength(4)
  await ui.unmount()
})

const SCRIPT = ['C:\\Windows\\System32\\cmd.exe', '/d', '/c', 'set', 'NoDefaultCurrentDirectoryInExePath=1&&', 'call']

const SCRIPTS = [['copilot', `${NPM}/copilot.cmd`, '--resume'], ['claude', `${NPM}/claude.cmd`, '--resume'], ['codex', `${NPM}/codex.bat`, 'resume']] as const
for (const [harness, file, resume] of SCRIPTS) {
  test(`a script of ${harness} is run by its full path, without a look in the folder of the worker`, async ($, on) => {
    const base = terminals()
    const files = [...(base.files ?? []).filter(name => !/(claude|codex|copilot)\.(exe|cmd)$/.test(name)), file]
    const state = world(on, { board: board([worker('one', 'Idle', { address: ID, backend: 'managed', harness, workspace: TREE })]) }, { ...base, files })
    await start($, state)
    const ui = await pane($)
    await ui.press({ key: 'worker:one' })
    await ui.press({ key: 'session' })
    expect(tabs(state).at(-1)?.slice(5)).toEqual(['-d', TREE, ...SCRIPT, file.replaceAll('/', '\\'), resume, ID])
    expect(state.copied).toEqual([])
    await ui.unmount()
  })
}

test('the program wins over the script of the same folder, and the first folder over the next', async ($, on) => {
  const base = terminals()
  const state = world(on, { board: board([worker('one', 'Idle', { address: ID })]) }, { ...base, files: [...(base.files ?? []), `${NPM}/claude.exe`, `${NPM}/claude.cmd`] })
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'worker:one' })
  await ui.press({ key: 'session' })
  expect(tabs(state)[0]?.slice(-3)).toEqual([`${NPM}/claude.exe`.replaceAll('/', '\\'), 'attach', '0123abcd'])
  await ui.unmount()
})

test('a script in a folder whose name means something to the command interpreter is not run', async ($, on) => {
  const base = terminals()
  const state = world(on, { board: board([worker('one', 'Idle', { address: ID })]) }, {
    ...base, env: { ...base.env, PATH: 'C:\\a&calc;C:\\%x%' }, files: ['C:/Users/me/.claude/skills/project-coordinator/scripts/coordinator/__main__.py', `${PYTHON}/pythonw.exe`, `${PYTHON}/python313.dll`, 'C:/a&calc/claude.cmd', 'C:/%x%/claude.cmd'],
  })
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'worker:one' })
  await ui.press({ key: 'session' })
  expect(tabs(state)).toEqual([])
  expect(state.toasts.at(-1)).toContain('claude was not found in PATH')
  await ui.unmount()
})

test('Claude Code is found where its installer puts it when that folder is not in PATH', async ($, on) => {
  const base = terminals()
  const files = [...(base.files ?? []).filter(name => !name.endsWith('claude.exe')), 'C:/Users/me/.local/bin/claude.exe']
  const state = world(on, { board: board([worker('one', 'Idle', { address: ID })]) }, { ...base, files })
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'worker:one' })
  await ui.press({ key: 'session' })
  expect(tabs(state)[0]?.slice(-3)).toEqual(['C:\\Users\\me\\.local\\bin\\claude.exe', 'attach', '0123abcd'])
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
  const runs = state.runs.length
  for (const key of ['pull', 'ask', 'resolve']) await ui.press({ key })
  expect(state.runs).toHaveLength(runs)
  await ui.press({ key: 'copy' })
  expect(state.copied).toEqual([])
  expect(state.prompts).toEqual([])
  await ui.unmount()
})

test('a missing or outdated skill is explained by /workers', async ($, on) => {
  const state = world(on, "argument action: invalid choice: 'workers' (choose from doctor)")
  await start($, state)
  expect((await typeWorkers($)).text).toContain('too old')
  state.files = []
  expect((await typeWorkers($)).text).toContain('was not found')
})

const PROJECT = '/home/me/.claude/projects/-home-me-tree'
const LOG = `${PROJECT}/${ID}.jsonl`

/** One part of an API response of Opus 5.6: a million input tokens cost $4. */
function response(id: string, minute: number, inputTokens: number, model = 'claude-opus-5-6') {
  const usage = { input_tokens: inputTokens, output_tokens: 0, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }
  return `${JSON.stringify({ type: 'assistant', timestamp: `2026-12-22T11:${minute}:00.000Z`, message: { id, model, usage } })}\n`
}
const total = (usd: number) => `${JSON.stringify({ type: 'cost-state', totalCostUSD: usd })}\n`

/** The cost that the details of worker "one" show, after one more look at the files. */
async function shownCost($: Engine, state: World) {
  await state.clock.advance(5000)
  await state.clock.settle()
  const ui = await pane($)
  await ui.press({ key: 'worker:one' })
  const line = (await words(ui)).split('\n').find(words => words.startsWith('Cost: '))
  await ui.press({ key: 'back' })
  await ui.unmount()
  return line?.slice('Cost: '.length)
}

let sessions = 0
/** A new session ID, because the mod remembers what it read of each. */
const newId = () => `0123abcd-1111-4222-8333-${String(sessions += 1).padStart(12, '0')}`

test('the cost follows a running session without a process, and counts each response once', async ($, on) => {
  const id = newId()
  const log = LOG.replace(ID, id)
  const state = world(on, { board: board([worker('one', 'Active', { address: id, workspace: '/home/me/tree' })]) })
  state.texts[log] = `{"type":"user","text":"\u00e9\u20ac\ud83d\ude00"}\n${response('a', 10, 1e6)}${response('a', 10, 1e6)}`
  await start($, state)
  expect(await shownCost($, state)).toBe('$4.00, estimated')
  const [runs, known] = [state.runs.length, new TextEncoder().encode(state.texts[log]).length]
  const next = response('b', 11, 5e5)
  state.texts[log] += next.slice(0, 40)
  expect(await shownCost($, state)).toBe('$4.00, estimated')
  state.texts[log] += next.slice(40)
  expect(await shownCost($, state)).toBe('$6.00, estimated')
  expect(state.reads.at(-1)?.offset).toBe(known)
  expect(state.runs).toHaveLength(runs)
  const ui = await pane($, 54)
  expect((await ui.find({ key: 'worker:one' }))?.text).toContain('$6.00')
  await ui.unmount()
})

test("Claude Code's own total replaces what it covers, subagents included", async ($, on) => {
  const id = newId()
  const log = LOG.replace(ID, id)
  const state = world(on, { board: board([worker('one', 'Idle', { address: id, backend: 'managed' })]) })
  state.texts[log] = response('a', 10, 1e6) + response('b', 20, 1e6) + total(9) + response('c', 30, 1e6)
  state.texts[`${PROJECT}/${id}/subagents/agent-1.jsonl`] = response('d', 15, 1e6) + response('f', 25, 1e6) + response('e', 31, 1e6)
  await start($, state)
  expect(await shownCost($, state)).toBe('$17.00, estimated')
})

test('a model without a known price adds a plus, or shows its tokens when there is nothing else', async ($, on) => {
  const [id, other] = [newId(), newId()]
  const state = world(on, { board: board([worker('one', 'Idle', { address: id }), worker('two', 'Idle', { address: other })]) })
  state.texts[LOG.replace(ID, id)] = response('a', 10, 1e6) + response('b', 11, 1e6, 'claude-next-9')
  state.texts[LOG.replace(ID, other)] = response('a', 10, 1.25e6, 'claude-next-9')
  await start($, state)
  expect(await shownCost($, state)).toBe('$4.00+, estimated')
  const ui = await pane($, 54)
  expect((await ui.find({ key: 'worker:two' }))?.text).toContain('1.3M tok')
  await ui.unmount()
})

test('a Codex worker shows the tokens of its thread', async ($, on) => {
  const id = '019b4888-1c00-7222-8333-444444444444'
  const day = new Date(parseInt('019b48881c00', 16)).toISOString().slice(0, 10).replaceAll('-', '/')
  const state = world(on, { board: board([worker('one', 'Idle', { address: id, backend: 'managed', harness: 'codex' })]) })
  const used = (tokens: number) => `${JSON.stringify({ type: 'event_msg', payload: { type: 'token_count', info: { total_token_usage: { total_tokens: tokens } } } })}\n`
  state.texts[`/home/me/.codex/sessions/${day}/rollout-x-${id}.jsonl`] = used(900) + used(26_505)
  await start($, state)
  expect(await shownCost($, state)).toBe('27k tok')
})

test('a transcript that was written anew is counted anew, and one that cannot be read is marked', async ($, on) => {
  const id = newId()
  const log = LOG.replace(ID, id)
  const state = world(on, { board: board([worker('one', 'Idle', { address: id })]) })
  state.texts[log] = response('a', 10, 1e6) + response('b', 11, 1e6)
  await start($, state)
  expect(await shownCost($, state)).toBe('$8.00, estimated')
  state.texts[log] = response('c', 12, 5e5)
  expect(await shownCost($, state)).toBe('$2.00, estimated')
  delete state.texts[log]
  expect(await shownCost($, state)).toBe('$2.00…, estimated')
})

test('an address that is the name of an object method draws', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Idle', { address: 'constructor' }), worker('two', 'Idle', { address: 'toString' })]) })
  await start($, state)
  expect(await shownCost($, state)).toBe('Not available')
})

test('a response that is repeated after the total counts once', async ($, on) => {
  const id = newId()
  const state = world(on, { board: board([worker('one', 'Idle', { address: id })]) })
  state.texts[LOG.replace(ID, id)] = response('a', 10, 1e6) + total(4) + response('a', 10, 1e6) + response('a', 20, 1e6)
  await start($, state)
  expect(await shownCost($, state)).toBe('$4.00, estimated')
})

test('a long history is read in parts, and a line too long for one read is passed over', async ($, on) => {
  const id = newId()
  const state = world(on, { board: board([worker('one', 'Idle', { address: id })]) })
  state.texts[LOG.replace(ID, id)] = `${response('a', 10, 1e6)}{"text":"${'€'.repeat(3 << 20)}"}\n${response('b', 11, 1e6)}`
  await start($, state)
  for (let look = 0; look < 4; look += 1) await shownCost($, state)
  expect(await shownCost($, state)).toBe('$8.00, estimated')
  expect(Math.max(...state.reads.map(read => read.length))).toBe(4 << 20)
})

test('no cost is made up for a worker whose history is not there', async ($, on) => {
  const state = world(on, {
    board: board([worker('one', 'Idle', { address: newId() }), worker('two', 'Idle', { address: newId(), backend: 'managed', harness: 'copilot' })]),
  })
  await start($, state)
  expect(await shownCost($, state)).toBe('None found')
  const ui = await pane($)
  await ui.press({ key: 'worker:two' })
  expect(await words(ui)).toContain('Not available')
  await ui.press({ key: 'back' })
  await ui.unmount()
})

test('prices cover caching, fast mode, long prompts, and web searches', async () => {
  const usage = { input_tokens: 12, output_tokens: 166, cache_read_input_tokens: 0, cache_creation_input_tokens: 78_398, cache_creation: { ephemeral_1h_input_tokens: 37_904 } }
  expect(price('claude-haiku-5-5', usage)?.toFixed(8)).toBe('0.01272675')
  expect(price('claude-haiku-5-5', { input_tokens: 100_001 })?.toFixed(6)).toBe('0.050001')
  expect(price('claude-opus-5-6', { output_tokens: 1e6, speed: 'fast' })).toBe(40)
  expect(price('claude-haiku-4-5-20251001', { cache_read_input_tokens: 1e6, server_tool_use: { web_search_requests: 2 } })?.toFixed(2)).toBe('0.12')
  expect(price('claude-opus-5-6', { input_tokens: 1e6, inference_geo: 'us' })?.toFixed(2)).toBe('4.40')
  expect(price('constructor', { input_tokens: 1 })).toBeNull()
  expect([0.004, 2.444, 123.4].map(dollars)).toEqual(['<$0.01', '$2.44', '$123'])
  expect([0, 950, 26_505, 999_600].map(amount)).toEqual(['', '950 tok', '27k tok', '1.0M tok'])
})

test('the workers come before the lines of other mods, whose order stays', async ($, on) => {
  const row = (plugin: string) => ({ plugin, tree: { type: 'Text', props: {}, children: [plugin] } })
  let drawn: string[] = []
  on('ui.render', { component: 'AbovePromptList' }, (_, e, next) => {
    drawn = e.props.rows.map(found => found.plugin)
    return next(e)
  })
  const ui = await $.ui.mount({
    plugin: 'coordinator-workers', surface: 'terminal', component: 'AbovePromptList',
    props: {
      rows: ['usage-status', 'coordinator-workers', 'other'].map(row), hasSurvey: false, isCollapsed: false, isWorking: false,
      maxRows: 10, bodyColumns: 120, scroll: SCROLL, view: {},
    },
  } as never)
  expect(drawn).toEqual(['coordinator-workers', 'usage-status', 'other'])
  await ui.unmount()
})

const MINUTE = 60_000

/** A session whose main conversation has this many tokens, and what was asked of its compaction. */
function measured(on: On, tokens: number, ttl: '5m' | '1h' = '1h') {
  const state = { tokens, ttl, limit: 367_000, isDenied: false, expiresAt: 0, compactions: [] as string[], refusal: '', isBroken: false }
  const figures = () => ({
    context: { tokens: state.tokens, window: 1_000_000 }, rateLimits: [],
    promptCache: { isWarm: true, ttl: state.ttl, expiresAt: state.expiresAt },
  })
  on('session.usage', (_, e) => {
    const { context, ...others } = figures()
    if (state.isDenied) return { deny: 'no figures' } as never
    const breakdown = e.breakdown && { autoCompactThreshold: state.limit, isAutoCompactEnabled: true }
    return { value: { startedAt: NOW, ...others, context: { ...context, ...(breakdown ? { breakdown } : {}) } } } as never
  })
  on('session.measure', (_, e) => ({ changed: e.changed }))
  on('session.compact', (_, e) => {
    if (state.isBroken) throw new Error('no compaction now')
    if (state.refusal) return { skip: state.refusal }
    state.compactions.push(e.instructions ?? '')
    return { messages: [{ role: 'user', text: 'Summary', toolUses: [] }] }
  })
  /** A request to the model, which renews the cache. */
  const request = async ($: Engine, clock: MockClock) => {
    state.expiresAt = clock.now() + (state.ttl === '1h' ? 60 : 5) * MINUTE
    await $.session.measure({ ...figures(), changed: ['promptCache'] } as never)
  }
  return { state, request }
}

test('an idle coordinator is compacted shortly before its cache expires, also when no app shows it', async ($, on) => {
  const state = world(on, { board: board([]), other_projects: ['side'] }, { surface: null })
  const { state: session, request } = measured(on, 100_000)
  await start($, state)
  await request($, state.clock)
  await state.clock.advance(30 * MINUTE)
  await request($, state.clock)
  await state.clock.advance(49 * MINUTE)
  expect(session.compactions).toEqual([])
  expect(helperRuns(state)).toBe(0)
  await state.clock.advance(2 * MINUTE)
  expect(session.compactions.length).toBe(1)
  expect(session.compactions[0]).toContain('"demo" and "side"')
  await state.clock.advance(120 * MINUTE)
  expect(session.compactions.length).toBe(1)
})

test('the expiry that Claude Code reports decides, so a short cache is compacted sooner', async ($, on) => {
  const state = world(on, { board: board([]) })
  const { state: session, request } = measured(on, 150_000, '5m')
  await start($, state)
  await request($, state.clock)
  await state.clock.advance(4 * MINUTE)
  expect(session.compactions).toEqual([])
  await state.clock.advance(15_000)
  expect(session.compactions.length).toBe(1)
  // Another session takes the board over, or it cannot be read, while the panel still shows it.
  for (const answer of [{ board: null }, { board: null, unreadable: ['demo'] }, 'Coordinator error: locked']) {
    await request($, state.clock)
    state.answer = answer
    await state.clock.advance(5 * MINUTE)
    expect(session.compactions.length).toBe(1)
  }
  expect(['1h', '15m', '5m', '2m', 'new'].map(ttl => leadMs(ttl) / 1000)).toEqual([600, 150, 50, 45, 45])
})

for (const early of [1, 4, 400]) {
  test(`a timer that fires ${early} ms early still compacts, once`, async ($, on) => {
    on('clock.after', { ms: 50 * MINUTE }, (_, e, next) => next({ ...e, ms: e.ms - early }))
    const state = world(on, { board: board([]) }, { surface: null })
    const { state: session, request } = measured(on, 142_000)
    await start($, state)
    await request($, state.clock)
    await state.clock.advance(51 * MINUTE)
    expect(session.compactions.length).toBe(1)
    await state.clock.advance(60 * MINUTE)
    expect(session.compactions.length).toBe(1)
  })
}

test('without a terminal, as in VS Code, the command compacts, and what it prints is the reason why not', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) }, { surface: 'vscode', isOpen: true })
  on('ui.log', () => ({ value: undefined }))
  const { state: session, request } = measured(on, 142_000, '5m')
  const commands: string[] = []
  let printed: string | undefined = 'Not enough messages to compact.'
  on('command.run', { command: 'compact' }, (_, e) => {
    commands.push(e.args)
    return printed === undefined ? {} : { text: printed }
  })
  await $.session.start({ cwd: '/work', surface: 'vscode', isInteractive: false } as never)
  await state.clock.settle()
  const ui = await editorPane($)
  await request($, state.clock)
  await state.clock.advance(256_000)
  expect(commands.length).toBe(1)
  expect(commands[0]).toContain('"demo"')
  expect(await words(ui)).toContain('Not Compacted: now · Not enough messages to compact.')
  printed = undefined
  await request($, state.clock)
  await state.clock.advance(256_000)
  expect(commands.length).toBe(2)
  expect(await words(ui)).not.toContain('Not Compacted')
  expect(session.compactions).toEqual([])
  await ui.unmount()
})

for (const what of ['a message came first', 'the expiry moved', 'the user compacted first', 'the cache is gone', 'the size cannot be read'] as const) {
  test(`a command that waited for a turn is dropped when ${what}`, async ($, on) => {
    const state = world(on, { board: board([worker('one', 'Active')]) }, { surface: 'vscode', isOpen: true })
    on('ui.log', () => ({ value: undefined }))
    const { state: session, request } = measured(on, 142_000, '5m')
    let skip: string | undefined
    on('command.run', { command: 'compact' }, async (_, e) => {
      if (what === 'a message came first') await request($, state.clock)
      if (what === 'the expiry moved') session.expiresAt += 5 * MINUTE
      if (what === 'the user compacted first') session.tokens = 900
      if (what === 'the cache is gone') session.expiresAt = state.clock.now()
      if (what === 'the size cannot be read') session.isDenied = true
      skip = (await $.session.compact({ trigger: 'manual', instructions: e.args, messages: [{ role: 'user', text: 'Hello', toolUses: [] }] })).skip
      session.isDenied = false
      return { text: skip }
    })
    await $.session.start({ cwd: '/work', surface: 'vscode', isInteractive: false } as never)
    await state.clock.settle()
    const ui = await editorPane($)
    await request($, state.clock)
    await state.clock.advance(256_000)
    expect(session.compactions).toEqual([])
    const reason = { 'the cache is gone': 'expired', 'the size cannot be read': 'could not be read' }[what as string]
    expect(skip).toContain(reason ?? 'came first')
    if (reason) expect(await words(ui)).toContain('Not Compacted: ')
    else expect(await words(ui)).not.toContain('Not Compacted')
    await ui.unmount()
  })
}

for (const what of ['message', 'compaction']) test(`an attempt that fails after a newer ${what} leaves no reason`, async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) }, { isOpen: true })
  on('ui.log', () => ({ value: undefined }))
  const { state: session, request } = measured(on, 142_000, '5m')
  await start($, state)
  const ui = await pane($, 54)
  await request($, state.clock)
  await state.clock.advance(245_000)
  Object.assign(state, { delay: 5000, answer: 'Coordinator error: locked' })
  await state.clock.advance(6000)
  if (what === 'message') await request($, state.clock)
  else await $.session.compact({ trigger: 'manual', instructions: 'mine', messages: [{ role: 'user', text: 'Hello', toolUses: [] }] })
  await state.clock.advance(12_000)
  expect(session.compactions).toEqual(what === 'message' ? [] : ['mine'])
  expect(await words(ui)).not.toContain('Not Compacted')
  await ui.unmount()
})

test('an expiry that moved without a word sets the timer again, also while the helper runs', async ($, on) => {
  const state = world(on, { board: board([]) }, { surface: null })
  const { state: session, request } = measured(on, 142_000)
  await start($, state)
  await request($, state.clock)
  session.expiresAt += 5 * MINUTE
  await state.clock.advance(54 * MINUTE)
  expect(session.compactions).toEqual([])
  expect(helperRuns(state)).toBe(0)
  state.delay = 5000
  await state.clock.advance(MINUTE + 1000)
  expect(helperRuns(state)).toBe(1)
  session.expiresAt += 5 * MINUTE
  await state.clock.advance(4 * MINUTE)
  expect(session.compactions).toEqual([])
  await state.clock.advance(2 * MINUTE)
  expect(session.compactions.length).toBe(1)
  expect(helperRuns(state)).toBe(2)
})

test('the panel says why an idle compaction did not happen, until one does', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) }, { isOpen: true })
  const logged: string[] = []
  on('ui.log', (_, e) => {
    logged.push(`${e.to}: ${e.text}`)
    return { value: undefined }
  })
  const { state: session, request } = measured(on, 142_000, '5m')
  await start($, state)
  const ui = await pane($, 54)
  const attempt = async () => {
    await request($, state.clock)
    await state.clock.advance(256_000)
    return words(ui)
  }
  session.refusal = 'a hook said no'
  expect(await attempt()).toContain('Not Compacted: now · a hook said no')
  expect(logged).toEqual(['debug: Idle compaction did not happen: a hook said no'])
  await state.clock.advance(3 * MINUTE)
  expect(await words(ui)).toContain('Not Compacted: 3m · a hook said no')
  // It outlasts the next message, with which the user may ask about it.
  await request($, state.clock)
  await state.clock.advance(6000)
  expect(await words(ui)).toContain('in 4m if idle')
  expect(await words(ui)).toContain('Not Compacted: 3m')
  session.isBroken = true
  const afterError = await attempt()
  expect(afterError).toContain('Not Compacted: now')
  expect(afterError).not.toContain('a hook said no')
  state.answer = 'Coordinator error: locked'
  expect(await attempt()).toContain('Coordinator error: locked')
  state.answer = { board: null, unreadable: ['demo'] }
  expect(await attempt()).toContain('The board could not be read.')
  state.answer = { board: board([worker('one', 'Active')]) }
  await request($, state.clock)
  session.expiresAt = state.clock.now() + 259_000 // The timer comes too late, such as after the computer slept.
  await state.clock.advance(256_000)
  expect(await words(ui)).toContain('The prompt cache had expired, or was about to.')
  Object.assign(session, { refusal: '', isBroken: false })
  await $.session.compact({ trigger: 'manual', instructions: 'mine', messages: [{ role: 'user', text: 'Hello', toolUses: [] }] })
  await state.clock.advance(6000)
  expect(await words(ui)).not.toContain('Not Compacted')
  expect(session.compactions).toEqual(['mine'])
  await ui.unmount()
})

test('a small conversation and other sessions are left alone', async ($, on) => {
  const state = world(on, { board: board([]) }, { surface: null })
  const { state: session, request } = measured(on, 99_999)
  await start($, state)
  await request($, state.clock)
  await state.clock.advance(61 * MINUTE)
  expect(helperRuns(state)).toBe(0)
  session.tokens = 300_000
  write(state, { board: null })
  await request($, state.clock)
  await state.clock.advance(61 * MINUTE)
  expect(helperRuns(state)).toBe(1)
  state.boards = []
  await request($, state.clock)
  await state.clock.advance(61 * MINUTE)
  expect(helperRuns(state)).toBe(1)
  expect(session.compactions).toEqual([])
})

test('nothing is compacted once the cache is gone, or after a message that came while the helper ran', async ($, on) => {
  const state = world(on, { board: board([]) }, { surface: null })
  const { state: session, request } = measured(on, 200_000)
  await start($, state)
  await request($, state.clock)
  session.expiresAt = 0 // The computer slept past the expiry before the timer ran.
  await state.clock.advance(51 * MINUTE)
  expect(session.compactions).toEqual([])
  state.delay = 5000
  await request($, state.clock)
  await state.clock.advance(50 * MINUTE + 1000)
  await request($, state.clock)
  await state.clock.advance(10_000)
  expect(session.compactions).toEqual([])
})

test('0 turns the compaction off', { options: { compactFrom: 0 } }, async ($, on) => {
  const state = world(on, { board: board([]) }, { surface: null })
  const { state: session, request } = measured(on, 300_000)
  await start($, state)
  await request($, state.clock)
  await state.clock.advance(61 * MINUTE)
  expect(session.compactions).toEqual([])
})

for (const surface of ['terminal', 'vscode'] as const) {
  test(`${surface}: the panel shows how full the coordinator is and when it is compacted next`, async ($, on) => {
    const state = world(on, { board: board([worker('one', 'Active')]) }, { surface, isOpen: true })
    const { state: session, request } = measured(on, 142_000)
    await start($, state)
    await request($, state.clock)
    await state.clock.advance(MINUTE)
    const ui = surface === 'vscode' ? await editorPane($) : await pane($, 54)
    expect(await words(ui)).toContain('142k of 1.0M (14%)')
    expect(await words(ui)).toContain('in 49m if idle · at 367k')
    await state.clock.advance(5 * MINUTE)
    expect(await words(ui)).toContain('in 44m if idle')
    await request($, state.clock)
    await state.clock.advance(6000)
    expect(await words(ui)).toContain('in 49m if idle')
    session.tokens = 20_000
    await request($, state.clock)
    await state.clock.advance(6000)
    expect(await words(ui)).toContain('at 367k · when idle from 100k')
    // The user can change the limit without a turn.
    session.limit = 180_000
    await state.clock.advance(6000)
    expect(await words(ui)).toContain('at 180k · when idle from 100k')
    await ui.unmount()
  })
}

test('every state of the context has its words', () => {
  const say = (more: { tokens?: number; limit?: number; isOff?: boolean; left?: number | null; idle?: number }, from = 100_000) => {
    const { tokens, limit, isOff, left, idle } = { tokens: 142_000, limit: 167_000, left: 30, ...more }
    const context = { tokens, window: 200_000, breakdown: { autoCompactThreshold: limit, isAutoCompactEnabled: !isOff } }
    const promptCache = left === null ? undefined : { isWarm: left > 0, ttl: '1h', expiresAt: NOW + left * MINUTE }
    const found = contextLines({ context, promptCache } as never, from, idle === undefined ? null : NOW + idle * MINUTE, NOW)
    return `${found.size}|${found.isExpired ? 'expired' : ''}|${found.next}`
  }
  expect(say({ idle: 20 })).toBe('142k of 200k (71%)||in 20m if idle · at 167k')
  expect(say({ idle: 0.5 })).toBe('142k of 200k (71%)||in under 1m if idle · at 167k')
  expect(say({ idle: 0 })).toBe('142k of 200k (71%)||now if idle · at 167k')
  expect(say({})).toBe('142k of 200k (71%)||at 167k')
  expect(say({ left: 0.1 })).toBe('142k of 200k (71%)||at 167k')
  expect(say({ left: 0 })).toBe('142k of 200k (71%)|expired|at 167k')
  expect(say({ tokens: 50_000 })).toBe('50k of 200k (25%)||at 167k · when idle from 100k')
  expect(say({ tokens: undefined, left: 0 })).toBe('known after the next response||at 167k · when idle from 100k')
  expect(say({ limit: undefined, isOff: true }, 0)).toBe('142k of 200k (71%)||automatic is off')
  // Before the first response, Claude Code names a limit that does not hold.
  expect(say({ tokens: undefined, left: null, limit: 967_000 })).toBe('known after the next response||when idle from 100k')
})

test('an idle compaction that did not happen is no longer announced, and unreadable figures go away', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) }, { isOpen: true })
  const { state: session, request } = measured(on, 142_000, '5m')
  await start($, state)
  await request($, state.clock)
  await state.clock.advance(MINUTE)
  const ui = await pane($, 54)
  expect(await words(ui)).toContain('if idle')
  state.answer = 'Coordinator error: locked'
  await state.clock.advance(3.5 * MINUTE)
  expect(session.compactions).toEqual([])
  expect(await words(ui)).toContain('at 367k')
  expect(await words(ui)).not.toContain('if idle')
  await state.clock.advance(MINUTE)
  expect(await words(ui)).toContain('Cache Expired')
  session.isDenied = true
  await state.clock.advance(6000)
  expect(await words(ui)).not.toContain('Context:')
  await ui.unmount()
})

test('the time of an idle compaction does not carry over to another session', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) }, { isOpen: true })
  const { state: session, request } = measured(on, 142_000, '5m')
  await start($, state)
  await request($, state.clock)
  await state.clock.advance(6000)
  const ui = await pane($, 54)
  expect(await words(ui)).toContain('if idle')
  state.session = OTHER
  await $.session.load({} as never)
  await state.clock.advance(6000)
  expect(await words(ui)).toContain('at 367k')
  expect(await words(ui)).not.toContain('if idle')
  await state.clock.advance(5 * MINUTE)
  expect(session.compactions).toEqual([])
  await ui.unmount()
})

test('VS Code: a click right after the context lines appeared resolves nobody', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Idle')]) }, { surface: 'vscode', isOpen: true })
  const { state: session } = measured(on, 142_000)
  session.isDenied = true
  await start($, state)
  const ui = await editorPane($)
  expect(await words(ui)).not.toContain('Context:')
  await state.clock.advance(6000)
  session.isDenied = false
  await state.clock.advance(4100) // The look comes every 5 seconds.
  expect(await words(ui)).toContain('Context:')
  const before = state.runs.length
  await ui.press({ key: 'resolve:one' })
  expect(state.runs.length).toBe(before)
  await state.clock.advance(1000)
  await ui.press({ key: 'resolve:one' })
  expect(state.runs.length).toBeGreaterThan(before)
  await ui.unmount()
})
