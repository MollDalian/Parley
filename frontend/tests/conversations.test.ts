import assert from 'node:assert/strict'
import test from 'node:test'
import type { TestContext } from 'node:test'
import { ApiError } from '../src/lib/api.ts'
import {
  asChatMessage,
  createConversation,
  deleteConversation,
  exportUrl,
  getConversation,
  listConversations,
  titleForMessage,
  updateConversation,
} from '../src/lib/conversations.ts'

type FetchHandler = (url: string, init?: RequestInit) => Response | Promise<Response>

function stubFetch(t: TestContext, handler: FetchHandler): void {
  const original = globalThis.fetch
  globalThis.fetch = ((input: RequestInfo | URL, init?: RequestInit) =>
    Promise.resolve(handler(String(input), init))) as typeof fetch
  t.after(() => {
    globalThis.fetch = original
  })
}

const CONVERSATION = {
  id: 'abc',
  title: 'Koffie',
  model: 'llama3.2',
  pinned: false,
  created_at: '2026-12-04T10:00:00Z',
  updated_at: '2026-12-04T10:05:00Z',
}

test('list without a search term requests the base path', async (t) => {
  stubFetch(t, (url) => {
    assert.equal(url, '/api/conversations')
    return Response.json([CONVERSATION])
  })

  const lijst = await listConversations()

  assert.equal(lijst.length, 1)
  assert.equal(lijst[0].title, 'Koffie')
})

test('list with a search term encodes q', async (t) => {
  stubFetch(t, (url) => {
    assert.equal(url, '/api/conversations?q=koffie+bar')
    return Response.json([])
  })

  assert.deepEqual(await listConversations(' koffie bar '), [])
})

test('create sends a POST with the title', async (t) => {
  stubFetch(t, (url, init) => {
    assert.equal(url, '/api/conversations')
    assert.equal(init?.method, 'POST')
    assert.deepEqual(JSON.parse(String(init?.body)), { title: 'Nieuw' })
    return Response.json(CONVERSATION, { status: 201 })
  })

  assert.equal((await createConversation('Nieuw')).id, 'abc')
})

test('create without a title sends an empty object', async (t) => {
  stubFetch(t, (_url, init) => {
    assert.deepEqual(JSON.parse(String(init?.body)), {})
    return Response.json(CONVERSATION, { status: 201 })
  })

  await createConversation()
})

test('fetch detail', async (t) => {
  stubFetch(t, (url) => {
    assert.equal(url, '/api/conversations/abc')
    return Response.json({ ...CONVERSATION, messages: [] })
  })

  const detail = await getConversation('abc')

  assert.deepEqual(detail.messages, [])
})

test('update sends a PATCH', async (t) => {
  stubFetch(t, (url, init) => {
    assert.equal(url, '/api/conversations/abc')
    assert.equal(init?.method, 'PATCH')
    assert.deepEqual(JSON.parse(String(init?.body)), { pinned: true })
    return Response.json({ ...CONVERSATION, pinned: true })
  })

  assert.equal((await updateConversation('abc', { pinned: true })).pinned, true)
})

test('delete accepts 204 and 404', async (t) => {
  stubFetch(t, () => new Response(null, { status: 204 }))
  await deleteConversation('abc')

  stubFetch(t, () => new Response(null, { status: 404 }))
  await deleteConversation('abc')
})

test('delete throws on a real error', async (t) => {
  stubFetch(t, () => new Response('stuk', { status: 500 }))

  await assert.rejects(deleteConversation('abc'), (error: unknown) => {
    assert.ok(error instanceof ApiError)
    return true
  })
})

test('error response with detail becomes an ApiError with that text', async (t) => {
  stubFetch(
    t,
    () => new Response(JSON.stringify({ detail: 'Gesprek niet gevonden.' }), { status: 404 }),
  )

  await assert.rejects(getConversation('abc'), (error: unknown) => {
    assert.ok(error instanceof ApiError)
    assert.equal(error.message, 'Gesprek niet gevonden.')
    return true
  })
})

test('exportUrl contains format and id', () => {
  assert.equal(exportUrl('abc'), '/api/conversations/abc/export?formaat=md')
  assert.equal(exportUrl('abc', 'json'), '/api/conversations/abc/export?formaat=json')
})

test('titleForMessage makes the title visible immediately', () => {
  assert.equal(titleForMessage('  Wat   is FastAPI? '), 'Wat is FastAPI?')
  assert.equal(titleForMessage('   '), 'Nieuw gesprek')
  assert.equal(titleForMessage('x'.repeat(100)).length, 61)
  assert.equal(titleForMessage('x'.repeat(100)).endsWith('…'), true)
})

test('asChatMessage maps server fields', () => {
  const message = asChatMessage(
    {
      id: 'm1',
      role: 'assistant',
      content: 'Hallo',
      created_at: '2026-12-04T10:00:00Z',
      error: null,
      stopped: true,
      provider: 'ollama',
      model: 'llama3.2',
      sources: [],
    },
    0,
  )

  assert.equal(message.id, 'm1')
  assert.equal(message.role, 'assistant')
  assert.equal(message.content, 'Hallo')
  assert.equal(message.error, undefined)
  assert.equal(message.stopped, true)
  assert.equal(message.model, 'llama3.2')
  assert.equal(message.createdAt, Date.parse('2026-12-04T10:00:00Z'))
})

test('asChatMessage falls back to now on an invalid date', () => {
  const voor = Date.now()
  const message = asChatMessage(
    {
      id: '',
      role: 'user',
      content: 'Hoi',
      created_at: 'geen datum',
      error: 'stuk',
      stopped: false,
      provider: null,
      model: null,
      sources: null,
    },
    7,
  )

  assert.equal(message.id, 'server-7')
  assert.equal(message.createdAt >= voor, true)
  assert.equal(message.error, 'stuk')
})

test('update can be the model alone', async (t) => {
  stubFetch(t, (_url, init) => {
    assert.deepEqual(JSON.parse(String(init?.body)), { model: 'qwen2.5:7b' })
    return Response.json({ ...CONVERSATION, model: 'qwen2.5:7b' })
  })

  const bijgewerkt = await updateConversation('abc', { model: 'qwen2.5:7b' })

  assert.equal(bijgewerkt.model, 'qwen2.5:7b')
})
