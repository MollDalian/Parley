import assert from 'node:assert/strict'
import test from 'node:test'
import type { TestContext } from 'node:test'
import { ApiError } from '../src/lib/api.ts'
import {
  alsChatBericht,
  createConversation,
  deleteConversation,
  exportUrl,
  getConversation,
  listConversations,
  titelVoorBericht,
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

const GESPREK = {
  id: 'abc',
  title: 'Koffie',
  model: 'llama3.2',
  pinned: false,
  created_at: '2026-12-04T10:00:00Z',
  updated_at: '2026-12-04T10:05:00Z',
}

test('lijst zonder zoekterm vraagt het basispad op', async (t) => {
  stubFetch(t, (url) => {
    assert.equal(url, '/api/conversations')
    return Response.json([GESPREK])
  })

  const lijst = await listConversations()

  assert.equal(lijst.length, 1)
  assert.equal(lijst[0].title, 'Koffie')
})

test('lijst met zoekterm encodeert q', async (t) => {
  stubFetch(t, (url) => {
    assert.equal(url, '/api/conversations?q=koffie+bar')
    return Response.json([])
  })

  assert.deepEqual(await listConversations(' koffie bar '), [])
})

test('aanmaken stuurt een POST met de titel', async (t) => {
  stubFetch(t, (url, init) => {
    assert.equal(url, '/api/conversations')
    assert.equal(init?.method, 'POST')
    assert.deepEqual(JSON.parse(String(init?.body)), { title: 'Nieuw' })
    return Response.json(GESPREK, { status: 201 })
  })

  assert.equal((await createConversation('Nieuw')).id, 'abc')
})

test('aanmaken zonder titel stuurt een leeg object', async (t) => {
  stubFetch(t, (_url, init) => {
    assert.deepEqual(JSON.parse(String(init?.body)), {})
    return Response.json(GESPREK, { status: 201 })
  })

  await createConversation()
})

test('detail ophalen', async (t) => {
  stubFetch(t, (url) => {
    assert.equal(url, '/api/conversations/abc')
    return Response.json({ ...GESPREK, messages: [] })
  })

  const detail = await getConversation('abc')

  assert.deepEqual(detail.messages, [])
})

test('wijzigen stuurt een PATCH', async (t) => {
  stubFetch(t, (url, init) => {
    assert.equal(url, '/api/conversations/abc')
    assert.equal(init?.method, 'PATCH')
    assert.deepEqual(JSON.parse(String(init?.body)), { pinned: true })
    return Response.json({ ...GESPREK, pinned: true })
  })

  assert.equal((await updateConversation('abc', { pinned: true })).pinned, true)
})

test('verwijderen accepteert 204 en 404', async (t) => {
  stubFetch(t, () => new Response(null, { status: 204 }))
  await deleteConversation('abc')

  stubFetch(t, () => new Response(null, { status: 404 }))
  await deleteConversation('abc')
})

test('verwijderen gooit bij een echte fout', async (t) => {
  stubFetch(t, () => new Response('stuk', { status: 500 }))

  await assert.rejects(deleteConversation('abc'), (error: unknown) => {
    assert.ok(error instanceof ApiError)
    return true
  })
})

test('foutrespons met detail wordt een ApiError met die tekst', async (t) => {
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

test('exportUrl bevat formaat en id', () => {
  assert.equal(exportUrl('abc'), '/api/conversations/abc/export?formaat=md')
  assert.equal(exportUrl('abc', 'json'), '/api/conversations/abc/export?formaat=json')
})

test('titelVoorBericht maakt de titel meteen zichtbaar', () => {
  assert.equal(titelVoorBericht('  Wat   is FastAPI? '), 'Wat is FastAPI?')
  assert.equal(titelVoorBericht('   '), 'Nieuw gesprek')
  assert.equal(titelVoorBericht('x'.repeat(100)).length, 61)
  assert.equal(titelVoorBericht('x'.repeat(100)).endsWith('…'), true)
})

test('alsChatBericht vertaalt servervelden', () => {
  const bericht = alsChatBericht(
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

  assert.equal(bericht.id, 'm1')
  assert.equal(bericht.role, 'assistant')
  assert.equal(bericht.content, 'Hallo')
  assert.equal(bericht.error, undefined)
  assert.equal(bericht.stopped, true)
  assert.equal(bericht.model, 'llama3.2')
  assert.equal(bericht.createdAt, Date.parse('2026-12-04T10:00:00Z'))
})

test('alsChatBericht valt terug op nu bij een ongeldige datum', () => {
  const voor = Date.now()
  const bericht = alsChatBericht(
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

  assert.equal(bericht.id, 'server-7')
  assert.equal(bericht.createdAt >= voor, true)
  assert.equal(bericht.error, 'stuk')
})

test('wijzigen kan ook alleen het model zijn', async (t) => {
  stubFetch(t, (_url, init) => {
    assert.deepEqual(JSON.parse(String(init?.body)), { model: 'qwen2.5:7b' })
    return Response.json({ ...GESPREK, model: 'qwen2.5:7b' })
  })

  const bijgewerkt = await updateConversation('abc', { model: 'qwen2.5:7b' })

  assert.equal(bijgewerkt.model, 'qwen2.5:7b')
})
