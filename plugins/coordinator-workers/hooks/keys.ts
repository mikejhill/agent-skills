/** Finds the key with which the user goes to the panel. */
import type { EngineInterface } from 'claude-code'

const DEFAULT = 'Ctrl+X Tab'

/** The shortest key that the user bound to it, as the panel names it, or Claude Code's own. */
export async function panelKey($: EngineInterface): Promise<string> {
  const home = (await $.env.get('USERPROFILE')) || (await $.env.get('HOME')) || ''
  const config = (await $.env.get('CLAUDE_CONFIG_DIR')) || `${home}/.claude`
  try {
    return keyIn(await $.fs.read(`${config}/keybindings.json`))
  } catch {
    return DEFAULT // Most users have no such file.
  }
}

export function keyIn(text: string): string {
  const { bindings } = JSON.parse(text) as { bindings?: { context?: string; bindings?: Record<string, unknown> }[] }
  const own = (bindings ?? []).filter(({ context }) => context === 'Chat')
    .flatMap(block => Object.entries(block.bindings ?? {}))
    .filter(([key, action]) => action === 'abovePrompt:focus' && /^[\x21-\x7e]+(?: [\x21-\x7e]+)*$/.test(key) && key.length <= 20)
    .map(([key]) => key)
    .sort((a, b) => a.length - b.length)
  return (own[0] ?? DEFAULT).replace(/[^+ ]+/g, part => part.charAt(0).toUpperCase() + part.slice(1))
}
