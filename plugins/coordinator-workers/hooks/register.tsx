/** Shows the workers of the coordinator session on screen. It only reads the board: the coordinator alone changes it. */
import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register, RenderSurface, Timer } from 'claude-code'

import type { Board, Group, Page, View, Worker } from '../types'
import { chatLink } from './chat'
import { COMPACT_FROM, instructions, waitMs } from './compact'
import { costSource, readCosts } from './costs'
import {
  GROUP_LABELS, STATUS_COLORS, age, alert, approval, clean, cut, findWorker, isResolved, isStale, needsUser, oneLine,
  openWorkers, pullLabel, pullUrl, question, reopening, sessionOf,
} from './format'
import { ask, release } from './helper'
import type { Answer, Options, Released } from './helper'
import { panelKey } from './keys'
import { fit } from './search'
import { isWindowsTerminal, openSession } from './terminal'
import type { Place } from './terminal'
import { boardMarks } from './watch'
import type { Marks } from './watch'

const PANE = 'workers'
const TITLE = 'Workers'
/** Where the mod draws. Elsewhere it reads nothing either. */
const SURFACES: readonly string[] = ['terminal', 'vscode']
const POLL_MS = 5000
/** The size to ask for: as wide as the longest hint, and above the prompt at most this tall. The user's own size wins. */
const COLUMNS = 54
const ROWS = 24
const STATUS_WIDTH = 8
const AGE_WIDTH = 4
/** Long enough for a drawing to reach the screen. */
const SETTLE_MS = 50
/** What the Open button of a row takes in VS Code. */
const OPEN_WIDTH = 8
/** The extension does not say whether it could open a session, so this tells only what was asked for. */
const ASKED: Record<'background' | 'open' | 'closed', string> = {
  background: 'moves from the background to a tab.',
  open: 'is open already. VS Code shows its tab, or a notice if it is in another window or a terminal.',
  closed: 'opens in a tab.',
}
/** How long to wait before asking VS Code for the keyboard, which it refuses while a command runs, and for its answer. */
const FOCUS_MS = 300
const FOCUS_TRIES = 3
/** Below this, a row drops its pull request, then its cost, and then its age before it cuts the name further. */
const NAME_MINIMUM = 12
const NO_BOARD = "This session is not a project's coordinator, so it has no workers to show. Start or resume a project with /project-coordinator."
/** From weakest to strongest: the timer, a new session or finished turn, and what the user typed or pressed. */
const LOOKS = ['timer', 'event', 'user'] as const
type Look = (typeof LOOKS)[number]
const LIST: Page = { project: null, worker: null, selected: null, isResolvedShown: false, search: '', isTyping: false, resolving: null }

const view = atom({ plugin: 'coordinator-workers', key: 'view' } as const, null, { shape: 'view-1' })
const page = atom({ plugin: 'coordinator-workers', key: 'page' } as const, LIST, { shape: 'page-5' })
const costs = atom({ plugin: 'coordinator-workers', key: 'costs' } as const, {} as Record<string, string>, { shape: 'costs-1' })
const closedIn = atom({ plugin: 'coordinator-workers', key: 'closedIn' } as const, [] as string[], { shape: 'closed-2' })

let settings: Options = { helper: '', python: '' }
let side = 'Automatic'
let enterKey: string | null = null
/** Counts the searches, for a field of its own each time: Claude Code keeps the text of one with a known key. */
let searches = 0
/** The most workers a list draws. A drawing of over 100,000 characters is refused whole. */
const LIST_LIMIT = 75

let timer: Timer | undefined
let polling: Promise<void> | undefined
let wanted: Look | undefined
/** What the last read covered. */
let seen: { session: string; isResolvedShown: boolean; marks: Marks } | undefined
/** Some board could not be read. It can be this session's too, so the next turn looks again. */
let isAnyBusy = false
/** The last board of each project of this session, to tell which workers changed after another was shown. */
let lastBoards: { session: string; boards: Map<string, Board> } | undefined
let isBandCollapsed = false
/** Whether the pane was on screen when the band was last drawn. */
let isBandHidden = false
/** The session, project, and workers of the list as last drawn, in order. */
let drawn = ''
/** Counts the changes of the list, and holds the one after which the highlight is not back on its worker yet. */
let changes = 0
let unsettled: number | null = null
let isOpening = false
/** Counts the runs of /workers. Only the last one may still ask for the keyboard. */
let asks = 0
let isCounting = false
/** The size from which an idle coordinator is compacted, or 0 for never, and the timer for it. */
let compactFrom = COMPACT_FROM
let compactTimer: Timer | undefined

/** Looks now, or once more after the look under way. Two never overlap. */
async function refresh($: EngineInterface, look: Look): Promise<void> {
  want(look)
  if (!polling) {
    polling = (async () => {
      while (wanted) {
        const now = wanted
        wanted = undefined
        await poll($, now)
      }
    })()
    void polling.catch(() => {}).then(() => { polling = undefined })
  }
  await polling
}

function want(look: Look): void {
  if (!wanted || LOOKS.indexOf(look) > LOOKS.indexOf(wanted)) wanted = look
}

/** Whether the last answer still holds, judged from the board files alone. The user's own request always reads again. */
async function isCovered(
  $: EngineInterface,
  look: Look,
  session: string,
  isResolvedShown: boolean,
  held: View | null,
): Promise<boolean> {
  // The timer follows this session's own boards, because other coordinators' boards change too.
  const own = look === 'timer' ? held?.projects : undefined
  // Taken before the board is read, so that a change during the read counts as new.
  const marks = await boardMarks($, own)
  const isSame = seen?.session === session && seen.isResolvedShown === isResolvedShown && (own
    ? own.every(project => seen?.marks[project] === marks[project])
    : [...new Set([...Object.keys(seen.marks), ...Object.keys(marks)])].every(project => seen?.marks[project] === marks[project]))
  // A lock can end without a change to any file.
  const isRetryDue = look === 'event' && held?.session === session && (held.problem !== null || isAnyBusy)
  if (look !== 'user' && isSame && !isRetryDue) return true
  const others = Object.entries(seen?.marks ?? {}).filter(([project]) => !own?.includes(project))
  seen = { session, isResolvedShown, marks: own ? { ...Object.fromEntries(others), ...marks } : marks }
  return false
}

async function poll($: EngineInterface, look: Look): Promise<void> {
  const session = await $.session.id()
  const { isResolvedShown } = await read($, page)
  const before = await read($, view)
  let problem: string | null = null
  const isHeld = await isCovered($, look, session, isResolvedShown, before).catch(() => {
    seen = undefined // So that the first look that works reads the board again.
    problem = 'The folder of coordinator boards could not be read.'
    return false
  })
  if (isHeld) {
    if (before?.session !== session) return
    const nowMinute = Math.floor((await $.clock.now()) / 60_000)
    if (nowMinute !== before.nowMinute) await update($, view, () => ({ ...before, nowMinute }))
    schedule($, before)
    return
  }
  let answer: Answer = { board: null }
  try {
    // No board at all: only /workers needs the helper, to say why there is nothing to show.
    if (!problem && (look === 'user' || Object.keys(seen?.marks ?? {}).length)) answer = await ask($, settings, session, isResolvedShown)
  } catch (error) {
    problem = error instanceof Error ? error.message : String(error)
  }
  if ((await $.session.id()) !== session) {
    want('event') // The answer belongs to the session the user just left.
    return
  }
  const held = await read($, view)
  const last = held?.session === session ? held : null
  const unreadable = answer.unreadable ?? []
  // A busy board cannot say whose it is, so the last answer stands until it can be read.
  const isUnsure = last?.board ? unreadable.includes(last.board.project) : !answer.board && unreadable.length > 0
  if (!problem && isUnsure) problem = 'A coordinator board could not be read.'
  if (!problem && !answer.board && answer.undecided) problem = 'It could not be told whether this session continues a coordinator that was moved.'
  const nowMinute = Math.floor((await $.clock.now()) / 60_000)
  const busy = (last?.projects ?? []).filter(project => unreadable.includes(project))
  isAnyBusy = unreadable.length > 0 || Boolean(answer.undecided)
  const projects = answer.board ? [answer.board.project, ...(answer.other_projects ?? []), ...busy] : []
  const next: View = problem
    ? { session, board: last?.board ?? null, projects: last?.projects ?? [], problem, readMinute: last?.readMinute ?? nowMinute, nowMinute }
    : { session, board: answer.board, projects, problem: null, readMinute: nowMinute, nowMinute }
  if (JSON.stringify(next) !== JSON.stringify(held)) await update($, view, () => next)
  const shown = next.board?.project
  // What was open in the last project must not come back with it.
  if (shown !== undefined && (await read($, page)).project !== shown) await update($, page, now => within(now, shown))
  if (lastBoards?.session !== session) {
    lastBoards = { session, boards: new Map(last?.board ? [[last.board.project, last.board]] : []) }
  }
  const text = !problem && next.board ? alert(lastBoards.boards.get(next.board.project) ?? null, next.board) : null
  if (!problem && next.board) lastBoards.boards.set(next.board.project, next.board)
  // Nobody asked for this one, so it stays out of apps that this mod is not for.
  if (text && (await $.session.surfaces()).every(surface => SURFACES.includes(surface))) await tell($, text, 8000)
  if (next.board) await keepOpen($, session)
  // A board that is unreadable or undecided can be this session's, so only a clear answer closes the pane, or the user who closed it here before.
  else if ((!problem || (await read($, closedIn)).includes(session)) && (await isPaneOpen($))) await $.ui.close({ id: PANE })
  schedule($, next)
  if (next.board && (await isPaneOpen($))) void countCosts($).catch(() => undefined)
}

/** Brings the costs up to date from the session files alone. */
async function countCosts($: EngineInterface): Promise<void> {
  if (isCounting) return
  isCounting = true
  try {
    const board = (await read($, view))?.board ?? null
    const { isResolvedShown } = await read($, page)
    const found = await readCosts($, [...openWorkers(board), ...((isResolvedShown && board?.resolved_workers) || [])])
    if (JSON.stringify(found) !== JSON.stringify(await read($, costs))) await update($, costs, () => found)
  } finally {
    isCounting = false
  }
}

/** Opens the pane without the keyboard, or closes one that another session left open if the user closed it in this one. */
async function keepOpen($: EngineInterface, session: string): Promise<void> {
  const isOpen = await isPaneOpen($)
  if ((await read($, closedIn)).includes(session)) {
    if (isOpen) await $.ui.close({ id: PANE })
    return
  }
  if (isOpen) return
  await open($, false).catch(() => undefined) // The band still shows the workers.
}

/** Whether the user can see the pane: not waiting for a wider terminal, nor behind another one. */
async function isPaneSeen($: EngineInterface): Promise<boolean> {
  return (await $.ui.panes()).some(pane => pane.id === PANE && pane.isShown && pane.isPlaced)
}

/** The band gives way to the pane. Nothing says when a pane appears or disappears, so this looks. */
async function matchBand($: EngineInterface): Promise<void> {
  if ((await isPaneSeen($)) !== isBandHidden) $.ui.invalidate('ui.render')
}

async function open($: EngineInterface, isAsked: boolean): Promise<void> {
  await $.ui.open({
    id: PANE, title: TITLE, backgroundColor: 'transparent', columns: COLUMNS, rows: ROWS,
    ...(isAsked ? { focus: true as const } : {}),
  })
  await matchBand($)
}

/**
 * Asks VS Code for the keyboard until the panel had it once, so that a user who leaves the panel is not pulled back.
 * VS Code refuses while the prompt has text. A terminal grants it at once, and must not lose its keyboard to this.
 */
async function takeKeyboard($: EngineInterface, session: string, ask: number, tries: number): Promise<void> {
  const surfaces = await $.session.surfaces()
  if (ask !== asks || !surfaces.includes('vscode') || surfaces.includes('terminal') || (await $.session.id()) !== session) return
  if (tries === 0 || !(await $.ui.panes()).some(pane => pane.id === PANE && !pane.isFocused)) return
  await open($, true)
  $.clock.after(FOCUS_MS, () => void takeKeyboard($, session, ask, tries - 1).catch(() => undefined))
}

/**
 * The projects that this session coordinates now, or none when that is not certain. The board on screen does not tell:
 * it can be out of date, and in a background session nothing has read it.
 */
async function ownProjects($: EngineInterface): Promise<string[]> {
  const session = await $.session.id()
  if (!Object.keys(await boardMarks($)).length) return []
  const answer = await ask($, settings, session, false)
  return answer.board && (await $.session.id()) === session ? [answer.board.project, ...(answer.other_projects ?? [])] : []
}

/** Every request moves the expiry of the prompt cache, and so the timer. */
async function armCompaction($: EngineInterface): Promise<void> {
  const wait = await waitMs($, compactFrom)
  compactTimer?.cancel()
  compactTimer = wait === null ? undefined : $.clock.after(wait, () => void compactIdle($).catch(() => undefined))
}

async function compactIdle($: EngineInterface): Promise<void> {
  if ((await waitMs($, compactFrom)) !== 0) return // A later request moved the expiry, and set a timer of its own.
  const projects = await ownProjects($)
  // Asking takes a while, and the user can have sent a message or changed the session since.
  if (!projects.length || (await waitMs($, compactFrom)) !== 0) return
  await $.session.compact({ instructions: instructions(projects) }) // Claude Code refuses while a turn runs.
}

/** Answers a press with a toast, which goes to every attached app. */
async function tell($: EngineInterface, text: string, timeoutMs = 4000): Promise<void> {
  await $.ui.toast(text, { timeoutMs })
}

/** Whether an app that this mod draws in is attached. Others, such as the mobile app, can be attached too. */
async function isWatched($: EngineInterface): Promise<boolean> {
  return (await $.session.surfaces()).some(surface => SURFACES.includes(surface))
}

async function isPaneOpen($: EngineInterface): Promise<boolean> {
  return (await $.ui.panes()).some(pane => pane.id === PANE)
}

/** Keeps the timer only while there is a board to follow. */
function schedule($: EngineInterface, current: View): void {
  if (!current.board) {
    timer?.cancel()
    timer = undefined
  } else {
    timer ??= $.clock.every(POLL_MS, () => void tick($).catch(() => undefined))
  }
}

async function tick($: EngineInterface): Promise<void> {
  if (polling || !(await isWatched($))) return
  await matchBand($)
  const isPaneShown = await isPaneSeen($)
  if (isPaneShown || !isBandCollapsed) await refresh($, 'timer')
  if (isPaneShown) await countCosts($)
}

/** Looks for a board without holding up what the user did. */
async function lookAgain($: EngineInterface): Promise<void> {
  if (!(await isWatched($))) return
  enterKey = await panelKey($)
  const session = await $.session.id()
  const held = await read($, view)
  if (held && held.session !== session) {
    // The workers of the session the user just left must not be acted on from this one.
    await update($, view, () => null)
    await update($, page, () => LIST)
  }
  $.clock.after(0, () => void refresh($, 'event'))
}

async function openPull($: EngineInterface, url: string, surface: RenderSurface): Promise<void> {
  if (!(await openLink($, url))) await copy($, surface, url, 'No browser could be opened.')
}

/** Hands a link to the program that the system has for it. */
async function openLink($: EngineInterface, url: string): Promise<boolean> {
  const platform = (await $.session.info()).platform
  const opener = platform === 'windows' ? ['rundll32.exe', 'url.dll,FileProtocolHandler', url]
    : platform === 'macos' ? ['open', url]
      : [platform === 'wsl' ? 'wslview' : 'xdg-open', url]
  try {
    const ran = await $.process.run(opener, { cwd: $.plugin.root })
    return ran.exitCode === 0
  } catch {
    return false // No opener here.
  }
}

async function copy($: EngineInterface, surface: RenderSurface, text: string, reason = ''): Promise<void> {
  const { isCopied } = await $.ui.copy({ text, surface })
  await tell($, `${reason} ${isCopied ? 'Copied' : 'Nothing was copied. Use this'}: ${text}`.trim())
}

/** Opens a worker's session in a tab or pane, or copies its command, by the board as it is now: a turn can have started since the last look. */
async function useSession($: EngineInterface, project: string, name: string, to: Place | 'clipboard', surface: RenderSurface): Promise<void> {
  if (isOpening) return await tell($, 'The last session is still opening.') // A second press would open it twice.
  isOpening = true
  try {
    const find = (from: View | null) => (from?.board?.project === project ? findWorker(from.board, name) : undefined)
    // Before the look at the board, since a turn could start while this searches.
    const drawn = surface === 'vscode' && to === 'tab' ? find(await read($, view)) : undefined
    const link = drawn ? await chatLink($, drawn) : null
    await refresh($, 'user')
    const now = await read($, view)
    const worker = find(now)
    if (!now || !worker) return await tell($, `${name} is no longer listed.`)
    const session = sessionOf(worker)
    if (typeof session === 'string') return await tell($, `${name} cannot be opened. ${session}`)
    if (now.problem && worker.backend === 'managed') return await tell($, `${name} cannot be opened. ${oneLine(now.problem)}`)
    if (to === 'clipboard') return await copy($, surface, session.argv.join(' '))
    const isManaged = worker.backend === 'managed'
    let reason = ''
    if (link && drawn?.address === worker.address && drawn?.workspace === worker.workspace) {
      const released: Released = isManaged ? { was: 'closed' } : await release($, worker.address ?? '')
      if ('was' in released) {
        if (!(await openLink($, link))) return await copy($, surface, session.argv.join(' '), 'VS Code could not be reached.')
        return await tell($, isManaged ? `Close the tab of ${name} before the coordinator gives it more work.` : `${name} ${ASKED[released.was]}`, 8000)
      }
      reason = `Not opened in VS Code. ${oneLine(released.reason)}`
      if ((await $.session.info()).platform !== 'windows') return await copy($, surface, session.argv.join(' '), reason)
    }
    try {
      await openSession($, session, to)
    } catch (error) {
      return await copy($, surface, session.argv.join(' '), error instanceof Error ? error.message : String(error))
    }
    if (reason) return await tell($, `${name} opened in Windows Terminal. ${reason}`, 8000)
    if (worker.backend === 'managed') await tell($, `Exit ${name} before the coordinator gives it more work.`, 8000)
  } finally {
    isOpening = false
  }
}

/** Copies its address when no browser can be opened. */
async function usePull($: EngineInterface, worker: Worker, surface: RenderSurface): Promise<void> {
  const url = pullUrl(worker)
  if (url) return openPull($, url, surface)
  await tell($, `${oneLine(worker.name)} has no pull request${worker.pr ? ' address that can be opened' : ''}.`)
}

/** Sends the coordinator a visible prompt about a worker, as the user's own words. */
async function askCoordinator(
  $: EngineInterface,
  session: string,
  worker: Worker,
  text: string | null,
  doing: string,
  button: string,
): Promise<void> {
  if (!text) return await tell($, `The coordinator cannot be asked about ${oneLine(worker.name)}: its name has an unexpected form.`)
  await tell($, `Asking the coordinator ${doing} ${worker.name}`)
  // Another conversation cannot answer, and the user can have left since the press.
  if ((await $.session.id()) !== session) return
  await $.prompt.submit({ text, asUser: true, consent: `Pressed ${button} for ${worker.name}` })
}

/** Reopens a resolved worker, or asks for a second press to resolve an open one, whichever the button said. */
async function offerResolve($: EngineInterface, session: string, worker: Worker, project: string, isReopening: boolean): Promise<void> {
  if (isResolved(worker) !== isReopening) {
    return await tell($, `${oneLine(worker.name)} has just been ${isReopening ? 'reopened' : 'resolved'}.`)
  }
  if (isResolved(worker)) return await askCoordinator($, session, worker, reopening(worker, project), 'to reopen', 'Reopen')
  const text = approval(worker, project)
  if (!text) return await askCoordinator($, session, worker, text, 'to resolve', 'Resolve')
  await update($, page, now => ({ ...within(now, project), resolving: { project, worker: worker.name, updated: worker.updated } }))
  await focusSafely($, 'cancel', worker.name)
}

async function keep($: EngineInterface, worker: Worker): Promise<void> {
  await update($, page, now => (now.resolving?.worker === worker.name ? { ...now, resolving: null } : now))
  await focusSafely($, 'resolve', worker.name)
}

/** Keeps Enter off Yes, which can take the place of a highlighted button: on a button in the details, on the worker in the list. */
async function focusSafely($: EngineInterface, button: string, name: string): Promise<void> {
  const key = (await read($, page)).worker === null ? `worker:${name}` : button
  await $.ui.focus({ requestId: PANE, key }).catch(() => undefined)
}

/** Leaves the work to the coordinator, which stops the worker, saves what is left, and cleans up its worktree. */
async function resolve($: EngineInterface, session: string, worker: Worker, project: string): Promise<void> {
  if (!isResolving(await read($, page), worker, project)) return
  await show($, project, null, `worker:${worker.name}`)
  await askCoordinator($, session, worker, approval(worker, project), 'to resolve', 'Resolve and Yes')
}

/** The first press was about the worker as it was then, not about one that has changed or been reopened since. */
function isResolving({ resolving }: Page, worker: Worker, project: string): boolean {
  return resolving?.project === project && resolving.worker === worker.name && resolving.updated === worker.updated
}

async function show($: EngineInterface, project: string, name: string | null, focus: string): Promise<void> {
  await update($, page, now => ({ ...within(now, project), worker: name, isTyping: false, resolving: null }))
  await $.ui.focus({ requestId: PANE, key: focus }).catch(() => undefined)
}

/** What the page holds for this project. The highlight, details, and search of another one mean nothing here. */
function within(state: Page, project: string): Page {
  return state.project === project ? state : { ...LIST, project, isResolvedShown: state.isResolvedShown }
}

/** The groups with what the search finds, most urgent first. */
function fitting(board: Board, { isResolvedShown, search }: Page): Group[] {
  const groups = [...board.groups, { key: 'resolved', workers: (isResolvedShown && board.resolved_workers) || [] }]
  return search ? groups.map(({ key, workers }) => ({ key, workers: workers.filter(worker => fit(worker, search)) })) : groups
}

/** The groups as listed. A very long list loses its idle and resolved workers, or in a search the ones that fit least. */
function listGroups(board: Board, state: Page): (Group & { count: number })[] {
  const groups = fitting(board, state)
  const all = groups.flatMap(group => group.workers)
  const kept = new Set((state.search ? byFit(all, state.search) : all).slice(0, LIST_LIMIT))
  return groups.map(({ key, workers }) => ({ key, workers: workers.filter(worker => kept.has(worker)), count: workers.length }))
    .filter(group => group.workers.length)
}

function byFit(workers: Worker[], search: string): Worker[] {
  return workers.map(worker => ({ worker, score: fit(worker, search) })).sort((a, b) => b.score - a.score).map(({ worker }) => worker)
}

/** The worker that a key acts on: the one on the page, or the one last highlighted in the list. */
function targetOf(board: Board, page: Page): Worker | undefined {
  const state = within(page, board.project)
  if (state.worker !== null) return findWorker(board, state.worker)
  const listed = listGroups(board, state).flatMap(group => group.workers)
  return state.selected === null ? listed[0] : listed.find(worker => worker.name === state.selected)
}

/** Acts on the worker highlighted now: the highlight can have moved since the button was drawn. With `drawnFor`, only on that one. */
async function act(
  $: EngineInterface,
  session: string,
  project: string,
  action: (worker: Worker, project: string) => Promise<void>,
  drawnFor?: string,
): Promise<void> {
  if ((await $.session.id()) !== session) return
  const board = (await read($, view))?.board
  if (unsettled !== null || board?.project !== project) {
    if (unsettled !== null) await rejoin($, unsettled)
    return await tell($, 'The list has just changed. Press the key again.')
  }
  const worker = targetOf(board, await read($, page))
  if (worker && drawnFor !== undefined && worker.name !== drawnFor) return await tell($, 'The panel has just changed. Press the button again.')
  if (worker) await action(worker, board.project)
  else await tell($, 'No worker is highlighted.')
}

/** Opens the worker of a row, which the button names, so nothing has to be highlighted. */
async function openRow($: EngineInterface, session: string, project: string, name: string): Promise<void> {
  if ((await $.session.id()) === session) await useSession($, project, name, 'tab', 'vscode')
}

/** Puts the highlight back on the worker that the keys act on. They wait until that worked for the latest change. */
async function rejoin($: EngineInterface, change: number): Promise<void> {
  const board = (await read($, view))?.board
  const state = await read($, page)
  const target = board && targetOf(board, state)
  if (board && within(state, board.project).isTyping) return // The highlight would take the keyboard from the field.
  if (target && (state.worker === null || state.project !== board.project)) {
    const moved = await $.ui.focus({ requestId: PANE, key: `worker:${target.name}` }).catch(() => ({ deny: 'failed' }))
    if (moved.deny) return
  }
  if (unsettled === change) unsettled = null
}

/** Moves the highlight to the next worker of the list. */
async function step($: EngineInterface, board: Board, state: Page, by: 1 | -1): Promise<void> {
  const listed = listGroups(board, state).flatMap(group => group.workers)
  const name = targetOf(board, state)?.name
  const at = listed.findIndex(worker => worker.name === name)
  const next = listed[at < 0 ? 0 : at + by]
  if (next) await $.ui.focus({ requestId: PANE, key: `worker:${next.name}` })
}

/** Opens the search, empty. The keyboard goes to the field. */
async function startSearch($: EngineInterface, project: string): Promise<void> {
  searches += 1
  unsettled = null
  await update($, page, now => ({ ...within(now, project), worker: null, search: '', isTyping: true, resolving: null }))
  await $.ui.focus({ requestId: PANE, key: `search:${searches}` }).catch(() => undefined)
}

/** Shows what fits, with the best one highlighted for when the typing ends. */
async function search($: EngineInterface, project: string, text: string): Promise<void> {
  const board = (await read($, view))?.board
  await update($, page, now => {
    if (board?.project !== project || now.project !== project || !now.isTyping) return now
    const next = { ...now, search: text.trim() }
    return { ...next, selected: bestOf(board, next)?.name ?? null }
  })
}

/** Goes from the field to the list, where letters are keys again. The list then takes the highlight, as after any change. */
async function enterList($: EngineInterface): Promise<void> {
  const board = (await read($, view))?.board
  await update($, page, now => {
    if (!board) return now
    // The best match can have left the list, or come into it, since the search was typed.
    const isMatched = !now.search || now.selected !== null
    const target = (isMatched && targetOf(board, now)) || bestOf(board, within(now, board.project))
    return target ? { ...now, selected: target.name, isTyping: false } : now
  })
}

function bestOf(board: Board, state: Page): Worker | undefined {
  const listed = listGroups(board, state).flatMap(group => group.workers)
  return state.search ? byFit(listed, state.search)[0] : listed[0]
}

async function clearSearch($: EngineInterface): Promise<void> {
  await update($, page, now => ({ ...now, isTyping: false, search: '' }))
}

/** An address is free text, which can also be the name of something that every object has. */
function costOf(spent: Record<string, string>, worker: Worker): string {
  const id = worker.address ?? ''
  return Object.hasOwn(spent, id) ? spent[id] ?? '' : ''
}

function details(worker: Worker, cost: string, nowMinute: number, isStale: boolean): [string, string][] {
  // The first boards had no harness. The coordinator runs their managed workers with Codex.
  const cli = [oneLine(worker.harness ?? (worker.backend === 'managed' ? 'codex' : worker.backend)), worker.backend === 'managed' ? 'managed' : 'native']
  const rows: [string, string][] = [
    ['Status', `${oneLine(worker.status)}, updated ${ago(worker.updated, nowMinute)}`],
    ['Model', `${oneLine(worker.model) || 'CLI default'} (${cli.filter(Boolean).join(', ')})`],
    ['Cost', cost ? `${cost}${cost.includes('$') ? ', estimated' : ''}` : costSource(worker) ? 'None found' : 'Not available'],
    ['Branch', oneLine(worker.branch) || 'None'],
    ['Undelivered', worker.undelivered ? `${worker.undelivered} message${worker.undelivered > 1 ? 's' : ''}` : 'None'],
  ]
  const session = sessionOf(worker)
  if (typeof session === 'string') rows.push(['Session', session])
  else if (isResolved(worker)) rows.push(['Session', 'Ask the coordinator to reopen it before you give it work.'])
  if (isStale) rows.push(['Note', 'Idle for over 7 days'])
  return rows
}

function ago(updated: string, nowMinute: number): string {
  const text = age(updated, nowMinute)
  return text === 'now' ? 'just now' : text === '?' ? 'at an unknown time' : `${text} ago`
}

export const register: Register = (on, options) => {
  settings = { helper: String(options.helper ?? ''), python: String(options.python ?? '') }
  side = String(options.side ?? 'Automatic')
  drawn = ''
  unsettled = null
  compactFrom = Number(options.compactFrom ?? COMPACT_FROM)

  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: 'workers',
      description: "Show this coordinator's workers",
      immediate: true,
    })
    await lookAgain($)
    return next(e)
  })

  // Resume and /clear change the session without another session.start.
  on('session.load', async ($, e, next) => {
    const loaded = await next(e)
    await lookAgain($)
    return loaded
  })

  // VS Code connects to a session that may have started before.
  on('session.attach', async ($, e, next) => {
    const attached = await next(e)
    if (SURFACES.includes(e.surface)) await lookAgain($)
    return attached
  })

  // The skill can create the board in any turn.
  on('turn.complete', async ($, e, next) => {
    if (e.agentId === undefined) await lookAgain($)
    return next(e)
  })

  on('session.measure', { changed: 'promptCache' }, async ($, e, next) => {
    if (compactFrom > 0) await armCompaction($).catch(() => undefined)
    return next(e)
  })

  on('ui.close', { id: PANE }, async ($, e, next) => {
    if (e.origin.kind === 'person') {
      const session = await $.session.id()
      await update($, closedIn, sessions => [...new Set([...sessions, session])], { lasts: 'transcript' })
    }
    return next(e)
  })

  on('command.run', { command: 'workers' }, async $ => {
    if (!(await isWatched($))) return { text: 'The workers show only in a terminal and in the VS Code extension.' }
    await update($, page, () => LIST)
    await refresh($, 'user')
    const now = await read($, view)
    if (!now?.board) {
      return { text: now?.problem ?? NO_BOARD }
    }
    await update($, closedIn, sessions => sessions.filter(session => session !== now.session), { lasts: 'transcript' })
    await open($, true)
    const ask = ++asks
    $.clock.after(FOCUS_MS, () => void takeKeyboard($, now.session, ask, FOCUS_TRIES).catch(() => undefined))
    return { text: `Showing the workers of ${oneLine(now.board.project)}.` }
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    if (!SURFACES.includes(e.surface)) return next(e)
    isBandCollapsed = e.props.isCollapsed
    const now = await read($, view)
    // Reading this redraws the band when the user closes the pane or opens it again.
    const isClosed = Boolean(now && (await read($, closedIn)).includes(now.session))
    isBandHidden = !isClosed && (await isPaneSeen($))
    if (!now?.board || isBandHidden || e.props.hasSurvey || e.props.view.agentId) return next(e)
    const { Box, Text } = $.ui.resolve(e)
    const counts = now.board.groups.filter(group => group.workers.length)
    return (
      <Box>
        <Text wrap="truncate-end">
          <Text bold>Workers</Text>
          {now.problem && <Text color="warning"> (Not Updating)</Text>}
          {!counts.length && <Text dimColor>  None open</Text>}
          {counts.map((group, index) => (
            <Text color={group.key === 'waiting_on_you' ? 'error' : group.key === 'ready_for_review' ? 'warning' : undefined}>
              {index ? ' · ' : '  '}{group.workers.length} {GROUP_LABELS[group.key] ?? oneLine(group.key)}
            </Text>
          ))}
        </Text>
        <Box flexShrink={0}>
          <Text dimColor>  /workers{e.props.bodyColumns >= 70 && ': panel'}</Text>
        </Box>
      </Box>
    )
  })

  // The workers come first, so that a line which is always there, such as a usage mod's, stays right above the prompt.
  on('ui.render', { component: 'AbovePromptList' }, ($, e, next) => {
    const isOwn = (row: { plugin: string }) => row.plugin === $.plugin.name
    const { rows } = e.props
    return next({ ...e, props: { ...e.props, rows: [...rows.filter(isOwn), ...rows.filter(row => !isOwn(row))] } })
  })

  on('ui.focus', { requestId: PANE }, async ($, e, next) => {
    const moved = await next(e)
    const project = (await read($, view))?.board?.project
    if (!moved.deny && project !== undefined && e.element?.startsWith('worker:')) {
      const selected = e.element.slice('worker:'.length)
      await update($, page, now => {
        if (now.project !== project) return { ...within(now, project), selected }
        return now.selected === selected && !now.isTyping ? now : { ...now, selected, isTyping: false, resolving: null }
      })
    }
    return moved
  })

  // The arrows would scroll the list. Moving the highlight scrolls it too.
  on('ui.key', { component: 'Pane', requestId: PANE }, async ($, e, next) => {
    if (!['up', 'down', 'escape'].includes(e.key) || e.ctrl || e.shift || e.meta) return next(e)
    const board = (await read($, view))?.board
    if (!board) return next(e)
    const state = within(await read($, page), board.project)
    if (state.worker !== null) return next(e)
    if (e.key === 'escape') {
      if (!state.search && !state.isTyping) return next(e)
      await clearSearch($)
      return {}
    }
    if (state.isTyping) {
      if (e.key !== 'down') return next(e)
      await enterList($)
      return {}
    }
    await step($, board, state, e.key === 'up' ? -1 : 1)
    return {}
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e, next) => {
    if (!SURFACES.includes(e.surface)) return next(e)
    const { Box, Button, Input, Link, Text } = $.ui.resolve(e)
    const now = await read($, view)
    const spent = await read($, costs)
    const board = now?.board
    if (!now || !board) return <Text dimColor>{now ? oneLine(now.problem ?? NO_BOARD) : 'Looking for workers'}</Text>
    const state = within(await read($, page), board.project)
    const { worker: name, isResolvedShown } = state

    // VS Code gives buttons no keys and draws only their label, so there the worker is clicked first, and Esc has a button.
    const isEditor = e.surface === 'vscode'
    const width = e.props.bodyColumns
    const target = targetOf(board, state)
    const isWindows = (await $.session.info()).platform === 'windows'
    const isSideOffered = isWindows && side !== 'Never' && (side === 'Always' || (!isEditor && (await isWindowsTerminal($))))
    /** A button that shows its key in brackets: the first letter, or the one given. A dim one says why it cannot do it now. */
    const key = (id: string, label: string, onPress: () => Promise<void>, isUsable = true, at = 0) => (
      isEditor ? isUsable && <Button key={id} label={label} onPress={onPress} /> : <Button key={id} label={label} hotkey={label.charAt(at).toLowerCase()} onPress={onPress}>
        <Box>
          <Text dimColor={!isUsable}>
            {label.slice(0, at)}[<Text color={isUsable ? 'suggestion' : undefined}>{label.charAt(at)}</Text>]{label.slice(at + 1)}
          </Text>
        </Box>
      </Button>
    )
    const isActing = target !== undefined && (!isEditor || name !== null)
    // In VS Code a button can be clicked that was drawn for another worker a moment ago.
    const run = (action: (worker: Worker, project: string) => Promise<void>) => (
      act($, now.session, board.project, action, isEditor ? target?.name : undefined)
    )
    const canOpen = target !== undefined && typeof sessionOf(target) !== 'string'
    const hasOpen = isActing && (isWindows || (isEditor && (await chatLink($, target)) !== null))
    const isAsking = isActing && isResolving(state, target, board.project)
    const keys = (
      <Box flexWrap="wrap">
        {name !== null && key('back', 'Back', () => show($, board.project, null, `worker:${name}`))}
        {target && isAsking && <Text color="warning">Resolve {oneLine(target.name)}?</Text>}
        {isAsking && key('confirm', 'Yes', () => run((worker, of) => resolve($, now.session, worker, of)))}
        {target && isAsking && key('cancel', 'No', () => keep($, target))}
        {hasOpen && !isAsking && (
          key('session', 'Open', () => run((worker, of) => useSession($, of, worker.name, 'tab', e.surface)), canOpen)
        )}
        {target && isActing && !isAsking && isSideOffered && (
          key('side', 'Side', () => run((worker, of) => useSession($, of, worker.name, 'side', e.surface)), canOpen)
        )}
        {target && isActing && !isAsking && (
          key('copy', 'Copy', () => run((worker, of) => useSession($, of, worker.name, 'clipboard', e.surface)), canOpen)
        )}
        {target && isActing && !isAsking && key('pull', 'PR', () => run(worker => usePull($, worker, e.surface)), pullUrl(target) !== null)}
        {target && isActing && !isAsking && (
          key('ask', 'Ask', () => run((worker, of) => askCoordinator($, now.session, worker, question(worker, of), 'about', 'Ask')), question(target, board.project) !== null)
        )}
        {target && isActing && !isAsking && (
          key('resolve', isResolved(target) ? 'Reopen' : 'Resolve', () => run((worker, of) => offerResolve($, now.session, worker, of, isResolved(target))), question(target, board.project) !== null)
        )}
        {name === null && !isAsking && key('find', isEditor ? 'Search' : '/ Search', () => startSearch($, board.project))}
        {name === null && isEditor && state.search && key('clear', 'Clear Search', () => clearSearch($))}
      </Box>
    )
    // The buttons stay without the keyboard too: entering the pane highlights by position, before it draws again.
    const legend = (...wordings: string[]) => {
      const choices = e.props.isFocused ? wordings : enterKey ? [`${enterKey} or click to enter`, `${enterKey} to enter`] : ['Click to enter']
      return (
        <Box flexDirection="column">
          {keys}
          {!isEditor && <Text dimColor wrap="truncate-end">{choices.find(words => words.length <= width) ?? choices.at(-1)}</Text>}
          <Text> </Text>
        </Box>
      )
    }
    const notice = now.problem && (
      <Text color="warning">Not updating, last read {now.nowMinute - now.readMinute}m ago. {oneLine(now.problem)}</Text>
    )

    if (name !== null) {
      const worker = target
      const hints = legend('↑↓ scroll · Esc to prompt')
      if (!worker) return <Box flexDirection="column">{hints}<Text>{oneLine(name)} is no longer listed.</Text></Box>
      const url = pullUrl(worker)
      return (
        <Box flexDirection="column">
          {hints}
          <Box flexDirection="column" overflowY="scroll" rowGap={1}>
            {notice}
            <Box flexDirection="column">
              <Text bold>{oneLine(worker.name)}</Text>
              {details(worker, costOf(spent, worker), now.nowMinute, isStale(board, worker, now.nowMinute)).map(([label, value]) => (
                <Text><Text dimColor>{label}: </Text>{value}</Text>
              ))}
              <Text><Text dimColor>PR: </Text>{url ? <Link href={url} /> : oneLine(worker.pr) || 'None'}</Text>
            </Box>
            <Box flexDirection="column">
              <Text bold>Role</Text>
              <Text>{clean(worker.role) || 'None'}</Text>
            </Box>
            <Box flexDirection="column">
              <Text bold>Checkpoint</Text>
              <Text>{clean(worker.checkpoint) || 'None'}</Text>
            </Box>
          </Box>
        </Box>
      )
    }

    const groups = listGroups(board, state)
    const all = groups.flatMap(group => group.workers)
    const first = target ?? all[0]
    // The highlight stays at its position, not on its worker, when the list changes. This puts it back after the drawing.
    // VS Code has no such highlight, and what it draws says nothing about the terminal.
    const order = JSON.stringify([now.session, board.project, state.isTyping, ...all.map(worker => worker.name)])
    if (drawn && order !== drawn && target && !state.isTyping && !isEditor && e.props.isFocused) {
      const change = ++changes
      unsettled = change
      $.clock.after(SETTLE_MS, () => void rejoin($, change).catch(() => undefined))
    }
    if (!isEditor) drawn = order
    const pullWidth = Math.max(0, ...all.map(worker => pullLabel(worker).length))
    // The space before each column: two spaces, or ' · ' in VS Code. What does not fit is dropped here, because a wrapped row is hard to read.
    const gap = isEditor ? 3 : 2
    const room = width - (STATUS_WIDTH + gap) - (isEditor ? OPEN_WIDTH : 0)
    const isAgeShown = room - (AGE_WIDTH + gap) >= NAME_MINIMUM
    const costWidth = Math.max(0, ...all.map(worker => costOf(spent, worker).length))
    const costRoom = costWidth && costWidth + gap
    const isCostShown = costWidth > 0 && room - (AGE_WIDTH + gap) - costRoom >= NAME_MINIMUM
    const isPullShown = pullWidth > 0 && room - (AGE_WIDTH + gap) - costRoom - (pullWidth + gap) >= NAME_MINIMUM
    const nameRoom = Math.max(1, room - (isAgeShown ? AGE_WIDTH + gap : 0) - (isCostShown ? costRoom : 0) - (isPullShown ? pullWidth + gap : 0))
    const nameWidth = Math.min(nameRoom, Math.max(0, ...all.map(worker => oneLine(worker.name).length)))
    // In VS Code a click on a row shows the details, so opening has a button of its own there.
    const usable = !isEditor ? [] : all.filter(worker => typeof sessionOf(worker) !== 'string')
    const links = isWindows ? [] : await Promise.all(usable.map(worker => chatLink($, worker)))
    const quick = new Set(usable.filter((_, index) => isWindows || links[index]).map(worker => worker.name))
    const row = (worker: Worker) => {
      const flags = [isStale(board, worker, now.nowMinute) && 'Stale', worker.undelivered && `${worker.undelivered} Undelivered`].filter(Boolean)
      // VS Code draws this text and wraps nothing, so it has to leave room for the button beside it.
      const texts = [
        cut(oneLine(worker.name), nameRoom), worker.status, isAgeShown && age(worker.updated, now.nowMinute),
        isCostShown && costOf(spent, worker), isPullShown && pullLabel(worker),
      ]
      const note = needsUser(worker) ? cut(oneLine(worker.checkpoint), width) : ''
      const button = (
      <Button key={`worker:${worker.name}`} label={texts.filter(text => typeof text === 'string').map(oneLine).filter(Boolean).join(' · ')} plain autoFocus={worker === first || undefined} onPress={() => show($, board.project, worker.name, 'back')}>
        <Text bold={worker === target}>{cut(oneLine(worker.name), nameWidth).padEnd(nameWidth)}</Text>{'  '}
        <Text color={STATUS_COLORS[worker.status]}>{cut(oneLine(worker.status), STATUS_WIDTH).padEnd(STATUS_WIDTH)}</Text>
        {isAgeShown && `  ${age(worker.updated, now.nowMinute).padStart(AGE_WIDTH)}`}
        {isCostShown && `  ${costOf(spent, worker).padStart(costWidth)}`}
        {isPullShown && `  ${pullLabel(worker).padEnd(pullWidth)}`}
      </Button>
      )
      const open = quick.has(worker.name) && <Button key={`open:${worker.name}`} label="Open" onPress={() => openRow($, now.session, board.project, worker.name)} />
      return (
        <Box flexDirection="column">
          {isEditor ? <Box flexWrap="wrap" columnGap={1}>{button}{open}</Box> : button}
          {(flags.length > 0 || note) && (
            <Box paddingLeft={2}>
              <Text wrap="truncate-end">
                {flags.length > 0 && <Text color="warning">{flags.join(', ')}{note && '  '}</Text>}
                <Text dimColor>{note}</Text>
              </Text>
            </Box>
          )}
        </Box>
      )
    }
    // The helper sends only the newest resolved workers.
    const found = fitting(board, state).reduce((sum, group) => sum + group.workers.length, 0)
    const unsent = isResolvedShown && board.resolved_workers ? board.resolved - board.resolved_workers.length : 0
    const left = found - all.length + (state.search ? 0 : Math.max(0, unsent))
    const list = (
      <Box flexDirection="column" overflowY="scroll" rowGap={1}>
        {notice}
        {!groups.length && <Text dimColor>{state.search ? `No ${isResolvedShown ? '' : 'open '}worker fits.` : 'No open workers.'}</Text>}
        {groups.map(group => (
          <Box flexDirection="column">
            <Text bold>{GROUP_LABELS[group.key] ?? oneLine(group.key)} ({group.count})</Text>
            {group.workers.map(row)}
          </Box>
        ))}
        {left > 0 && <Text dimColor>{left} more not shown. Ask the coordinator about them.</Text>}
        {board.resolved > 0 && (
          key('resolved', isResolvedShown ? 'Hide Resolved' : `Show Resolved: ${board.resolved}`, async () => {
            await update($, page, state => ({ ...state, isResolvedShown: !state.isResolvedShown }))
            await refresh($, 'user')
          }, true, isResolvedShown ? 0 : 1)
        )}
      </Box>
    )
    if (state.isTyping) {
      // The field is the first stop, so that it keeps the keyboard while the list below it changes.
      return (
        <Box flexDirection="column">
          <Box flexDirection="column" flexShrink={0}>
            <Text bold wrap="truncate-end">{oneLine(board.project)}</Text>
            <Input
              key={`search:${searches}`}
              label={isEditor ? 'Search' : '/'}
              placeholder="name, status, branch, role, or note"
              submitLabel="done"
              onInput={text => search($, board.project, text)}
              onSubmit={() => enterList($)}
            />
            {isEditor ? key('clear', 'Clear Search', () => clearSearch($)) : <Text dimColor wrap="truncate-end">Enter to the list · Esc clears</Text>}
            <Text> </Text>
          </Box>
          {list}
        </Box>
      )
    }
    // Drawn from the bottom up, so that the workers are the first stops of the highlight, whatever keys are above them.
    const header = (
      <Box flexDirection="column" flexShrink={0}>
        <Text bold wrap="truncate-end">{oneLine(board.project)}</Text>
        {state.search ? legend(`/${oneLine(state.search)} · Esc clears`) : legend(
          [all.length && '↑↓ move · Enter details', board.resolved && 'h resolved', 'Esc to prompt'].filter(Boolean).join(' · '),
          [all.length && '↑↓ · Enter', board.resolved && 'h', 'Esc'].filter(Boolean).join(' · '),
        )}
      </Box>
    )
    return isEditor
      ? <Box flexDirection="column">{header}{state.search && <Text dimColor>Found for: {oneLine(state.search)}</Text>}{list}</Box>
      : <Box flexDirection="column-reverse" justifyContent="flex-end">{list}{header}</Box>
  })
}
