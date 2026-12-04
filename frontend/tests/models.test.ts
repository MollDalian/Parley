import assert from 'node:assert/strict'
import test from 'node:test'
import { pickModel, providerVoorModel } from '../src/lib/models.ts'

test('houdt een exact gekozen model', () => {
  assert.equal(pickModel(['llama3.2:latest', 'qwen2.5:7b'], 'qwen2.5:7b', 'llama3.2'), 'qwen2.5:7b')
})

test('matcht een model zonder tag op de :latest-variant', () => {
  assert.equal(pickModel(['llama3.2:latest'], 'llama3.2', 'llama3.2'), 'llama3.2:latest')
})

test('matcht ook een tag op dezelfde basisnaam', () => {
  assert.equal(pickModel(['llama3.2:3b', 'llama3.2:latest'], 'llama3.2', 'llama3.2'), 'llama3.2:3b')
})

test('valt terug op het standaardmodel als de huidige keuze verdwenen is', () => {
  assert.equal(pickModel(['qwen2.5:7b'], 'verdwenen', 'qwen2.5'), 'qwen2.5:7b')
})

test('valt terug op het eerste model als niets past', () => {
  assert.equal(pickModel(['qwen2.5:7b', 'mistral:7b'], '', 'llama3.2'), 'qwen2.5:7b')
})

test('zonder modellen blijft de huidige keuze staan', () => {
  assert.equal(pickModel([], 'llama3.2', 'qwen2.5'), 'llama3.2')
})

test('zonder modellen en zonder keuze gebruikt het standaardmodel', () => {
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

test('providerVoorModel vindt de provider bij een model', () => {
  assert.equal(providerVoorModel(PROVIDERS, 'gpt-4o'), 'openai')
})

test('providerVoorModel geeft null als het model nergens staat', () => {
  assert.equal(providerVoorModel(PROVIDERS, 'onbekend'), null)
})
