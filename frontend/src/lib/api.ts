import { KEY_HEADER } from './providers.ts'
import type { ChatMessage, HealthInfo } from './types'

export class ApiError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'ApiError'
  }
}

export interface DoneInfo {
  model?: string
  chars?: number
  eval_count?: number
  total_duration_ms?: number
}

export interface StreamCallbacks {
  onStart?: (model: string) => void
  onDelta: (text: string) => void
  onDone?: (info: DoneInfo) => void
}

export async function fetchHealth(signal?: AbortSignal): Promise<HealthInfo> {
  const response = await fetch('/api/health', { signal, headers: { Accept: 'application/json' } })
  if (!response.ok) {
    throw new ApiError(`Health check failed (status ${response.status}).`)
  }
  return (await response.json()) as HealthInfo
}

function framePayload(raw: string): { event: string; data: Record<string, unknown> | null } {
  let event = 'message'
  const dataLines: string[] = []

  for (const line of raw.split('\n')) {
    if (line.startsWith('event:')) event = line.slice(6).trim()
    else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim())
  }

  if (dataLines.length === 0) return { event, data: null }
  try {
    return { event, data: JSON.parse(dataLines.join('\n')) as Record<string, unknown> }
  } catch {
    return { event, data: null }
  }
}

/**
 * Sends the conversation to POST /api/chat and reads the SSE stream.
 * Throws ApiError for a failure the server did not send as an `error` event.
 */
export async function streamChat(
  messages: ChatMessage[],
  options: {
    signal: AbortSignal
    model?: string
    provider?: string
    /** The user's own key, for a cloud provider. */
    apiKey?: string
    conversationId?: string
    regenerate?: boolean
    useDocuments?: boolean
    callbacks: StreamCallbacks
  },
): Promise<void> {
  const body = {
    messages: messages
      .filter((message) => !message.error && message.content.trim().length > 0)
      .map(({ role, content }) => ({ role, content })),
    ...(options.model ? { model: options.model } : {}),
    ...(options.provider ? { provider: options.provider } : {}),
    ...(options.conversationId ? { conversation_id: options.conversationId } : {}),
    ...(options.regenerate ? { regenerate: true } : {}),
    ...(options.useDocuments ? { use_documents: true } : {}),
  }

  const response = await fetch('/api/chat', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'text/event-stream',
      ...(options.apiKey ? { [KEY_HEADER]: options.apiKey } : {}),
    },
    body: JSON.stringify(body),
    signal: options.signal,
  })

  if (!response.ok || !response.body) {
    let detail = `The server returned status ${response.status}.`
    try {
      const payload = (await response.json()) as { detail?: unknown }
      if (typeof payload.detail === 'string') detail = payload.detail
    } catch {
      /* no JSON body */
    }
    throw new ApiError(detail)
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  const streamErrors: string[] = []

  const handleFrame = (raw: string) => {
    const { event, data } = framePayload(raw)
    if (!data) return
    if (event === 'delta' && typeof data.text === 'string') {
      options.callbacks.onDelta(data.text)
    } else if (event === 'start' && typeof data.model === 'string') {
      options.callbacks.onStart?.(data.model)
    } else if (event === 'done') {
      options.callbacks.onDone?.(data)
    } else if (event === 'error') {
      streamErrors.push(
        typeof data.message === 'string' ? data.message : 'Unknown error from the server.',
      )
    }
  }

  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buffer = (buffer + decoder.decode(value, { stream: true })).replace(/\r\n/g, '\n')
    let boundary = buffer.indexOf('\n\n')
    while (boundary !== -1) {
      handleFrame(buffer.slice(0, boundary))
      buffer = buffer.slice(boundary + 2)
      boundary = buffer.indexOf('\n\n')
    }
  }

  if (buffer.trim()) handleFrame(buffer)
  const streamError = streamErrors.at(-1)
  if (streamError !== undefined) throw new ApiError(streamError)
}
