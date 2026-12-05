import assert from 'node:assert/strict'
import test from 'node:test'
import {
  clampSidebarWidth,
  loadLastConversation,
  loadPalette,
  loadSidebarCollapsed,
  loadSidebarWidth,
  loadStyle,
  loadTheme,
  saveLastConversation,
  savePalette,
  saveSidebarCollapsed,
  saveSidebarWidth,
  saveStyle,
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

test('theme is stored and validated', () => {
  const storage = installStorage()

  assert.equal(loadTheme(), null)
  saveTheme('dark')
  assert.equal(loadTheme(), 'dark')

  storage.setItem('chatai.theme', 'paars')
  assert.equal(loadTheme(), null)
})

test('style, palette and sidebar are stored and validated', () => {
  const storage = installStorage()

  assert.equal(loadStyle(), null)
  saveStyle('salon')
  assert.equal(loadStyle(), 'salon')
  storage.setItem('chatai.style', 'neon')
  assert.equal(loadStyle(), null)

  assert.equal(loadPalette(), null)
  savePalette('forest')
  assert.equal(loadPalette(), 'forest')
  storage.setItem('chatai.palette', 'neon')
  assert.equal(loadPalette(), null)

  assert.equal(loadSidebarCollapsed(), false)
  saveSidebarCollapsed(true)
  assert.equal(loadSidebarCollapsed(), true)
  saveSidebarCollapsed(false)
  assert.equal(loadSidebarCollapsed(), false)
})

test('sidebar width is stored and kept within bounds', () => {
  const storage = installStorage()

  assert.equal(loadSidebarWidth(), 264)
  saveSidebarWidth(320)
  assert.equal(loadSidebarWidth(), 320)

  storage.setItem('chatai.sidebar-width', '9000')
  assert.equal(loadSidebarWidth(), 480)
  storage.setItem('chatai.sidebar-width', 'breed')
  assert.equal(loadSidebarWidth(), 264)
  assert.equal(clampSidebarWidth(10), 220)
})

test('last conversation is stored and cleared', () => {
  installStorage()

  assert.equal(loadLastConversation(), null)
  saveLastConversation('abc-123')
  assert.equal(loadLastConversation(), 'abc-123')

  saveLastConversation(null)
  assert.equal(loadLastConversation(), null)
})

test('broken storage returns null instead of crashing', () => {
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
  assert.equal(loadStyle(), null)
  assert.equal(loadPalette(), null)
  assert.equal(loadSidebarCollapsed(), false)
  assert.equal(loadSidebarWidth(), 264)
  assert.equal(loadLastConversation(), null)
  saveStyle('line')
  savePalette('ink')
  saveSidebarCollapsed(true)
  saveSidebarWidth(300)
  saveTheme('light')
  saveLastConversation('x')
})
