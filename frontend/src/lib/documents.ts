import { ApiError } from './api.ts'
import type { DocumentInfo } from './types.ts'

async function verzoek<T>(pad: string, opties: RequestInit = {}): Promise<T> {
  const isFormulier = typeof FormData !== 'undefined' && opties.body instanceof FormData
  const response = await fetch(pad, {
    headers: isFormulier ? {} : { 'Content-Type': 'application/json' },
    ...opties,
  })

  if (!response.ok) {
    let detail = `Server gaf status ${response.status}.`
    try {
      const data = (await response.json()) as { detail?: string }
      if (typeof data.detail === 'string') detail = data.detail
    } catch {
      /* geen JSON-body */
    }
    throw new ApiError(detail)
  }

  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

export function listDocuments(): Promise<DocumentInfo[]> {
  return verzoek<DocumentInfo[]>('/api/documents')
}

export function uploadDocument(file: File): Promise<DocumentInfo> {
  const formulier = new FormData()
  formulier.append('file', file)
  return verzoek<DocumentInfo>('/api/documents', { method: 'POST', body: formulier })
}

export function deleteDocument(id: string): Promise<void> {
  return verzoek<void>(`/api/documents/${encodeURIComponent(id)}`, { method: 'DELETE' })
}
