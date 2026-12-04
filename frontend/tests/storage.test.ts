import assert from 'node:assert/strict'
import test from 'node:test'
import {
  loadLastConversation,
  loadTheme,
  saveLastConversation,
  saveTheme,
} from '../src/lib/storage.ts'

class MemoryStorage implements Storage {
  private readonly store = new Map<string, string>()

  get length(): number {
    return this.store.size
  }

  clear(): void {
    this.store.clear()
  }

  getItem(key: string): string | null {
    return this.store.get(key) ?? null
  }

  key(index: number): string | null {
    return [...this.store.keys()][index] ?? null
  }

  removeItem(key: string): void {
    this.store.delete(key)
  }

  setItem(key: string, value: string): void {
    this.store.set(key, value)
  }
}

function installStorage(storage: Storage = new MemoryStorage()): Storage {
  ;(globalThis as { localStorage?: Storage }).localStorage = storage
  return storage
}

test('thema wordt bewaard en gevalideerd', () => {
  const storage = installStorage()

  assert.equal(loadTheme(), null)
  saveTheme('dark')
  assert.equal(loadTheme(), 'dark')

  storage.setItem('chatai.theme', 'paars')
  assert.equal(loadTheme(), null)
})

test('laatste gesprek wordt bewaard en gewist', () => {
  installStorage()

  assert.equal(loadLastConversation(), null)
  saveLastConversation('abc-123')
  assert.equal(loadLastConversation(), 'abc-123')

  saveLastConversation(null)
  assert.equal(loadLastConversation(), null)
})

test('kapotte opslag levert null op in plaats van een crash', () => {
  installStorage({
    getItem(): string | null {
      throw new Error('geblokkeerd')
    },
    setItem(): void {
      throw new Error('geblokkeerd')
    },
    removeItem(): void {
      throw new Error('geblokkeerd')
    },
    clear(): void {},
    key(): string | null {
      return null
    },
    get length(): number {
      return 0
    },
  } as Storage)

  assert.equal(loadTheme(), null)
  assert.equal(loadLastConversation(), null)
  saveTheme('light')
  saveLastConversation('x')
})
