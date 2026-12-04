import type { ChatMessage, Theme } from './types'

const CONVERSATION_KEY = 'chatai.conversation.v1'
const THEME_KEY = 'chatai.theme'
const MAX_STORED_MESSAGES = 60

function isMessage(value: unknown): value is ChatMessage {
  if (typeof value !== 'object' || value === null) return false
  const candidate = value as Record<string, unknown>
  return (
    typeof candidate.id === 'string' &&
    (candidate.role === 'user' || candidate.role === 'assistant') &&
    typeof candidate.content === 'string' &&
    typeof candidate.createdAt === 'number'
  )
}

export function loadConversation(): ChatMessage[] {
  try {
    const raw = localStorage.getItem(CONVERSATION_KEY)
    if (!raw) return []
    const parsed: unknown = JSON.parse(raw)
    if (!Array.isArray(parsed)) return []
    return parsed.filter(isMessage).slice(-MAX_STORED_MESSAGES)
  } catch {
    return []
  }
}

export function saveConversation(messages: ChatMessage[]): void {
  try {
    const persistable = messages
      .filter((message) => !message.error && message.content.trim().length > 0)
      .slice(-MAX_STORED_MESSAGES)
    localStorage.setItem(CONVERSATION_KEY, JSON.stringify(persistable))
  } catch {
    /* opslag vol of geblokkeerd: niet fataal */
  }
}

export function clearConversation(): void {
  try {
    localStorage.removeItem(CONVERSATION_KEY)
  } catch {
    /* niets aan te doen */
  }
}

export function loadTheme(): Theme | null {
  try {
    const value = localStorage.getItem(THEME_KEY)
    return value === 'light' || value === 'dark' ? value : null
  } catch {
    return null
  }
}

export function saveTheme(theme: Theme): void {
  try {
    localStorage.setItem(THEME_KEY, theme)
  } catch {
    /* niets aan te doen */
  }
}
