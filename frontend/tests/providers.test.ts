import assert from 'node:assert/strict'
import test from 'node:test'
import { streamChat } from '../src/lib/api.ts'
import { fetchCloudProvider, fetchCloudVendors } from '../src/lib/providers.ts'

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

  const info = await fetchCloudProvider(VENDOR, 'sk-geheim')

  assert.equal(calls[0].url, '/api/providers/anthropic/models')
  assert.equal(calls[0].headers['X-Provider-Key'], 'sk-geheim')
  assert.equal(info.label, 'Anthropic')
  assert.deepEqual(info.models, ['claude-a'])
  assert.equal(info.reachable, true)
})

test('a rejected key gives the message of the server', async () => {
  answer(Response.json({ detail: 'De sleutel werd geweigerd.' }, { status: 502 }))

  await assert.rejects(fetchCloudProvider(VENDOR, 'fout'), /geweigerd/)
})

test('an error without JSON names the status', async () => {
  answer(new Response('stuk', { status: 500 }))
  await assert.rejects(fetchCloudProvider(VENDOR, 'k'), /status 500/)

  answer(new Response('stuk', { status: 500 }))
  await assert.rejects(fetchCloudVendors(), /status 500/)
})

test('chat sends the key only as a header', async () => {
  const calls = answer(new Response('event: done\ndata: {}\n\n'))

  await streamChat([{ id: '1', role: 'user', content: 'Hoi', createdAt: 0 }], {
    signal: new AbortController().signal,
    provider: 'anthropic',
    apiKey: 'sk-geheim',
    callbacks: { onDelta: () => {} },
  })

  assert.equal(calls[0].headers['X-Provider-Key'], 'sk-geheim')
  assert.ok(!calls[0].body.includes('sk-geheim'))
})
