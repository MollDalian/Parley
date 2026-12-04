import { ApiError } from './api.ts'
import type { ChatMessage, Source } from './types'

export interface ConversationSummary {
  id: string
  title: string
  model: string | null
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

async function vraag<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
  })
  if (!response.ok) {
    let detail = `De server gaf status ${response.status}.`
    try {
      const data = (await response.json()) as { detail?: unknown }
      if (typeof data.detail === 'string') detail = data.detail
    } catch {
      /* geen JSON-body */
    }
    throw new ApiError(detail)
  }
  return (await response.json()) as T
}

export function listConversations(zoek?: string): Promise<ConversationSummary[]> {
  const params = new URLSearchParams()
  if (zoek?.trim()) params.set('q', zoek.trim())
  const query = params.toString()
  return vraag<ConversationSummary[]>(`/api/conversations${query ? `?${query}` : ''}`)
}

export function createConversation(title?: string): Promise<ConversationSummary> {
  return vraag<ConversationSummary>('/api/conversations', {
    method: 'POST',
    body: JSON.stringify(title ? { title } : {}),
  })
}

export function getConversation(id: string): Promise<ConversationDetail> {
  return vraag<ConversationDetail>(`/api/conversations/${id}`)
}

export function updateConversation(
  id: string,
  patch: { title?: string; pinned?: boolean; model?: string },
): Promise<ConversationSummary> {
  return vraag<ConversationSummary>(`/api/conversations/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(patch),
  })
}

export async function deleteConversation(id: string): Promise<void> {
  const response = await fetch(`/api/conversations/${id}`, { method: 'DELETE' })
  if (!response.ok && response.status !== 404) {
    throw new ApiError(`Verwijderen mislukte (status ${response.status}).`)
  }
}

export function exportUrl(id: string, formaat: 'md' | 'json' = 'md'): string {
  return `/api/conversations/${id}/export?formaat=${formaat}`
}

/**
 * Zelfde regel als de backend: titel uit het eerste bericht, ingekort.
 * Zo staat de titel meteen in de zijbalk in plaats van pas na een verversing.
 */
export function titelVoorBericht(tekst: string, breedte = 60): string {
  const schoon = tekst.replace(/\s+/g, ' ').trim()
  if (!schoon) return 'Nieuw gesprek'
  return schoon.length <= breedte ? schoon : `${schoon.slice(0, breedte).trimEnd()}…`
}

/** Zet een bericht van de server om naar de vorm die de UI gebruikt. */
export function alsChatBericht(bericht: ServerMessage, index: number): ChatMessage {
  const tijd = Date.parse(bericht.created_at)

  return {
    id: bericht.id || `server-${index}`,
    role: bericht.role === 'assistant' ? 'assistant' : 'user',
    content: bericht.content,
    createdAt: Number.isNaN(tijd) ? Date.now() : tijd,
    error: bericht.error ?? undefined,
    stopped: bericht.stopped,
    model: bericht.model ?? undefined,
    sources: bericht.sources ?? [],
  }
}
