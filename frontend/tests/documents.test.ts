import assert from 'node:assert/strict'
import test from 'node:test'

import { deleteDocument, listDocuments, uploadDocument } from '../src/lib/documents.ts'
import { ApiError } from '../src/lib/api.ts'

const DOCUMENT = {
  id: 'd1',
  name: 'notitie.txt',
  size: 12,
  truncated: false,
  created_at: '2026-12-04T10:00:00Z',
}

function stub(response: Response) {
  return async () => response
}

test('listDocuments haalt de documenten op', async (t) => {
  t.mock.method(globalThis, 'fetch', stub(Response.json([DOCUMENT])))

  const documenten = await listDocuments()

  assert.equal(documenten.length, 1)
  assert.equal(documenten[0].name, 'notitie.txt')
})

test('uploadDocument verstuurt het bestand als FormData', async (t) => {
  let verstuurd: RequestInit | undefined
  t.mock.method(globalThis, 'fetch', async (_url: string, init?: RequestInit) => {
    verstuurd = init
    return Response.json(DOCUMENT, { status: 201 })
  })

  const bestand = new File(['hallo wereld'], 'notitie.txt', { type: 'text/plain' })
  const document = await uploadDocument(bestand)

  assert.equal(document.id, 'd1')
  assert.ok(verstuurd?.body instanceof FormData)
  assert.equal((verstuurd?.body as FormData).get('file'), bestand)
})

test('deleteDocument accepteert een lege 204', async (t) => {
  t.mock.method(globalThis, 'fetch', stub(new Response(null, { status: 204 })))

  assert.equal(await deleteDocument('d1'), undefined)
})

test('fouten worden een ApiError met de servermelding', async (t) => {
  t.mock.method(
    globalThis,
    'fetch',
    stub(Response.json({ detail: 'Embedding-model ontbreekt' }, { status: 503 })),
  )

  await assert.rejects(uploadDocument(new File(['tekst'], 'x.txt')), (error: unknown) => {
    assert.ok(error instanceof ApiError)
    assert.equal(error.message, 'Embedding-model ontbreekt')
    return true
  })
})
