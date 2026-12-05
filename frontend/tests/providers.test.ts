import assert from 'node:assert/strict'
import test from 'node:test'
import { streamChat } from '../src/lib/api.ts'
import { fetchCloudProvider, fetchCloudVendors, loadCloudProvider } from '../src/lib/providers.ts'

const VENDOR = { name: 'anthropic', label: 'Anthropic', key_url: 'https://example.test' }

function answer(response: Response) {
  const calls: { url: string; headers: Record<string, string>; body: string }[] = []
  globalThis.fetch = (async (url: string, init: RequestInit = {}) => {
    calls.push({
      url,
      headers: init.headers as Record<string, string>,
      body: String(init.body ?? ''),
    })
    return response
  }) as typeof fetch
  return calls
}

test('the key travels in a header, not in the address', async () => {
  const calls = answer(Response.json({ models: ['claude-a'], default_model: 'claude-a' }))

  const info = await fetchCloudProvider(VENDOR, 'sk-secret')

  assert.equal(calls[0].url, '/api/providers/anthropic/models')
  assert.equal(calls[0].headers['X-Provider-Key'], 'sk-secret')
  assert.equal(info.label, 'Anthropic')
  assert.deepEqual(info.models, ['claude-a'])
  assert.equal(info.reachable, true)
})

test('a rejected key gives the message of the server', async () => {
  answer(Response.json({ detail: 'The key was rejected.' }, { status: 502 }))

  await assert.rejects(fetchCloudProvider(VENDOR, 'wrong'), /rejected/)
})

test('an error without JSON names the status', async () => {
  answer(new Response('broken', { status: 500 }))
  await assert.rejects(fetchCloudProvider(VENDOR, 'k'), /status 500/)

  answer(new Response('broken', { status: 500 }))
  await assert.rejects(fetchCloudVendors(), /status 500/)
})

test('chat sends the key only as a header', async () => {
  const calls = answer(new Response('event: done\ndata: {}\n\n'))

  await streamChat([{ id: '1', role: 'user', content: 'Hi', createdAt: 0 }], {
    signal: new AbortController().signal,
    provider: 'anthropic',
    apiKey: 'sk-secret',
    callbacks: { onDelta: () => {} },
  })

  assert.equal(calls[0].headers['X-Provider-Key'], 'sk-secret')
  assert.ok(!calls[0].body.includes('sk-secret'))
})

test('a failed load gives an offline entry with the reason', async () => {
  answer(Response.json({ detail: 'The key was rejected.' }, { status: 502 }))

  const info = await loadCloudProvider(VENDOR, 'k', () => 'k')

  assert.equal(info?.reachable, false)
  assert.equal(info?.detail, 'The key was rejected.')
})

test('a key removed while loading gives nothing', async () => {
  answer(Response.json({ models: ['claude-a'], default_model: 'claude-a' }))

  assert.equal(await loadCloudProvider(VENDOR, 'k', () => undefined), null)
})
