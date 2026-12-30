export type Worker = {
  name: string
  role: string
  status: string
  checkpoint: string | null
  /** When the coordinator last recorded it: UTC, as SQLite writes it. */
  updated: string
  harness: string | null
  backend: string | null
  model: string | null
  pr: string | null
  address: string | null
  branch: string | null
  /** The folder it works in. Older skills do not send it. */
  workspace?: string | null
  undelivered: number
  /** Counts the changes of its record. Older skills do not send it. */
  revision?: number | null
}

export type Group = { key: string; workers: Worker[] }

export type Board = {
  project: string
  groups: Group[]
  resolved: number
  /** Days after which an idle worker counts as stale. */
  stale_days: number
  resolved_workers?: Worker[]
}

/** What the last poll found. Times are whole minutes, so that a quiet board redraws once a minute. */
export type View = {
  session: string
  board: Board | null
  /** Every project this session coordinates, the one shown first. */
  projects: string[]
  /** Why there is no fresh answer. With a board, that board is the last good one. */
  problem: string | null
  readMinute: number
  nowMinute: number
}

/** What one worker needs next, from its session, its pull request, and the board as it was then. */
export type Finding = { need: string; reason: string; revision: number | null; undelivered: number }

/** The answer to Status Update, for every worker that was open then. */
export type Report = { minute: number; workers: Record<string, Finding> }

/** What the pane shows: one worker of a project, or the list when there is none. */
export type Page = {
  project: string | null
  worker: string | null
  isResolvedShown: boolean
  /** The groups that show only their heading. */
  folded: string[]
  /** What the list is searched for, or nothing. */
  search: string
  /** Whether the user is typing the search, so that letters are not keys. */
  isTyping: boolean
  /** The worker last highlighted in the list, which the keys act on, or null before there was one. */
  selected: string | null
  /** The last status update, by which the list is grouped until the user goes back to it, or null. */
  report: Report | null
}

/** What the panel says about the coordinator's own conversation, as text, so that it draws again only when that changes. */
export type Context = {
  session: string
  size: string
  /** Whether the prompt cache is gone, so that the next message sends everything anew. */
  isExpired: boolean
  /** What compacts the conversation next, or nothing. */
  next: string
  /** How long ago the last idle compaction did not happen, and why, or nothing. */
  missed: string
}

/** An idle compaction that did not happen, and why. */
export type Missed = { session: string; at: number; reason: string }

/** What is being done with a worker, and since when. */
export type Work = { label: string; minute: number }

declare module 'claude-code' {
  interface PluginState {
    'coordinator-workers': {
      view: Shaped<View | null>
      page: Shaped<Page>
      /** What each worker's session has cost, as text by session ID. */
      costs: Shaped<Record<string, string>>
      context: Shaped<Context | null>
      missed: Shaped<Missed | null>
      /** The workers being resolved or reopened, by project and name. */
      underWay: Shaped<Record<string, Work>>
      /** The sessions in which the user closed the pane. It opens by itself in any other. */
      closedIn: Shaped<string[]>
    }
  }
}
