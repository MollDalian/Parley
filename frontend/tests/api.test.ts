import assert from 'node:assert/strict'
import test from 'node:test'
import type { TestContext } from 'node:test'
import { ApiError, fetchHealth, streamChat } from '../src/lib/api.ts'
import type { DoneInfo } from '../src/lib/api.ts'
import type { ChatMessage, HealthInfo } from '../src/lib/types.ts'

const USER: ChatMessage = { id: 'u1', role: 'user', content: 'Hi', createdAt: 0 }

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
  'event: delta\ndata: {"text":"Hello"}\n\n',
  'event: delta\ndata: {"text":" world"}\n\n',
  'event: done\ndata: {"model":"llama3.2","chars":11,"eval_count":7}\n\n',
]

test('fetchHealth returns the JSON status', async (t) => {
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

test('fetchHealth throws ApiError on an error status', async (t) => {
  stubFetch(t, () => new Response('broken', { status: 500 }))
  await assert.rejects(fetchHealth(), (error: unknown) => {
    assert.ok(error instanceof ApiError)
    assert.match(error.message, /500/)
    return true
  })
})

test('streamChat reads frames split across chunk boundaries', async (t) => {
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
  assert.equal(text, 'Hello world')
  assert.equal(doneCalls.length, 1)
  assert.equal(doneCalls[0].eval_count, 7)
})

test('streamChat accepts CRLF frames', async (t) => {
  const withCrlf = FRAMES.join('').replace(/\n/g, '\r\n')
  stubFetch(t, () => streamResponse([withCrlf]))

  let text = ''
  await streamChat([USER], {
    signal: new AbortController().signal,
    callbacks: { onDelta: (chunk) => (text += chunk) },
  })

  assert.equal(text, 'Hello world')
})

test('streamChat sends only valid messages and the chosen model', async (t) => {
  const bodies: SentBody[] = []
  stubFetch(t, (_url, init) => {
    bodies.push(JSON.parse(String(init?.body)) as SentBody)
    return streamResponse(FRAMES)
  })

  await streamChat(
    [
      { id: '1', role: 'user', content: 'First', createdAt: 0 },
      { id: '2', role: 'assistant', content: '', createdAt: 0 },
      { id: '3', role: 'assistant', content: 'failed', createdAt: 0, error: 'broken' },
      { id: '4', role: 'user', content: 'Second', createdAt: 0 },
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
    ['First', 'Second'],
  )
})

test('streamChat omits the model when none is chosen', async (t) => {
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

test('streamChat sends conversation_id', async (t) => {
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

test('streamChat sends the provider', async (t) => {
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
test('streamChat sends regenerate', async (t) => {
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

test('streamChat turns an error event into ApiError', async (t) => {
  stubFetch(t, () =>
    streamResponse(['event: error\ndata: {"message":"Model is not installed."}\n\n']),
  )

  await assert.rejects(
    streamChat([USER], { signal: new AbortController().signal, callbacks: { onDelta: () => {} } }),
    (error: unknown) => {
      assert.ok(error instanceof ApiError)
      assert.equal(error.message, 'Model is not installed.')
      return true
    },
  )
})

test('streamChat uses the detail text from a JSON error response', async (t) => {
  stubFetch(
    t,
    () =>
      new Response(JSON.stringify({ detail: 'The conversation is too long.' }), { status: 413 }),
  )

  await assert.rejects(
    streamChat([USER], { signal: new AbortController().signal, callbacks: { onDelta: () => {} } }),
    (error: unknown) => {
      assert.ok(error instanceof ApiError)
      assert.equal(error.message, 'The conversation is too long.')
      return true
    },
  )
})

test('streamChat falls back to the status code without a JSON body', async (t) => {
  stubFetch(t, () => new Response('not json', { status: 502 }))

  await assert.rejects(
    streamChat([USER], { signal: new AbortController().signal, callbacks: { onDelta: () => {} } }),
    (error: unknown) => {
      assert.ok(error instanceof ApiError)
      assert.match(error.message, /502/)
      return true
    },
  )
})
