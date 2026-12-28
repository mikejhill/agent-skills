/** Shows the workers of the coordinator session on screen. It only reads the board: the coordinator alone changes it. */
import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register, RenderSurface, Timer } from 'claude-code'

import type { Board, Group, Page, Request, View, Worker } from '../types'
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
/** Below this, a row in VS Code has its buttons under its text. VS Code counts wide cells: 38 are about 390 pixels. */
const SIDE_BY_SIDE = 38
/** How long a row says that the coordinator was asked. It can also decide against it. */
const REQUEST_MINUTES = 60
/** VS Code cuts the checkpoint in a row at its width, so this only keeps a long list below the size of a drawing. */
const CHECKPOINT_LIMIT = 200
/** The extension does not say whether it could open a session, so this tells only what was asked for. */
const ASKED: Record<'background' | 'open' | 'closed', string> = {
  background: 'moves from the background to a tab.',
  open: 'is open already. VS Code shows its tab, or a notice if it is in another window or a terminal.',
  closed: 'opens in a tab.',
}
/** VS Code has the room, and no list of keys there explains the short names. */
const EDITOR_LABELS: Record<string, string> = { copy: 'Copy Command', pull: 'Open PR', ask: 'Ask Coordinator' }
/** The buttons that stand out in VS Code. For a question, that is the answer which changes nothing. */
const MAIN: readonly string[] = ['session', 'cancel']
const RESOLVING = 'The coordinator stops the worker if it still runs, and removes its worktree if nothing in it is unsaved. '
  + 'The conversation and checkpoint stay, and you can reopen the worker.'
/** How long to wait before asking VS Code for the keyboard, which it refuses while a command runs, and for its answer. */
const FOCUS_MS = 300
const FOCUS_TRIES = 3
/** Below this, a row drops its pull request, then its cost, and then its age before it cuts the name further. */
const NAME_MINIMUM = 12
const NO_BOARD = "This session is not a project's coordinator, so it has no workers to show. Start or resume a project with /project-coordinator."
/** From weakest to strongest: the timer, a new session or finished turn, and what the user typed or pressed. */
const LOOKS = ['timer', 'event', 'user'] as const
type Look = (typeof LOOKS)[number]
const LIST: Page = { project: null, worker: null, selected: null, isResolvedShown: false, folded: [], search: '', isTyping: false, resolving: null }

const view = atom({ plugin: 'coordinator-workers', key: 'view' } as const, null, { shape: 'view-1' })
const page = atom({ plugin: 'coordinator-workers', key: 'page' } as const, LIST, { shape: 'page-6' })
const costs = atom({ plugin: 'coordinator-workers', key: 'costs' } as const, {} as Record<string, string>, { shape: 'costs-1' })
const requests = atom({ plugin: 'coordinator-workers', key: 'requests' } as const, {} as Record<string, Request>, { shape: 'requests-1' })
const closedIn = atom({ plugin: 'coordinator-workers', key: 'closedIn' } as const, [] as string[], { shape: 'closed-2' })

let settings: Options = { helper: '', python: '' }
let side = 'Automatic'
let enterKey: string | null = null
/** Counts the searches, for a field of its own each time: Claude Code keeps the text of one with a known key. */
let searches = 0
/** The text that the field in VS Code starts with. It has to stay the same while the user types. */
let fieldStart = ''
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
/** The heading that has the highlight, by its key, or null. */
let heading: string | null = null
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
  if (shown !== undefined && (await read($, page)).project !== shown) {
    renewField('')
    await update($, page, now => within(now, shown))
  }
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
    await clearPage($)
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

/** Whether nothing was recorded for a worker in between. The time alone has only whole seconds. */
function isSame(one: Worker, other: Worker): boolean {
  return one.updated === other.updated && one.status === other.status && one.checkpoint === other.checkpoint
}

/** The workers whose request is on its way. */
const sending = new Set<string>()

/**
 * Sends the coordinator a visible prompt to resolve or reopen a worker, as the user's own words. A press that was meant for
 * an earlier state of the worker sends nothing. With isAgain, the user saw the last request and asks once more.
 */
async function askCoordinator(
  $: EngineInterface,
  session: string,
  worker: Worker,
  project: string,
  text: string | null,
  to: Request['to'],
  isAgain: boolean,
): Promise<void> {
  if (!text) return await tell($, `The coordinator cannot be asked about ${oneLine(worker.name)}: its name has an unexpected form.`)
  const key = `${project}/${worker.name}`
  if (sending.has(key)) return
  sending.add(key)
  try {
    await refresh($, 'user')
    const now = await read($, view)
    const found = now?.session === session && now.board?.project === project ? findWorker(now.board, worker.name) : undefined
    if (!found) return await tell($, `${worker.name} is no longer listed.`)
    if (now?.problem) return await tell($, `Nothing was sent about ${worker.name}. ${oneLine(now.problem)}`)
    if (!isSame(found, worker)) return await tell($, `${worker.name} has just changed. Nothing was sent.`)
    const minute = Math.floor((await $.clock.now()) / 60_000)
    if (!isAgain && requestOf(await read($, requests), project, found, minute)) return await tell($, `The coordinator was already asked about ${worker.name}.`)
    await tell($, `Asking the coordinator to ${to.toLowerCase()} ${worker.name}`)
    // Another conversation cannot answer, and the user can have left since the press.
    if ((await $.session.id()) !== session) return
    const button = to === 'Resolve' ? 'Resolve and Yes' : 'Reopen'
    const sent = await $.prompt.submit({ text, asUser: true, consent: `Pressed ${button} for ${worker.name}` })
    if (sent.drop) return await tell($, `The coordinator was not asked about ${worker.name}. ${oneLine(sent.drop)}`)
    await update($, requests, all => ({ ...all, [key]: { to, updated: worker.updated, minute } }))
  } finally {
    sending.delete(key)
  }
}

/** What the coordinator was asked to do with a worker and has not recorded yet, or nothing. */
function requestOf(asked: Record<string, Request>, project: string, worker: Worker, nowMinute: number): string {
  const request = asked[`${project}/${worker.name}`]
  const isPending = request?.updated === worker.updated && nowMinute - request.minute < REQUEST_MINUTES
  return isPending && isResolved(worker) === (request.to === 'Reopen') ? `${request.to} Requested` : ''
}

/** Puts a question about a worker in the prompt. The user can change it, and it costs nothing until they send it. */
async function draftQuestion($: EngineInterface, session: string, worker: Worker, project: string, surface: RenderSurface): Promise<void> {
  const text = question(worker, project)
  if (!text) return await tell($, `The coordinator cannot be asked about ${oneLine(worker.name)}: its name has an unexpected form.`)
  const draft = (await $.prompt.read()).text
  if ((await $.session.id()) !== session) return
  // Never replaces the draft: the user can have typed since it was read.
  const filled = await $.prompt.fill({ text: draft.trim() ? `\n\n${text}` : text, mode: 'append' })
  if (!filled.isFilled) return await copy($, surface, text, 'The question could not be put in the prompt.')
  await tell($, `The question about ${worker.name} is in the prompt. Send it from there.`)
}

/** With isInRow, No has the key of Resolve in a row of VS Code and so keeps the keyboard. Reopens a resolved worker, or asks for a second press to resolve an open one, whichever the button said. */
async function offerResolve(
  $: EngineInterface,
  session: string,
  worker: Worker,
  project: string,
  drawn: Worker,
  isAgain: boolean,
  isInRow = false,
): Promise<void> {
  const isReopening = isResolved(drawn)
  if (isResolved(worker) !== isReopening) {
    return await tell($, `${oneLine(worker.name)} has just been ${isReopening ? 'reopened' : 'resolved'}.`)
  }
  if (!isSame(worker, drawn)) return await tell($, `${worker.name} has just changed. Nothing was sent.`)
  if (isReopening) return await askCoordinator($, session, worker, project, reopening(worker, project), 'Reopen', isAgain)
  const text = approval(worker, project)
  if (!text) return await askCoordinator($, session, worker, project, text, 'Resolve', isAgain)
  await update($, page, now => ({ ...within(now, project), resolving: { project, worker: worker.name, updated: worker.updated } }))
  if (!isInRow) await focusSafely($, 'cancel', worker.name)
}

async function keep($: EngineInterface, worker: Worker, isInRow = false): Promise<void> {
  await update($, page, now => (now.resolving?.worker === worker.name ? { ...now, resolving: null } : now))
  if (!isInRow) await focusSafely($, 'resolve', worker.name)
}

/** Keeps Enter off Yes, which can take the place of a highlighted button: on a button in the details, on the worker in the list. */
async function focusSafely($: EngineInterface, button: string, name: string): Promise<void> {
  const key = (await read($, page)).worker === null ? `worker:${name}` : button
  await moveFocus($, key)
}

/**
 * Keeps the keyboard in the panel after a press. VS Code ignores which element should have it, and takes it away when the
 * pressed button is gone. Asked for the whole panel, it starts at the top, unless Claude is busy or the prompt has text.
 */
async function moveFocus($: EngineInterface, key: string): Promise<void> {
  await $.ui.focus({ requestId: PANE, key }).catch(() => undefined)
  const surfaces = await $.session.surfaces()
  if (surfaces.includes('vscode') && !surfaces.includes('terminal')) await open($, true).catch(() => undefined)
}

/** Leaves the work to the coordinator, which stops the worker, saves what is left, and cleans up its worktree. */
async function resolve(
  $: EngineInterface,
  session: string,
  worker: Worker,
  project: string,
  drawn: Worker,
  isAgain: boolean,
): Promise<void> {
  if (!isSame(worker, drawn)) return await tell($, `${worker.name} has just changed. Nothing was sent.`)
  // A second press at the same moment must not ask twice.
  let isFirst = false
  await update($, page, now => {
    isFirst = isResolving(now, worker, project)
    return isFirst ? { ...now, resolving: null } : now
  })
  if (!isFirst) return
  await show($, project, null, `worker:${worker.name}`)
  await askCoordinator($, session, worker, project, approval(worker, project), 'Resolve', isAgain)
}

/** The first press was about the worker as it was then, not about one that has changed or been reopened since. */
function isResolving({ resolving }: Page, worker: Worker, project: string): boolean {
  return resolving?.project === project && resolving.worker === worker.name && resolving.updated === worker.updated
}

async function show($: EngineInterface, project: string, name: string | null, focus: string): Promise<void> {
  renewField(within(await read($, page), project).search) // The list still has it when the user comes back.
  await update($, page, now => ({ ...within(now, project), worker: name, isTyping: false, resolving: null }))
  await moveFocus($, focus)
}

/** What the page holds for this project. The highlight, details, and search of another one mean nothing here. */
function within(state: Page, project: string): Page {
  return state.project === project ? state : { ...LIST, project, isResolvedShown: state.isResolvedShown, folded: state.folded }
}

/** The groups with what the search finds, most urgent first. */
function fitting(board: Board, { isResolvedShown, search }: Page): Group[] {
  const groups = [...board.groups, { key: 'resolved', workers: (isResolvedShown && board.resolved_workers) || [] }]
  return search ? groups.map(({ key, workers }) => ({ key, workers: workers.filter(worker => fit(worker, search)) })) : groups
}

type Section = Group & { count: number; isFolded: boolean }

/**
 * The groups as listed, a folded one without its workers. A search looks into those too. A very long list loses its idle
 * and resolved workers, or in a search the ones that fit least.
 */
function listGroups(board: Board, state: Page): Section[] {
  const groups = fitting(board, state).filter(group => group.workers.length)
    .map(group => ({ ...group, count: group.workers.length, isFolded: !state.search && state.folded.includes(group.key) }))
  const all = groups.filter(group => !group.isFolded).flatMap(group => group.workers)
  const kept = new Set((state.search ? byFit(all, state.search) : all).slice(0, LIST_LIMIT))
  return groups.map(group => ({ ...group, workers: group.workers.filter(worker => kept.has(worker)) }))
    .filter(group => group.isFolded || group.workers.length)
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

/** Folds or unfolds a group of the list. */
async function fold($: EngineInterface, key: string, surface: RenderSurface): Promise<void> {
  // In the terminal the highlight stays on the heading. Until it is there, no key may act on what has its position.
  const change = surface === 'terminal' ? ++changes : null
  if (change !== null) {
    drawn = ''
    unsettled = change
  }
  await update($, page, now => ({
    ...now, folded: now.folded.includes(key) ? now.folded.filter(other => other !== key) : [...now.folded, key],
  }))
  if (change === null) return // VS Code keeps the keyboard on the button.
  const moved = await $.ui.focus({ requestId: PANE, key: `group:${key}` }).catch(() => ({ deny: 'failed' }))
  if (!moved.deny && unsettled === change) unsettled = null
}

/** The resolved workers are read only while they are shown. */
async function toggleResolved($: EngineInterface): Promise<void> {
  await update($, page, now => ({
    ...now, isResolvedShown: !now.isResolvedShown, folded: now.folded.filter(key => key !== 'resolved'),
  }))
  await refresh($, 'user')
}

/** Acts on the worker of a row, as the board has it now. */
async function actOnRow(
  $: EngineInterface,
  session: string,
  project: string,
  name: string,
  action: (worker: Worker) => Promise<void>,
): Promise<void> {
  if ((await $.session.id()) !== session) return
  const board = (await read($, view))?.board
  const worker = board?.project === project ? findWorker(board, name) : undefined
  if (worker) await action(worker)
  else await tell($, `${name} is no longer listed.`)
}

/** Opens the worker of a row, which the button names, so nothing has to be highlighted. */
async function openRow($: EngineInterface, session: string, project: string, name: string): Promise<void> {
  if ((await $.session.id()) === session) await useSession($, project, name, 'tab', 'vscode')
}

/** Puts the highlight back on the worker that the keys act on. They wait until that worked for the latest change. */
async function rejoin($: EngineInterface, change: number): Promise<void> {
  if (unsettled !== change) return // A later change has a turn of its own.
  const board = (await read($, view))?.board
  const state = await read($, page)
  const target = board && targetOf(board, state)
  if (board && within(state, board.project).isTyping) return // The highlight would take the keyboard from the field.
  const isOnHeading = board && heading !== null && state.worker === null && state.search === '' && listGroups(board, state).some(group => `group:${group.key}` === heading)
  if (isOnHeading && heading !== null) {
    const moved = await $.ui.focus({ requestId: PANE, key: heading }).catch(() => ({ deny: 'failed' }))
    if (moved.deny) return
  } else if (target && (state.worker === null || state.project !== board.project)) {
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

/** The same in VS Code, where the field is always there and the user goes on to the list with Tab. */
async function searchInEditor($: EngineInterface, project: string, text: string, field: number): Promise<void> {
  const board = (await read($, view))?.board
  await update($, page, now => {
    // The text of a field that is gone can arrive after the search was cleared.
    if (board?.project !== project || field !== searches || within(now, project).worker !== null) return now
    const next = { ...within(now, project), search: text.trim(), isTyping: false, resolving: null }
    return { ...next, selected: next.search ? bestOf(board, next)?.name ?? null : null }
  })
}

/** Shows the details of the best match. VS Code empties the field on Enter, so without a match the text comes back. */
async function showBest($: EngineInterface, project: string, text: string, field: number): Promise<void> {
  if (!text.trim() || field !== searches) return
  await searchInEditor($, project, text, field)
  const board = (await read($, view))?.board
  const state = { ...within(await read($, page), project), search: text.trim() }
  if (field !== searches || board?.project !== project) return // Cleared or left in the meantime.
  const best = bestOf(board, state)
  if (best) return await show($, project, best.name, 'back')
  renewField(text)
  $.ui.invalidate('ui.render')
  await moveFocus($, `search:${searches}`)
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

/** Back to the list as it is at first, with an empty field. */
async function clearPage($: EngineInterface): Promise<void> {
  renewField('')
  await update($, page, now => ({ ...LIST, folded: now.folded }))
}

/** A field keeps what was typed in it for as long as its key is the same. */
function renewField(text: string): void {
  searches += 1
  fieldStart = text
}

async function clearSearch($: EngineInterface): Promise<void> {
  renewField('')
  await update($, page, now => ({ ...now, isTyping: false, search: '' }))
}

/** An address is free text, which can also be the name of something that every object has. */
function costOf(spent: Record<string, string>, worker: Worker): string {
  const id = worker.address ?? ''
  return Object.hasOwn(spent, id) ? spent[id] ?? '' : ''
}

/** What to know first: the state, and what stands in the way of opening the session. */
function summary(worker: Worker, nowMinute: number, isStale: boolean, request: string): [string, string][] {
  const rows: [string, string][] = [['Board Status', `${oneLine(worker.status)}, updated ${ago(worker.updated, nowMinute)}`]]
  if (request) rows.push(['Coordinator', request])
  if (worker.undelivered) rows.push(['Undelivered', `${worker.undelivered} message${worker.undelivered > 1 ? 's' : ''}`])
  const session = sessionOf(worker)
  if (typeof session === 'string') rows.push(['Session', session])
  else if (isResolved(worker)) rows.push(['Session', 'Ask the coordinator to reopen it before you give it work.'])
  if (isStale) rows.push(['Note', 'Idle for over 7 days'])
  return rows
}

function details(worker: Worker, cost: string): [string, string][] {
  // The first boards had no harness. The coordinator runs their managed workers with Codex.
  const cli = [oneLine(worker.harness ?? (worker.backend === 'managed' ? 'codex' : worker.backend)), worker.backend === 'managed' ? 'managed' : 'native']
  return [
    ['Model', `${oneLine(worker.model) || 'CLI default'} (${cli.filter(Boolean).join(', ')})`],
    ['Cost', cost ? `${cost}${cost.includes('$') ? ', estimated' : ''}` : costSource(worker) ? 'None found' : 'Not available'],
    ['Branch', oneLine(worker.branch) || 'None'],
  ]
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
  heading = null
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
    await clearPage($)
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
    if (!moved.deny) heading = e.element?.startsWith('group:') ? e.element : null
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
    const asked = await read($, requests)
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
      // VS Code marks a main action only by drawing the others dim.
      isEditor ? isUsable && <Button key={id} label={EDITOR_LABELS[id] ?? label} dimColor={!MAIN.includes(id)} onPress={onPress} /> : <Button key={id} label={label} hotkey={label.charAt(at).toLowerCase()} onPress={onPress}>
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
    // In the terminal a key can act on another worker than the one it was drawn for.
    const asSeen = (worker: Worker) => (target?.name === worker.name ? target : worker)
    const isRequested = target !== undefined && requestOf(asked, board.project, target, now.nowMinute) !== ''
    const isAsking = isActing && isResolving(state, target, board.project)
    const back = name !== null && key('back', 'Back', () => show($, board.project, null, `worker:${name}`))
    const keys = (
      <Box flexWrap="wrap">
        {!(isEditor && isAsking) && back}
        {target && isAsking && !isEditor && <Text color="warning">Resolve {oneLine(target.name)}?</Text>}
        {isAsking && key('confirm', 'Yes', () => run((worker, of) => resolve($, now.session, worker, of, asSeen(worker), isRequested)))}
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
          key('ask', 'Ask', () => run((worker, of) => draftQuestion($, now.session, worker, of, e.surface)), question(target, board.project) !== null)
        )}
        {target && isActing && !isAsking && (
          key('resolve', isResolved(target) ? 'Reopen' : 'Resolve', () => run((worker, of) => offerResolve($, now.session, worker, of, asSeen(worker), isRequested)), question(target, board.project) !== null)
        )}
        {name === null && !isEditor && !isAsking && key('find', '/ Search', () => startSearch($, board.project))}
      </Box>
    )
    // The buttons stay without the keyboard too: entering the pane highlights by position, before it draws again.
    const legend = (...wordings: string[]) => {
      const choices = e.props.isFocused ? wordings : enterKey ? [`${enterKey} or click to enter`, `${enterKey} to enter`] : ['Click to enter']
      return (
        <Box flexDirection="column">
          {isEditor && isAsking && target && (
            <Box flexDirection="column" rowGap={1} paddingBottom={1}>
              {back}
              <Box flexDirection="column">
                <Text bold>Resolve {oneLine(target.name)}?</Text>
                <Text>{RESOLVING}</Text>
              </Box>
            </Box>
          )}
          {keys}
          {!isEditor && isAsking && <Text dimColor>{RESOLVING}</Text>}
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
      const line = ([label, value]: [string, string]) => <Text><Text dimColor>{label}: </Text>{value}</Text>
      return (
        <Box flexDirection="column">
          {hints}
          <Box flexDirection="column" overflowY="scroll" rowGap={1}>
            {notice}
            <Box flexDirection="column">
              <Text bold>{oneLine(worker.name)}</Text>
              {summary(worker, now.nowMinute, isStale(board, worker, now.nowMinute), requestOf(asked, board.project, worker, now.nowMinute)).map(line)}
              <Text><Text dimColor>PR: </Text>{url ? <Link href={url} /> : oneLine(worker.pr) || 'None'}</Text>
            </Box>
            <Box flexDirection="column">
              <Text bold>{isResolved(worker) ? 'Final Checkpoint' : 'Last Checkpoint'}</Text>
              <Text>{clean(worker.checkpoint) || 'None'}</Text>
            </Box>
            <Box flexDirection="column">
              <Text bold>Role</Text>
              <Text>{clean(worker.role) || 'None'}</Text>
            </Box>
            <Box flexDirection="column">
              <Text bold>Details</Text>
              {details(worker, costOf(spent, worker)).map(line)}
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
    const order = JSON.stringify([
      now.session, board.project, state.isTyping, state.search !== '', groups.map(group => [group.key, group.isFolded, ...group.workers.map(worker => worker.name)]),
    ])
    if (drawn && order !== drawn && (target || heading) && !state.isTyping && !isEditor && e.props.isFocused) {
      const change = ++changes
      unsettled = change
      $.clock.after(SETTLE_MS, () => void rejoin($, change).catch(() => undefined))
    }
    if (!isEditor) drawn = order
    const pullWidth = Math.max(0, ...all.map(worker => pullLabel(worker).length))
    // Two spaces before each column. What does not fit is dropped here, because a wrapped row is hard to read.
    const room = width - (STATUS_WIDTH + 2)
    const isAgeShown = room - (AGE_WIDTH + 2) >= NAME_MINIMUM
    const costWidth = Math.max(0, ...all.map(worker => costOf(spent, worker).length))
    const costRoom = costWidth && costWidth + 2
    const isCostShown = costWidth > 0 && room - (AGE_WIDTH + 2) - costRoom >= NAME_MINIMUM
    const isPullShown = pullWidth > 0 && room - (AGE_WIDTH + 2) - costRoom - (pullWidth + 2) >= NAME_MINIMUM
    const nameRoom = Math.max(1, room - (isAgeShown ? AGE_WIDTH + 2 : 0) - (isCostShown ? costRoom : 0) - (isPullShown ? pullWidth + 2 : 0))
    const nameWidth = Math.min(nameRoom, Math.max(0, ...all.map(worker => oneLine(worker.name).length)))
    // In VS Code a click on a row shows the details, so opening has a button of its own there.
    const usable = !isEditor ? [] : all.filter(worker => typeof sessionOf(worker) !== 'string')
    const links = isWindows ? [] : await Promise.all(usable.map(worker => chatLink($, worker)))
    const quick = new Set(usable.filter((_, index) => isWindows || links[index]).map(worker => worker.name))
    const flagsOf = (worker: Worker) => [
      requestOf(asked, board.project, worker, now.nowMinute), isStale(board, worker, now.nowMinute) && 'Stale',
      worker.undelivered && `${worker.undelivered} Undelivered`,
    ].filter(Boolean).join(', ')
    const row = (worker: Worker) => {
      const flags = flagsOf(worker)
      const note = needsUser(worker) ? cut(oneLine(worker.checkpoint), width) : ''
      return (
        <Box flexDirection="column">
          <Button key={`worker:${worker.name}`} plain autoFocus={worker === first || undefined} onPress={() => show($, board.project, worker.name, 'back')}>
            <Text bold={worker === target}>{cut(oneLine(worker.name), nameWidth).padEnd(nameWidth)}</Text>{'  '}
            <Text color={STATUS_COLORS[worker.status]}>{cut(oneLine(worker.status), STATUS_WIDTH).padEnd(STATUS_WIDTH)}</Text>
            {isAgeShown && `  ${age(worker.updated, now.nowMinute).padStart(AGE_WIDTH)}`}
            {isCostShown && `  ${costOf(spent, worker).padStart(costWidth)}`}
            {isPullShown && `  ${pullLabel(worker).padEnd(pullWidth)}`}
          </Button>
          {(flags || note) && (
            <Box paddingLeft={2}>
              <Text wrap="truncate-end">
                {flags && <Text color="warning">{flags}{note && '  '}</Text>}
                <Text dimColor>{note}</Text>
              </Text>
            </Box>
          )}
        </Box>
      )
    }
    // VS Code never wraps or cuts a button, and its letters are narrower than a cell. So the worker is text, which wraps.
    const editorRow = (worker: Worker) => {
      const { name: of } = worker
      const flags = flagsOf(worker)
      const facts = [`Updated ${ago(worker.updated, now.nowMinute)}`, costOf(spent, worker), pullLabel(worker)].filter(Boolean)
      const isAsked = isResolving(state, worker, board.project)
      const canAsk = question(worker, board.project) !== null && !requestOf(asked, board.project, worker, now.nowMinute)
      const press = (action: (worker: Worker) => Promise<void>) => () => actOnRow($, now.session, board.project, of, action)
      const isBeside = width >= SIDE_BY_SIDE && !isAsked
      const status = (
        <Text>
          <Text color={STATUS_COLORS[worker.status]}>{oneLine(worker.status)}</Text>
          <Text dimColor> · {facts.join(' · ')}</Text>
          {flags && <Text color="warning"> · {flags}</Text>}
        </Text>
      )
      const checkpoint = worker.checkpoint && !isAsked && <Text dimColor wrap="truncate-end">{cut(oneLine(worker.checkpoint), CHECKPOINT_LIMIT)}</Text>
      // The question pushes the buttons down, so that the second click of a double click on Resolve meets no button.
      // They stay in the same place of the tree, or VS Code would take the keyboard from them.
      return (
        <Box flexDirection="column">
          <Box flexDirection={isBeside ? 'row' : 'column'} flexWrap="nowrap" columnGap={1}>
            <Box flexDirection="column" flexGrow={1} flexShrink={1} minWidth={0}>
              <Text bold>{oneLine(of)}</Text>
              {!isBeside && status}
              {!isBeside && checkpoint}
              {isAsked && <Text bold>Resolve {oneLine(of)}?</Text>}
              {isAsked && <Text>{RESOLVING}</Text>}
            </Box>
            <Box columnGap={1} flexShrink={0}>
              {!isAsked && quick.has(of) && <Button key={`open:${of}`} label="Open" onPress={() => openRow($, now.session, board.project, of)} />}
              {!isAsked && <Button key={`worker:${of}`} label="Details" dimColor onPress={() => show($, board.project, of, 'back')} />}
              {!isAsked && canAsk && (
                <Button
                  key={`resolve:${of}`} label={isResolved(worker) ? 'Reopen' : 'Resolve'} dimColor
                  onPress={press(found => offerResolve($, now.session, found, board.project, worker, false, true))}
                />
              )}
              {isAsked && <Button key={`resolve:${of}`} label="No" onPress={press(found => keep($, found, true))} />}
              {isAsked && <Button key={`confirm:${of}`} label="Yes" dimColor onPress={press(found => resolve($, now.session, found, board.project, worker, false))} />}
            </Box>
          </Box>
          {isBeside && status}
          {isBeside && checkpoint}
        </Box>
      )
    }
    // The helper sends only the newest resolved workers.
    const found = fitting(board, state).reduce((sum, group) => sum + group.workers.length, 0)
    const unsent = isResolvedShown && board.resolved_workers ? board.resolved - board.resolved_workers.length : 0
    const listed = fitting(board, { ...state, search: '' }).reduce((sum, group) => sum + group.workers.length, 0)
    const kind = isResolvedShown ? 'workers' : 'open workers'
    const inFolded = groups.reduce((sum, group) => sum + (group.isFolded ? group.count : 0), 0)
    const left = found - all.length - inFolded + (state.search ? 0 : Math.max(0, unsent))
    // In VS Code the resolved workers always have a heading, because it is the only way to show and hide them.
    const resolvedFound = fitting(board, state).find(group => group.key === 'resolved')?.workers.length ?? 0
    const sections = isEditor && board.resolved > 0 && !groups.some(group => group.key === 'resolved')
      ? [...groups, { key: 'resolved', workers: [], count: state.search && isResolvedShown ? resolvedFound : board.resolved, isFolded: !isResolvedShown }]
      : groups
    const headingOf = ({ key: id, count, isFolded }: Section) => {
      const isShownResolved = isEditor && id === 'resolved'
      const words = `${GROUP_LABELS[id] ?? oneLine(id)} (${isShownResolved && !state.search ? board.resolved : count})`
      // Folded in a terminal, the resolved workers are shown all the same.
      const toggle = () => (isShownResolved && !(isResolvedShown && isFolded) ? toggleResolved($) : fold($, id, e.surface))
      if (isEditor) {
        return (
          <Box backgroundColor="bashMessageBackgroundColor" width="100%" columnGap={1}>
            {(!state.search || isShownResolved) && <Button key={`group:${id}`} label={isFolded ? '▶' : '▼'} dimColor onPress={toggle} />}
            <Text bold color={id === 'waiting_on_you' ? 'error' : undefined}>{words}</Text>
          </Box>
        )
      }
      if (state.search || state.isTyping) return <Text bold>{words}</Text>
      return <Button key={`group:${id}`} plain onPress={toggle}><Text bold>{isFolded ? '▸' : '▾'} {words}</Text></Button>
    }
    const list = (
      <Box flexDirection="column" overflowY="scroll" rowGap={1}>
        {notice}
        {!groups.some(group => state.search || group.key !== 'resolved') && <Text dimColor>{state.search ? `No ${kind} match.` : 'No open workers. Ask the coordinator to start one.'}</Text>}
        {sections.map(group => (isEditor
          ? <Box flexDirection="column" rowGap={1}>{headingOf(group)}{group.workers.map(editorRow)}</Box>
          // The heading comes after its workers, so that they stay the first stops of the highlight.
          : <Box flexDirection="column-reverse"><Box flexDirection="column">{group.workers.map(row)}</Box>{headingOf(group)}</Box>
        ))}
        {left > 0 && <Text dimColor>{left} more not shown. Ask the coordinator about them.</Text>}
        {!isEditor && board.resolved > 0 && (
          key('resolved', isResolvedShown ? 'Hide Resolved' : `Show Resolved: ${board.resolved}`, () => toggleResolved($), true, isResolvedShown ? 0 : 1)
        )}
      </Box>
    )
    if (state.isTyping && !isEditor) {
      // The field is the first stop, so that it keeps the keyboard while the list below it changes.
      return (
        <Box flexDirection="column">
          <Box flexDirection="column" flexShrink={0}>
            <Text wrap="truncate-end"><Text dimColor>Project: </Text><Text bold>{oneLine(board.project)}</Text></Text>
            <Input
              key={`search:${searches}`}
              label="/"
              placeholder="name, status, branch, role, or note"
              submitLabel="done"
              onInput={text => search($, board.project, text)}
              onSubmit={() => enterList($)}
            />
            <Text dimColor wrap="truncate-end">Enter to the list · Esc clears</Text>
            <Text> </Text>
          </Box>
          {list}
        </Box>
      )
    }
    if (isEditor) {
      const field = searches
      return (
        <Box flexDirection="column" rowGap={1}>
          <Text wrap="truncate-end"><Text dimColor>Project: </Text><Text bold>{oneLine(board.project)}</Text></Text>
          <Box flexDirection="column">
            <Input
              key={`search:${searches}`}
              label="Search"
              placeholder="name, status, or note"
              value={fieldStart}
              onInput={text => searchInEditor($, board.project, text, field)}
              onSubmit={text => showBest($, board.project, text, field)}
            />
            {state.search && (
              <Box columnGap={1}>
                {found > 0 && <Text dimColor>{found} of {listed} {kind} match</Text>}
                {key('clear', 'Clear Search', async () => {
                  await clearSearch($)
                  await moveFocus($, `search:${searches}`)
                })}
              </Box>
            )}
          </Box>
          {list}
        </Box>
      )
    }
    // Drawn from the bottom up, so that the workers are the first stops of the highlight, whatever keys are above them.
    const header = (
      <Box flexDirection="column" flexShrink={0}>
        <Text wrap="truncate-end"><Text dimColor>Project: </Text><Text bold>{oneLine(board.project)}</Text></Text>
        {state.search ? legend(`/${oneLine(state.search)} · ${found} of ${listed} match · Esc clears`, `/${oneLine(state.search)} · Esc clears`) : legend(
          [all.length && '↑↓ move · Enter details', board.resolved && 'h resolved', 'Esc to prompt'].filter(Boolean).join(' · '),
          [all.length && '↑↓ · Enter', board.resolved && 'h', 'Esc'].filter(Boolean).join(' · '),
        )}
      </Box>
    )
    return <Box flexDirection="column-reverse" justifyContent="flex-end">{list}{header}</Box>
  })
}
