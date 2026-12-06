import { ApiError } from './api.ts'
import type { ChatMessage, Source } from './types'

export interface ConversationSummary {
  id: string
  title: string
  model: string | null
  provider: string | null
  pinned: boolean
  created_at: string
  updated_at: string
}

export interface ServerMessage {
  id: string
  role: 'user' | 'assistant' | 'system'
  content: string
  created_at: string
  error: string | null
  stopped: boolean
  provider: string | null
  model: string | null
  sources: Source[] | null
}

export interface ConversationDetail extends ConversationSummary {
  messages: ServerMessage[]
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers)
  if (!headers.has('Content-Type')) headers.set('Content-Type', 'application/json')
  const response = await fetch(url, {
    ...init,
    headers,
  })
  if (!response.ok) {
    let detail = `The server returned status ${response.status}.`
    try {
      const data = (await response.json()) as { detail?: unknown }
      if (typeof data.detail === 'string') detail = data.detail
    } catch {
      /* no JSON body */
    }
    throw new ApiError(detail)
  }
  return (await response.json()) as T
}

export function listConversations(search?: string): Promise<ConversationSummary[]> {
  const params = new URLSearchParams()
  if (search?.trim()) params.set('q', search.trim())
  const query = params.toString()
  return request<ConversationSummary[]>(`/api/conversations${query ? `?${query}` : ''}`)
}

export function createConversation(title?: string): Promise<ConversationSummary> {
  return request<ConversationSummary>('/api/conversations', {
    method: 'POST',
    body: JSON.stringify(title ? { title } : {}),
  })
}

export function getConversation(id: string): Promise<ConversationDetail> {
  return request<ConversationDetail>(`/api/conversations/${id}`)
}

export function updateConversation(
  id: string,
  patch: { title?: string; pinned?: boolean; model?: string; provider?: string },
): Promise<ConversationSummary> {
  return request<ConversationSummary>(`/api/conversations/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(patch),
  })
}

export async function deleteConversation(id: string): Promise<void> {
  const response = await fetch(`/api/conversations/${id}`, { method: 'DELETE' })
  if (!response.ok && response.status !== 404) {
    throw new ApiError(`Deleting failed (status ${response.status}).`)
  }
}

export function exportUrl(id: string, format: 'md' | 'json' = 'md'): string {
  return `/api/conversations/${id}/export?format=${format}`
}

/**
 * Same rule as the backend: title from the first message, trimmed.
 * So the title shows in the sidebar right away instead of after a refresh.
 */
export function titleForMessage(text: string, width = 60): string {
  const clean = text.replace(/\s+/g, ' ').trim()
  if (!clean) return 'New conversation'
  return clean.length <= width ? clean : `${clean.slice(0, width).trimEnd()}…`
}

/** Map a server message to the shape the UI uses. */
export function asChatMessage(message: ServerMessage, index: number): ChatMessage {
  const time = Date.parse(message.created_at)

  return {
    id: message.id || `server-${index}`,
    role: message.role === 'assistant' ? 'assistant' : 'user',
    content: message.content,
    createdAt: Number.isNaN(time) ? Date.now() : time,
    error: message.error ?? undefined,
    stopped: message.stopped,
    model: message.model ?? undefined,
    provider: message.provider ?? undefined,
    sources: message.sources ?? [],
  }
}
