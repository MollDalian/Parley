import assert from 'node:assert/strict'
import test from 'node:test'

import { deleteDocument, listDocuments, uploadDocument } from '../src/lib/documents.ts'
import { ApiError } from '../src/lib/api.ts'

const DOCUMENT = {
  id: 'd1',
  name: 'note.txt',
  size: 12,
  truncated: false,
  created_at: '2026-12-04T10:00:00Z',
}

function stub(response: Response) {
  return async () => response
}

test('listDocuments fetches the documents', async (t) => {
  t.mock.method(globalThis, 'fetch', stub(Response.json([DOCUMENT])))

  const documents = await listDocuments()

  assert.equal(documents.length, 1)
  assert.equal(documents[0].name, 'note.txt')
})

test('uploadDocument sends the file as FormData', async (t) => {
  let sent: RequestInit | undefined
  t.mock.method(globalThis, 'fetch', async (_url: string, init?: RequestInit) => {
    sent = init
    return Response.json(DOCUMENT, { status: 201 })
  })

  const file = new File(['hello world'], 'note.txt', { type: 'text/plain' })
  const document = await uploadDocument(file)

  assert.equal(document.id, 'd1')
  assert.ok(sent?.body instanceof FormData)
  assert.equal((sent?.body as FormData).get('file'), file)
})

test('deleteDocument accepts an empty 204', async (t) => {
  t.mock.method(globalThis, 'fetch', stub(new Response(null, { status: 204 })))

  assert.equal(await deleteDocument('d1'), undefined)
})

test('errors become an ApiError with the server message', async (t) => {
  t.mock.method(
    globalThis,
    'fetch',
    stub(Response.json({ detail: 'Embedding model missing' }, { status: 503 })),
  )

  await assert.rejects(uploadDocument(new File(['text'], 'x.txt')), (error: unknown) => {
    assert.ok(error instanceof ApiError)
    assert.equal(error.message, 'Embedding model missing')
    return true
  })
})
