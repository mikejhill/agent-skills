import { expect, mock, test } from 'claude-code/testing'
import type { Engine, MockClock } from 'claude-code/testing'
import type { CommandRunInput, On } from 'claude-code'

import type { Board, Worker } from '../types'

const SESSION = '5e551011-aaaa-4bbb-8ccc-000000000001'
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
  return { project: 'demo', groups, resolved: 0, ...more }
}

type World = {
  /** What the helper prints: a board answer, or a failure with this text on standard error. */
  answer: { board: Board | null; unreadable?: string[] } | string
  session: string
  surface: 'terminal' | 'desktop'
  platform: 'linux' | 'windows' | 'macos'
  files: string[]
  runs: string[][]
  live: number
  mostLive: number
  delay: number
  toasts: string[]
  copied: string[]
  prompts: { text: string; asUser?: boolean; consent?: string }[]
  isOpen: boolean
  openerExit: number
  clock: MockClock
}

/** Stands for the engine and the helper beneath the mod. */
function world(on: On, answer: World['answer'], more: Partial<World> = {}): World {
  const state: World = {
    answer, session: SESSION, surface: 'terminal', platform: 'linux', files: [`${HELPER}/__main__.py`], runs: [], live: 0,
    mostLive: 0, delay: 0, toasts: [], copied: [], prompts: [], isOpen: false, openerExit: 0,
    clock: mock.clock(on, { now: NOW }), ...more,
  }
  mock.env(on, { HOME: '/home/me' })
  on('session.id', () => ({ value: state.session }))
  on('session.surface', () => ({ value: state.surface }))
  on('session.info', () => ({ value: { transcriptPath: '', platform: state.platform } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  // Only the engine can answer with a session. The mod looks again whatever the answer.
  on('session.load', () => ({ skip: 'stand-in' }))
  on('turn.complete', () => ({ text: '' }))
  on('command.register', () => ({ value: { command: 'workers' } }))
  on('fs.exists', (_, e) => ({ value: state.files.some(file => e.path.replaceAll('\\', '/').endsWith(file)) }))
  on('process.run', async (_, e) => {
    const argv = [...e.argv]
    state.runs.push(argv)
    if (!argv.includes('workers')) return { value: result(state.openerExit) }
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
  on('ui.open', () => {
    state.isOpen = true
    return { value: { isPlaced: true } }
  })
  on('ui.close', () => {
    state.isOpen = false
    return { value: undefined }
  })
  on('ui.panes', () => ({
    value: state.isOpen ? [{ id: 'workers', title: 'Workers', isShown: true, isFocused: true, isPlaced: true }] : [],
  }))
  on('prompt.submit', (_, e) => {
    state.prompts.push(e as World['prompts'][number])
    return { text: e.text }
  })
  return state
}

function result(exitCode: number, stdout = '', stderr = '') {
  return { exitCode, stdout, stderr, isStdoutTruncated: false, isStderrTruncated: false }
}

const helperRuns = (state: World) => state.runs.filter(argv => argv.includes('workers')).length

async function start($: Engine, state: World) {
  await $.session.start({ cwd: '/work', surface: state.surface, isInteractive: true })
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

function pane($: Engine, bodyColumns = 100) {
  return $.ui.mount({
    plugin: 'coordinator-workers', surface: 'terminal', component: 'Pane', requestId: 'workers',
    props: { title: 'Workers', isFocused: true, bodyColumns, placement: 'dock', scroll: SCROLL, view: {} },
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
  expect(text).toContain('does not coordinate')
  expect(state.isOpen).toBe(false)
  await ui.unmount()
})

test('the helper is asked about this session, as separate arguments', async ($, on) => {
  const state = world(on, { board: null })
  await start($, state)
  expect(state.runs).toEqual([['python3', '-B', HELPER, 'workers', SESSION]])
})

test('a board created in a turn shows up after it', async ($, on) => {
  const state = world(on, { board: null })
  await start($, state)
  const ui = await band($)
  state.answer = { board: board([worker('one', 'Active')]) }
  await $.turn.complete({ reason: 'answer', answer: '', text: '', durationMs: 1 } as never)
  await state.clock.settle()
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

test('only resolved workers: no band', async ($, on) => {
  const state = world(on, { board: board([], { resolved: 3 }) })
  await start($, state)
  const ui = await band($)
  expect(await words(ui)).not.toContain('Workers')
  await state.clock.advance(60_000)
  expect(helperRuns(state)).toBe(1)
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

test('polls every 5 seconds, never twice at once', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  const ui = await band($)
  await state.clock.advance(15_000)
  expect(helperRuns(state)).toBe(4)
  state.delay = 12_000
  await state.clock.advance(60_000)
  expect(state.mostLive).toBe(1)
  await ui.unmount()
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
    state.answer = bad as World['answer']
    await state.clock.advance(5000)
    expect(await words(ui)).toContain('1 Working')
    expect(await words(ui)).toContain('Not Updating')
    state.answer = good
    await state.clock.advance(5000)
    expect(await words(ui)).not.toContain('Not Updating')
  }
  await ui.unmount()
})

test('a board that is gone takes the band and the pane with it', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  await typeWorkers($)
  expect(state.isOpen).toBe(true)
  state.answer = { board: null }
  await state.clock.advance(5000)
  expect(state.isOpen).toBe(false)
})

test('/clear and resume follow the session', async ($, on) => {
  const state = world(on, { board: board([worker('one', 'Active')]) })
  await start($, state)
  const ui = await band($)
  state.session = '5e551011-aaaa-4bbb-8ccc-000000000002'
  state.answer = { board: null }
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
    state.answer = { board: board([worker('one', 'Blocked'), worker('two', status)]) }
    await state.clock.advance(15_000)
    expect(state.toasts).toEqual([`two ${words}: Note of two`])
  }
  state.toasts.length = 0
  state.answer = { board: board([worker('one', 'Idle'), worker('two', 'Idle')]) }
  await state.clock.advance(5000)
  expect(state.toasts).toEqual([])
  state.answer = { board: board([worker('one', 'Lost'), worker('two', 'Review')]) }
  await state.clock.advance(5000)
  expect(state.toasts).toEqual(['2 workers need you: one (Lost), two (Review)'])
})

test('the list shows every worker with its flags, wide and narrow', async ($, on) => {
  const workers = [
    ...STATUSES.map(status => worker(status.toLowerCase(), status)),
    worker('old', 'Idle', { stale: true, updated: '2026-12-10 12:00:00', undelivered: 2, pr: 'https://github.com/o/r/pull/12' }),
  ]
  const state = world(on, { board: board(workers) })
  await start($, state)
  for (const columns of [100, 40]) {
    const ui = await pane($, columns)
    const buttons = await ui.findAll({ type: 'Button' })
    expect(buttons).toHaveLength(workers.length)
    const old = buttons.find(button => button.text.startsWith('old'))
    expect(old?.text).toMatch(/Idle\s+12d\s+#12/)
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
  const open = board([worker('one', 'Active')], { resolved: 1 })
  const state = world(on, { board: open })
  await start($, state)
  const ui = await pane($)
  expect(await ui.find({ key: 'worker:done' })).toBeUndefined()
  state.answer = { board: { ...open, resolved_workers: [worker('done', 'Resolved')] } }
  await ui.press({ key: 'resolved' })
  expect(state.runs.at(-1)).toContain('--resolved')
  expect(await ui.find({ key: 'worker:done' })).toBeDefined()
  await ui.press({ key: 'resolved' })
  expect(await ui.find({ key: 'worker:done' })).toBeUndefined()
  await ui.unmount()
})

test('actions open the pull request, copy attach, and ask in a visible prompt', async ($, on) => {
  const url = 'https://github.com/o/r/pull/7'
  const address = '0123abcd-1111-4222-8333-444444444444'
  const state = world(on, { board: board([worker('one', 'Review', { pr: url, address })]) }, { platform: 'windows' })
  await start($, state)
  const ui = await pane($)
  await ui.press({ key: 'worker:one' })
  await ui.press({ key: 'pull' })
  expect(state.runs.at(-1)).toEqual(['rundll32.exe', 'url.dll,FileProtocolHandler', url])
  await ui.press({ key: 'attach' })
  expect(state.copied).toEqual(['claude attach 0123abcd'])
  await ui.press({ key: 'ask' })
  expect(state.prompts).toHaveLength(1)
  expect(state.prompts[0]?.text).toContain('worker "one"')
  state.openerExit = 1
  await ui.press({ key: 'pull' })
  expect(state.copied.at(-1)).toBe(url)
  await ui.unmount()
})

test('attach is offered for native Claude workers only', async ($, on) => {
  const address = '0123abcd-1111-4222-8333-444444444444'
  const state = world(on, {
    board: board([worker('one', 'Idle', { address, backend: 'managed' }), worker('two', 'Idle', { address: '0123abcd & calc' })]),
  })
  await start($, state)
  for (const name of ['one', 'two']) {
    const ui = await pane($)
    await ui.press({ key: `worker:${name}` })
    expect(await ui.find({ key: 'back' })).toBeDefined()
    expect(await ui.find({ key: 'attach' })).toBeUndefined()
    await ui.press({ key: 'back' })
    await ui.unmount()
  }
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
  for (const key of ['pull', 'ask', 'attach']) expect(await ui.find({ key })).toBeUndefined()
  await ui.unmount()
})

test('a missing or outdated skill is explained by /workers', async ($, on) => {
  const state = world(on, "argument action: invalid choice: 'workers' (choose from doctor)")
  await start($, state)
  expect((await typeWorkers($)).text).toContain('too old')
  state.files = []
  expect((await typeWorkers($)).text).toContain('was not found')
})
