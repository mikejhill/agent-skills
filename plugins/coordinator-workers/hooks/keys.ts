/** Finds the key with which the user goes to the panel. */
import type { EngineInterface } from 'claude-code'

const DEFAULT = 'ctrl+x tab'

/** The shortest key that leads to it, as the panel names it, or nothing if the user took the only one away. */
export async function panelKey($: EngineInterface): Promise<string | null> {
  const home = (await $.env.get('USERPROFILE')) || (await $.env.get('HOME')) || ''
  const config = (await $.env.get('CLAUDE_CONFIG_DIR')) || `${home}/.claude`
  try {
    return keyIn(await $.fs.read(`${config}/keybindings.json`))
  } catch {
    return keyIn('{}') // Most users have no such file.
  }
}

export function keyIn(text: string): string | null {
  const { bindings } = JSON.parse(text) as { bindings?: { context?: string; bindings?: Record<string, unknown> }[] }
  const chat = (bindings ?? []).filter(({ context }) => context === 'Chat').map(block => block.bindings ?? {})
  const actions = new Map<string, unknown>([[DEFAULT, 'abovePrompt:focus'], ...chat.flatMap(keys => Object.entries(keys))
    .map(([key, action]): [string, unknown] => [key.toLowerCase(), action])])
  const [shortest] = [...actions]
    .filter(([key, action]) => action === 'abovePrompt:focus' && /^[\x21-\x7e]+(?: [\x21-\x7e]+)*$/.test(key) && key.length <= 20)
    .map(([key]) => key)
    .sort((a, b) => a.length - b.length)
  return shortest?.replace(/[^+ ]+/g, part => part.charAt(0).toUpperCase() + part.slice(1)) ?? null
}
