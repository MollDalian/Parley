import assert from 'node:assert/strict'
import test from 'node:test'
import { pickModel, providerForModel } from '../src/lib/models.ts'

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
  assert.equal(pickModel(['qwen2.5:7b'], 'verdwenen', 'qwen2.5'), 'qwen2.5:7b')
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
  assert.equal(providerForModel(PROVIDERS, 'onbekend'), null)
})
