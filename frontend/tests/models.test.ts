import assert from 'node:assert/strict'
import test from 'node:test'
import {
  nextSelection,
  pickModel,
  providerForConversation,
  providerForModel,
} from '../src/lib/models.ts'

test('keeps an exactly chosen model', () => {
  assert.equal(pickModel(['llama3.2:latest', 'qwen2.5:7b'], 'qwen2.5:7b', 'llama3.2'), 'qwen2.5:7b')
})

test('matches a model without a tag to the :latest variant', () => {
  assert.equal(pickModel(['llama3.2:latest'], 'llama3.2', 'llama3.2'), 'llama3.2:latest')
})

test('also matches a tag on the same base name', () => {
  assert.equal(pickModel(['llama3.2:3b', 'llama3.2:latest'], 'llama3.2', 'llama3.2'), 'llama3.2:3b')
})

test('falls back to the default model when the current choice is gone', () => {
  assert.equal(pickModel(['qwen2.5:7b'], 'vanished', 'qwen2.5'), 'qwen2.5:7b')
})

test('falls back to the first model when nothing matches', () => {
  assert.equal(pickModel(['qwen2.5:7b', 'mistral:7b'], '', 'llama3.2'), 'qwen2.5:7b')
})

test('without models the current choice stays', () => {
  assert.equal(pickModel([], 'llama3.2', 'qwen2.5'), 'llama3.2')
})

test('without models and without a choice uses the default model', () => {
  assert.equal(pickModel([], '', 'llama3.2'), 'llama3.2')
})

const PROVIDERS = [
  {
    name: 'ollama',
    label: 'Ollama',
    reachable: true,
    models: ['llama3.2'],
    default_model: 'llama3.2',
    detail: null,
  },
  {
    name: 'openai',
    label: 'OpenAI',
    reachable: true,
    models: ['gpt-4o'],
    default_model: 'gpt-4o',
    detail: null,
  },
]

test('providerForModel finds the provider for a model', () => {
  assert.equal(providerForModel(PROVIDERS, 'gpt-4o'), 'openai')
})

test('providerForModel returns null when the model is nowhere', () => {
  assert.equal(providerForModel(PROVIDERS, 'unknown'), null)
})

const entry = (name: string, models: string[], reachable = true) => ({
  name,
  label: name,
  reachable,
  models,
  default_model: models[0] ?? '',
  detail: null,
})

const local = entry('ollama', ['llama3.2:latest'])
const cloud = entry('anthropic', ['claude-a', 'claude-b'])

test('the provider that answered wins over a same-named model elsewhere', () => {
  const messages = [
    { id: '1', role: 'assistant' as const, content: 'x', createdAt: 0, model: 'm', provider: 'b' },
  ]
  const providers = [entry('a', ['m']), entry('b', ['m'])]

  assert.equal(providerForConversation(messages, providers, 'm'), 'b')
  assert.equal(providerForConversation([], providers, 'm'), 'a')
})

test('a valid choice is kept', () => {
  assert.equal(nextSelection([local, cloud], 'anthropic', 'claude-b', true), null)
})

test('a cloud choice survives while its models are loading or failing', () => {
  assert.equal(nextSelection([local], 'anthropic', 'claude-b', true), null)
  const offline = entry('anthropic', [], false)
  assert.equal(nextSelection([local, offline], 'anthropic', 'claude-b', true), null)
})

test('a vanished model stays with the same provider', () => {
  assert.deepEqual(nextSelection([local, cloud], 'anthropic', 'gone', true), {
    provider: 'anthropic',
    model: 'claude-a',
  })
})

test('removing the key falls back to a local model', () => {
  assert.deepEqual(nextSelection([local], 'anthropic', 'claude-a', false), {
    provider: 'ollama',
    model: 'llama3.2:latest',
  })
})

const remote = (name: string, models: string[]) => ({ ...entry(name, models), cloud: true })

test('a local provider that goes down is not replaced by a cloud provider', () => {
  const down = entry('ollama', [], false)

  assert.equal(nextSelection([down, remote('anthropic', ['claude-a'])], 'ollama', 'm', false), null)
})

test('removing a key never moves to another cloud provider', () => {
  const down = entry('ollama', [], false)

  assert.deepEqual(nextSelection([down, remote('groq', ['g'])], 'anthropic', 'claude-a', false), {
    provider: 'ollama',
    model: '',
  })
})
