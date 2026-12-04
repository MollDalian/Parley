import { useCallback, useEffect, useRef, useState } from 'react'
import { Composer } from './components/Composer'
import { EmptyState } from './components/EmptyState'
import { MessageItem } from './components/MessageItem'
import { TopBar } from './components/TopBar'
import { AlertIcon, ArrowDownIcon, RefreshIcon } from './components/icons'
import { ApiError, fetchHealth, streamChat } from './lib/api'
import { pickModel } from './lib/models'
import {
  clearConversation,
  loadConversation,
  loadTheme,
  saveConversation,
  saveTheme,
} from './lib/storage'
import type { ChatMessage, HealthInfo, Theme } from './lib/types'

const FALLBACK_MAX_INPUT_CHARS = 24_000

function newId(): string {
  return typeof crypto !== 'undefined' && 'randomUUID' in crypto
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(36).slice(2)}`
}

function systemTheme(): Theme {
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

export default function App() {
  const [messages, setMessages] = useState<ChatMessage[]>(() => loadConversation())
  const [draft, setDraft] = useState('')
  const [streaming, setStreaming] = useState(false)
  const [health, setHealth] = useState<HealthInfo | null>(null)
  const [healthError, setHealthError] = useState<string | null>(null)
  const [model, setModel] = useState('')
  const [theme, setTheme] = useState<Theme>(() => loadTheme() ?? systemTheme())
  const [atBottom, setAtBottom] = useState(true)

  const abortRef = useRef<AbortController | null>(null)
  const streamingRef = useRef(false)
  const scrollRef = useRef<HTMLDivElement>(null)
  const atBottomRef = useRef(true)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    document.documentElement.dataset.theme = theme
    saveTheme(theme)
  }, [theme])

  const checkHealth = useCallback(async () => {
    try {
      const info = await fetchHealth()
      setHealth(info)
      setHealthError(null)
    } catch (error) {
      setHealth(null)
      setHealthError(error instanceof Error ? error.message : 'Health check mislukt.')
    }
  }, [])

  useEffect(() => {
    void checkHealth()
    const interval = window.setInterval(() => {
      if (!document.hidden) void checkHealth()
    }, 30_000)
    return () => window.clearInterval(interval)
  }, [checkHealth])

  useEffect(() => {
    if (!health) return
    const gekozen = pickModel(health.models ?? [], model, health.model)
    if (gekozen && gekozen !== model) setModel(gekozen)
  }, [health, model])

  useEffect(() => {
    const timer = window.setTimeout(() => saveConversation(messages), 400)
    return () => window.clearTimeout(timer)
  }, [messages])

  useEffect(() => {
    const element = scrollRef.current
    if (element && atBottomRef.current) element.scrollTop = element.scrollHeight
  }, [messages, streaming])

  useEffect(() => {
    textareaRef.current?.focus()
  }, [])

  const scrollToBottom = useCallback((behavior: ScrollBehavior = 'smooth') => {
    const element = scrollRef.current
    if (!element) return
    element.scrollTo({ top: element.scrollHeight, behavior })
    atBottomRef.current = true
    setAtBottom(true)
  }, [])

  function handleScroll() {
    const element = scrollRef.current
    if (!element) return
    const distance = element.scrollHeight - element.scrollTop - element.clientHeight
    const isBottom = distance < 80
    atBottomRef.current = isBottom
    setAtBottom(isBottom)
  }

  /** Start één beurt: basisgesprek + gebruikersbericht, en streamt het antwoord. */
  const startTurn = useCallback(
    async (base: ChatMessage[], userMessage: ChatMessage) => {
      if (streamingRef.current) return
      streamingRef.current = true
      setStreaming(true)

      const assistantId = newId()
      setMessages([
        ...base,
        userMessage,
        { id: assistantId, role: 'assistant', content: '', createdAt: Date.now() },
      ])

      const controller = new AbortController()
      abortRef.current = controller
      let received = ''

      try {
        await streamChat([...base, userMessage], {
          signal: controller.signal,
          model: model || undefined,
          callbacks: {
            onDelta: (chunk) => {
              received += chunk
              setMessages((previous) =>
                previous.map((message) =>
                  message.id === assistantId
                    ? { ...message, content: message.content + chunk }
                    : message,
                ),
              )
            },
          },
        })

        if (!received.trim() && !controller.signal.aborted) {
          setMessages((previous) =>
            previous.map((message) =>
              message.id === assistantId
                ? { ...message, error: 'Het model gaf geen antwoord. Probeer het opnieuw.' }
                : message,
            ),
          )
        }
      } catch (error) {
        if (controller.signal.aborted) {
          setMessages((previous) =>
            previous.map((message) =>
              message.id === assistantId ? { ...message, stopped: true } : message,
            ),
          )
        } else {
          const text =
            error instanceof ApiError
              ? error.message
              : 'Er ging iets mis bij het ophalen van het antwoord.'
          setMessages((previous) =>
            previous.map((message) =>
              message.id === assistantId ? { ...message, error: text } : message,
            ),
          )
        }
      } finally {
        abortRef.current = null
        streamingRef.current = false
        setStreaming(false)
      }
    },
    [model],
  )

  const handleSend = useCallback(() => {
    const text = draft.trim()
    if (!text || streamingRef.current) return
    setDraft('')
    atBottomRef.current = true
    setAtBottom(true)
    const base = messages.filter((message) => !message.error)
    void startTurn(base, { id: newId(), role: 'user', content: text, createdAt: Date.now() })
  }, [draft, messages, startTurn])

  const handlePick = useCallback(
    (prompt: string) => {
      if (streamingRef.current) return
      const base = messages.filter((message) => !message.error)
      void startTurn(base, { id: newId(), role: 'user', content: prompt, createdAt: Date.now() })
    },
    [messages, startTurn],
  )

  const handleRetry = useCallback(
    (assistantId: string) => {
      if (streamingRef.current) return
      const failedIndex = messages.findIndex((message) => message.id === assistantId)
      if (failedIndex < 1) return
      const userMessage = [...messages.slice(0, failedIndex)]
        .reverse()
        .find((message) => message.role === 'user')
      if (!userMessage) return
      const userIndex = messages.findIndex((message) => message.id === userMessage.id)
      const base = messages.slice(0, userIndex).filter((message) => !message.error)
      void startTurn(base, { ...userMessage, id: newId(), createdAt: Date.now() })
    },
    [messages, startTurn],
  )

  const handleStop = useCallback(() => {
    abortRef.current?.abort()
  }, [])

  const handleNewChat = useCallback(() => {
    abortRef.current?.abort()
    setMessages([])
    clearConversation()
    setDraft('')
    atBottomRef.current = true
    setAtBottom(true)
    textareaRef.current?.focus()
  }, [])

  const toggleTheme = useCallback(() => {
    setTheme((current) => (current === 'dark' ? 'light' : 'dark'))
  }, [])

  const lastAssistantId = [...messages]
    .reverse()
    .find((message) => message.role === 'assistant')?.id
  const maxChars = health?.max_input_chars ?? FALLBACK_MAX_INPUT_CHARS

  return (
    <div className="app">
      <TopBar
        health={health}
        healthError={healthError}
        model={model}
        onModelChange={setModel}
        theme={theme}
        onToggleTheme={toggleTheme}
        onNewChat={handleNewChat}
        hasMessages={messages.length > 0}
      />

      <main className="chat" ref={scrollRef} onScroll={handleScroll}>
        <div className="chat__inner">
          {healthError && (
            <div className="notice notice--error" role="status">
              <AlertIcon size={16} />
              <div className="notice__body">
                <strong>De backend is niet bereikbaar.</strong>
                <p>Start de Python-server op poort 8000 en probeer opnieuw.</p>
                <pre className="notice__code">uvicorn app.main:app --reload --port 8000</pre>
              </div>
              <button type="button" className="ghost-btn" onClick={() => void checkHealth()}>
                <RefreshIcon size={13} />
                <span>Controleer</span>
              </button>
            </div>
          )}

          {health && !health.ollama_reachable && (
            <div className="notice notice--warn" role="status">
              <AlertIcon size={16} />
              <div className="notice__body">
                <strong>Ollama is niet bereikbaar.</strong>
                <p>Start Ollama en haal een model op. Daarna kun je meteen chatten.</p>
                <pre className="notice__code">{`ollama serve\nollama pull ${health.model}`}</pre>
              </div>
              <button type="button" className="ghost-btn" onClick={() => void checkHealth()}>
                <RefreshIcon size={13} />
                <span>Controleer</span>
              </button>
            </div>
          )}

          {health && health.ollama_reachable && !health.model_available && (
            <div className="notice notice--warn" role="status">
              <AlertIcon size={16} />
              <div className="notice__body">
                <strong>Model “{health.model}” is niet gevonden.</strong>
                <p>Haal het model op of kies een ander model.</p>
                <pre className="notice__code">{`ollama pull ${health.model}`}</pre>
              </div>
            </div>
          )}

          {messages.length === 0 ? (
            <EmptyState onPick={handlePick} />
          ) : (
            <div className="messages" role="log" aria-live="polite" aria-relevant="additions text">
              {messages.map((message) => (
                <MessageItem
                  key={message.id}
                  message={message}
                  streaming={streaming && message.id === lastAssistantId}
                  onRetry={handleRetry}
                />
              ))}
            </div>
          )}
        </div>
      </main>

      {!atBottom && messages.length > 0 && (
        <button
          type="button"
          className="scroll-btn"
          onClick={() => scrollToBottom('smooth')}
          aria-label="Naar het laatste bericht"
          title="Naar het laatste bericht"
        >
          <ArrowDownIcon size={16} />
        </button>
      )}

      <Composer
        value={draft}
        onChange={setDraft}
        onSubmit={handleSend}
        onStop={handleStop}
        streaming={streaming}
        maxChars={maxChars}
        textareaRef={textareaRef}
      />
    </div>
  )
}
