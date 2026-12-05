import assert from 'node:assert/strict'
import test from 'node:test'
import { loadKeys, removeKey, saveKey } from '../src/lib/keys.ts'

function memoryStorage() {
  const data = new Map<string, string>()
  return {
    data,
    getItem: (key: string) => data.get(key) ?? null,
    setItem: (key: string, value: string) => void data.set(key, value),
    removeItem: (key: string) => void data.delete(key),
  }
}

function stubStorage(name: 'localStorage' | 'sessionStorage', value: unknown) {
  Object.defineProperty(globalThis, name, { value, configurable: true })
}

function fresh() {
  const local = memoryStorage()
  const session = memoryStorage()
  stubStorage('localStorage', local)
  stubStorage('sessionStorage', session)
  return { local, session }
}

test('by default a key only lives for the session', () => {
  const { local, session } = fresh()
  saveKey('anthropic', 'key-a', false)

  assert.deepEqual(loadKeys(), { anthropic: 'key-a' })
  assert.equal(local.data.size, 0)
  assert.equal(session.data.size, 1)
})

test('a remembered key goes to localStorage', () => {
  const { local, session } = fresh()
  saveKey('groq', 'key-g', true)

  assert.equal(local.data.size, 1)
  assert.equal(session.data.size, 0)
})

test('saving again leaves no copy in the other place', () => {
  const { local } = fresh()
  saveKey('groq', 'old', true)
  saveKey('groq', 'new', false)

  assert.equal(local.data.size, 0)
  assert.deepEqual(loadKeys(), { groq: 'new' })
})

test('removing one key keeps the others', () => {
  fresh()
  saveKey('groq', 'g', true)
  saveKey('mistral', 'm', true)
  removeKey('groq')

  assert.deepEqual(loadKeys(), { mistral: 'm' })
})

test('broken or unexpected storage counts as empty', () => {
  const { local, session } = fresh()
  local.setItem('chatai.api-keys', 'not json')
  session.setItem('chatai.api-keys', '{"groq": 5, "mistral": ""}')

  assert.deepEqual(loadKeys(), {})
})

test('blocked storage does not throw', () => {
  stubStorage('localStorage', undefined)
  stubStorage('sessionStorage', undefined)

  saveKey('groq', 'g', false)
  assert.deepEqual(loadKeys(), {})
})
