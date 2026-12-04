import assert from 'node:assert/strict'
import test from 'node:test'
import type { TestContext } from 'node:test'
import { ApiError, fetchHealth, streamChat } from '../src/lib/api.ts'
import type { DoneInfo } from '../src/lib/api.ts'
import type { ChatMessage, HealthInfo } from '../src/lib/types.ts'

const USER: ChatMessage = { id: 'u1', role: 'user', content: 'Hoi', createdAt: 0 }

type SentBody = {
  messages: ChatMessage[]
  model?: string
  provider?: string
  conversation_id?: string
  regenerate?: boolean
}

type FetchHandler = (url: string, init?: RequestInit) => Response | Promise<Response>

function stubFetch(t: TestContext, handler: FetchHandler): void {
  const original = globalThis.fetch
  globalThis.fetch = ((input: RequestInfo | URL, init?: RequestInit) =>
    Promise.resolve(handler(String(input), init))) as typeof fetch
  t.after(() => {
    globalThis.fetch = original
  })
}

function streamResponse(chunks: string[], init: ResponseInit = {}): Response {
  const encoder = new TextEncoder()
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk))
      controller.close()
    },
  })
  return new Response(body, {
    status: 200,
    headers: { 'Content-Type': 'text/event-stream' },
    ...init,
  })
}

function splitEvery(text: string, size: number): string[] {
  const parts: string[] = []
  for (let index = 0; index < text.length; index += size)
    parts.push(text.slice(index, index + size))
  return parts
}

const FRAMES = [
  'event: start\ndata: {"model":"llama3.2"}\n\n',
  'event: delta\ndata: {"text":"Hallo"}\n\n',
  'event: delta\ndata: {"text":" wereld"}\n\n',
  'event: done\ndata: {"model":"llama3.2","chars":12,"eval_count":7}\n\n',
]

test('fetchHealth geeft de JSON-status terug', async (t) => {
  const health: HealthInfo = {
    status: 'ok',
    model: 'llama3.2',
    base_url: 'http://127.0.0.1:11434',
    ollama_reachable: true,
    model_available: true,
    models: ['llama3.2'],
    max_input_chars: 24000,
  }
  stubFetch(t, (url) => {
    assert.equal(url, '/api/health')
    return Response.json(health)
  })

  const result = await fetchHealth()
  assert.equal(result.model, 'llama3.2')
  assert.equal(result.ollama_reachable, true)
  assert.deepEqual(result.models, ['llama3.2'])
})

test('fetchHealth gooit ApiError bij een foutstatus', async (t) => {
  stubFetch(t, () => new Response('kapot', { status: 500 }))
  await assert.rejects(fetchHealth(), (error: unknown) => {
    assert.ok(error instanceof ApiError)
    assert.match(error.message, /500/)
    return true
  })
})

test('streamChat leest frames die over chunk-grenzen heen vallen', async (t) => {
  stubFetch(t, () => streamResponse(splitEvery(FRAMES.join(''), 7)))

  let model = ''
  let text = ''
  const doneCalls: DoneInfo[] = []

  await streamChat([USER], {
    signal: new AbortController().signal,
    model: 'llama3.2',
    callbacks: {
      onStart: (value) => {
        model = value
      },
      onDelta: (chunk) => {
        text += chunk
      },
      onDone: (info) => {
        doneCalls.push(info)
      },
    },
  })

  assert.equal(model, 'llama3.2')
  assert.equal(text, 'Hallo wereld')
  assert.equal(doneCalls.length, 1)
  assert.equal(doneCalls[0].eval_count, 7)
})

test('streamChat accepteert CRLF-frames', async (t) => {
  const withCrlf = FRAMES.join('').replace(/\n/g, '\r\n')
  stubFetch(t, () => streamResponse([withCrlf]))

  let text = ''
  await streamChat([USER], {
    signal: new AbortController().signal,
    callbacks: { onDelta: (chunk) => (text += chunk) },
  })

  assert.equal(text, 'Hallo wereld')
})

test('streamChat stuurt alleen geldige berichten en het gekozen model', async (t) => {
  const bodies: SentBody[] = []
  stubFetch(t, (_url, init) => {
    bodies.push(JSON.parse(String(init?.body)) as SentBody)
    return streamResponse(FRAMES)
  })

  await streamChat(
    [
      { id: '1', role: 'user', content: 'Eerste', createdAt: 0 },
      { id: '2', role: 'assistant', content: '', createdAt: 0 },
      { id: '3', role: 'assistant', content: 'mislukt', createdAt: 0, error: 'stuk' },
      { id: '4', role: 'user', content: 'Tweede', createdAt: 0 },
    ],
    {
      signal: new AbortController().signal,
      model: 'qwen2.5:7b',
      callbacks: { onDelta: () => {} },
    },
  )

  assert.equal(bodies.length, 1)
  assert.equal(bodies[0].model, 'qwen2.5:7b')
  assert.deepEqual(
    bodies[0].messages.map((message) => message.content),
    ['Eerste', 'Tweede'],
  )
})

test('streamChat laat model weg als er geen is gekozen', async (t) => {
  const bodies: SentBody[] = []
  stubFetch(t, (_url, init) => {
    bodies.push(JSON.parse(String(init?.body)) as SentBody)
    return streamResponse(FRAMES)
  })

  await streamChat([USER], {
    signal: new AbortController().signal,
    callbacks: { onDelta: () => {} },
  })

  assert.equal(bodies.length, 1)
  assert.equal('model' in bodies[0], false)
})

test('streamChat stuurt conversation_id mee', async (t) => {
  const bodies: SentBody[] = []
  stubFetch(t, (_url, init) => {
    bodies.push(JSON.parse(String(init?.body)) as SentBody)
    return streamResponse(FRAMES)
  })

  await streamChat([USER], {
    signal: new AbortController().signal,
    conversationId: 'abc-123',
    callbacks: { onDelta: () => {} },
  })

  assert.equal(bodies[0].conversation_id, 'abc-123')
})

test('streamChat stuurt de provider mee', async (t) => {
  const bodies: SentBody[] = []
  stubFetch(t, (_url, init) => {
    bodies.push(JSON.parse(String(init?.body)) as SentBody)
    return streamResponse(FRAMES)
  })

  await streamChat([USER], {
    signal: new AbortController().signal,
    provider: 'openai',
    callbacks: { onDelta: () => {} },
  })

  assert.equal(bodies[0].provider, 'openai')
})
test('streamChat stuurt regenerate mee', async (t) => {
  const bodies: SentBody[] = []
  stubFetch(t, (_url, init) => {
    bodies.push(JSON.parse(String(init?.body)) as SentBody)
    return streamResponse(FRAMES)
  })

  await streamChat([USER], {
    signal: new AbortController().signal,
    conversationId: 'abc',
    regenerate: true,
    callbacks: { onDelta: () => {} },
  })

  assert.equal(bodies[0].regenerate, true)
})

test('streamChat vertaalt een error-event naar ApiError', async (t) => {
  stubFetch(t, () =>
    streamResponse(['event: error\ndata: {"message":"Model is niet geïnstalleerd."}\n\n']),
  )

  await assert.rejects(
    streamChat([USER], { signal: new AbortController().signal, callbacks: { onDelta: () => {} } }),
    (error: unknown) => {
      assert.ok(error instanceof ApiError)
      assert.equal(error.message, 'Model is niet geïnstalleerd.')
      return true
    },
  )
})

test('streamChat gebruikt de detail-tekst uit een JSON-foutrespons', async (t) => {
  stubFetch(
    t,
    () => new Response(JSON.stringify({ detail: 'Het gesprek is te lang.' }), { status: 413 }),
  )

  await assert.rejects(
    streamChat([USER], { signal: new AbortController().signal, callbacks: { onDelta: () => {} } }),
    (error: unknown) => {
      assert.ok(error instanceof ApiError)
      assert.equal(error.message, 'Het gesprek is te lang.')
      return true
    },
  )
})

test('streamChat valt terug op de statuscode zonder JSON-body', async (t) => {
  stubFetch(t, () => new Response('geen json', { status: 502 }))

  await assert.rejects(
    streamChat([USER], { signal: new AbortController().signal, callbacks: { onDelta: () => {} } }),
    (error: unknown) => {
      assert.ok(error instanceof ApiError)
      assert.match(error.message, /502/)
      return true
    },
  )
})
