/**
 * The user's own API keys, per provider.
 *
 * A key lives in this browser only: by default until the tab closes
 * (sessionStorage), and in localStorage when the user asks to remember it.
 */
const KEYS_KEY = 'chatai.api-keys'

export type ApiKeys = Record<string, string>

type Area = 'sessionStorage' | 'localStorage'

function read(area: Area): ApiKeys {
  try {
    const value: unknown = JSON.parse(globalThis[area].getItem(KEYS_KEY) ?? '{}')
    if (!value || typeof value !== 'object') return {}
    return Object.fromEntries(
      Object.entries(value).filter(
        (entry): entry is [string, string] => typeof entry[1] === 'string' && entry[1] !== '',
      ),
    )
  } catch {
    return {}
  }
}

function write(area: Area, keys: ApiKeys): void {
  try {
    if (Object.keys(keys).length === 0) globalThis[area].removeItem(KEYS_KEY)
    else globalThis[area].setItem(KEYS_KEY, JSON.stringify(keys))
  } catch {
    /* storage blocked: the key then only lives until the page reloads */
  }
}

export function loadKeys(): ApiKeys {
  return { ...read('localStorage'), ...read('sessionStorage') }
}

function without(keys: ApiKeys, provider: string): ApiKeys {
  return Object.fromEntries(Object.entries(keys).filter(([name]) => name !== provider))
}

export function removeKey(provider: string): void {
  write('sessionStorage', without(read('sessionStorage'), provider))
  write('localStorage', without(read('localStorage'), provider))
}

export function saveKey(provider: string, key: string, remember: boolean): void {
  // Never leave an older copy behind in the other place.
  removeKey(provider)
  const area: Area = remember ? 'localStorage' : 'sessionStorage'
  write(area, { ...read(area), [provider]: key })
}
