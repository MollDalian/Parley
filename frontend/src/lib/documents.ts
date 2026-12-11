import { ApiError } from './api.ts'
import type { DocumentInfo } from './types.ts'

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const isForm = typeof FormData !== 'undefined' && options.body instanceof FormData
  const response = await fetch(path, {
    headers: isForm ? {} : { 'Content-Type': 'application/json' },
    ...options,
  })

  if (!response.ok) {
    let detail = `The server returned status ${response.status}.`
    try {
      const data = (await response.json()) as { detail?: string }
      if (typeof data.detail === 'string') detail = data.detail
    } catch {
      /* no JSON body */
    }
    throw new ApiError(detail)
  }

  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

export function listDocuments(): Promise<DocumentInfo[]> {
  return request<DocumentInfo[]>('/api/documents')
}

export function uploadDocument(file: File): Promise<DocumentInfo> {
  const form = new FormData()
  form.append('file', file)
  return request<DocumentInfo>('/api/documents', { method: 'POST', body: form })
}

export function deleteDocument(id: string): Promise<void> {
  return request<undefined>(`/api/documents/${encodeURIComponent(id)}`, { method: 'DELETE' })
}
