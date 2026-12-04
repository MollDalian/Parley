import { ApiError } from './api.ts'
import type { DocumentInfo } from './types.ts'

async function verzoek<T>(pad: string, opties: RequestInit = {}): Promise<T> {
  const response = await fetch(pad, {
    headers: { 'Content-Type': 'application/json' },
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

export function uploadDocument(name: string, content: string): Promise<DocumentInfo> {
  return verzoek<DocumentInfo>('/api/documents', {
    method: 'POST',
    body: JSON.stringify({ name, content }),
  })
}

export function deleteDocument(id: string): Promise<void> {
  return verzoek<void>(`/api/documents/${encodeURIComponent(id)}`, { method: 'DELETE' })
}
