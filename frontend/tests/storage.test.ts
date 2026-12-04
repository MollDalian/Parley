import assert from 'node:assert/strict'
import test from 'node:test'
import {
  clearConversation,
  loadConversation,
  loadTheme,
  saveConversation,
  saveTheme,
} from '../src/lib/storage.ts'
import type { ChatMessage } from '../src/lib/types.ts'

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

function installStorage(): MemoryStorage {
  const storage = new MemoryStorage()
  ;(globalThis as { localStorage?: Storage }).localStorage = storage
  return storage
}

function message(id: string, content: string, role: ChatMessage['role'] = 'user'): ChatMessage {
  return { id, role, content, createdAt: 0 }
}

test('gesprek wordt bewaard en teruggelezen', () => {
  installStorage()
  const messages = [message('1', 'Hallo'), message('2', 'Hoi terug', 'assistant')]

  saveConversation(messages)

  assert.deepEqual(loadConversation(), messages)
})

test('lege en foutieve berichten worden niet bewaard', () => {
  installStorage()
  saveConversation([
    message('1', 'Blijft'),
    message('2', '   '),
    { ...message('3', 'fout'), error: 'stuk' },
  ])

  const stored = loadConversation()
  assert.equal(stored.length, 1)
  assert.equal(stored[0].content, 'Blijft')
})

test('hoogstens 60 berichten worden bewaard', () => {
  installStorage()
  const messages = Array.from({ length: 75 }, (_, index) =>
    message(String(index), `bericht ${index}`),
  )

  saveConversation(messages)

  const stored = loadConversation()
  assert.equal(stored.length, 60)
  assert.equal(stored[0].content, 'bericht 15')
  assert.equal(stored.at(-1)?.content, 'bericht 74')
})

test('kapotte JSON levert een leeg gesprek op', () => {
  const storage = installStorage()
  storage.setItem('chatai.conversation.v1', '{niet geldig')

  assert.deepEqual(loadConversation(), [])
})

test('ongeldige items worden uitgefilterd', () => {
  const storage = installStorage()
  storage.setItem(
    'chatai.conversation.v1',
    JSON.stringify([
      { id: '1', role: 'user', content: 'goed', createdAt: 1 },
      { id: 2, role: 'user', content: 'fout id', createdAt: 1 },
      { id: '3', role: 'systeem', content: 'foute rol', createdAt: 1 },
      'geen object',
      null,
    ]),
  )

  const stored = loadConversation()
  assert.equal(stored.length, 1)
  assert.equal(stored[0].content, 'goed')
})

test('nieuw gesprek wist de opslag', () => {
  installStorage()
  saveConversation([message('1', 'Hallo')])

  clearConversation()

  assert.deepEqual(loadConversation(), [])
})

test('thema wordt bewaard en gevalideerd', () => {
  const storage = installStorage()

  assert.equal(loadTheme(), null)
  saveTheme('dark')
  assert.equal(loadTheme(), 'dark')

  storage.setItem('chatai.theme', 'paars')
  assert.equal(loadTheme(), null)
})
