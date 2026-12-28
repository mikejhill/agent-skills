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
  /** The worker for which the user pressed Resolve once, and when it was last updated then. */
  resolving: { project: string; worker: string; updated: string } | null
}

/** What the user asked the coordinator to do with a worker, and when that worker was last updated then. */
export type Request = { to: 'Resolve' | 'Reopen'; updated: string; minute: number }

declare module 'claude-code' {
  interface PluginState {
    'coordinator-workers': {
      view: Shaped<View | null>
      page: Shaped<Page>
      /** What each worker's session has cost, as text by session ID. */
      costs: Shaped<Record<string, string>>
      /** The last request for each worker, by project and name. */
      requests: Shaped<Record<string, Request>>
      /** The sessions in which the user closed the pane. It opens by itself in any other. */
      closedIn: Shaped<string[]>
    }
  }
}
