/** Finds workers by what the user types after `/`. */
import type { Worker } from '../types'
import { clean, oneLine, pullLabel } from './format'

/** How well the letters of a term appear in a name in their order: 0 if they do not. */
function closeness(term: string, name: string): number {
  const at = name.indexOf(term)
  if (at >= 0) return 1000 - at + (at === 0 || name[at - 1] === '-' ? 500 : 0)
  let from = 0
  let first = -1
  for (const letter of term) {
    const found = name.indexOf(letter, from)
    if (found < 0) return 0
    if (first < 0) first = found
    from = found + 1
  }
  return Math.max(1, 500 - (from - first - term.length) * 10 - first)
}

/**
 * How well a worker fits, or 0 if a term does not fit at all. A name may lack letters in between, as in `lgfx` for
 * `login-fix`. The longer texts have to hold the term as it is, because almost any few letters appear in them somewhere.
 */
export function fit(worker: Worker, search: string): number {
  const name = oneLine(worker.name).toLowerCase()
  const texts = [worker.status, worker.branch, pullLabel(worker), worker.pr, worker.role, worker.checkpoint].map(text => clean(text).toLowerCase())
  let total = 1
  for (const term of search.toLowerCase().split(/\s+/).filter(Boolean)) {
    const found = closeness(term, name) || (texts.some(text => text.includes(term)) ? 1 : 0)
    if (!found) return 0
    total += found
  }
  return total
}
