import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ApiKeysDialog } from './components/ApiKeysDialog'
import { Composer } from './components/Composer'
import { EmptyState } from './components/EmptyState'
import { MessageItem } from './components/MessageItem'
import { Sidebar } from './components/Sidebar'
import { TopBar } from './components/TopBar'
import { AlertIcon, ArrowDownIcon, RefreshIcon } from './components/icons'
import { ApiError, fetchHealth, streamChat } from './lib/api'
import {
  asChatMessage,
  createConversation,
  deleteConversation,
  getConversation,
  listConversations,
  titleForMessage,
  updateConversation,
} from './lib/conversations'
import type { ConversationSummary } from './lib/conversations'
import { deleteDocument, listDocuments, uploadDocument } from './lib/documents'
import { loadKeys, removeKey, saveKey } from './lib/keys'
import { nextSelection, pickModel, providerForConversation } from './lib/models'
import { fetchCloudProvider, fetchCloudVendors, loadCloudProvider } from './lib/providers'
import {
  loadLastConversation,
  loadModelChoice,
  loadPalette,
  loadSidebarCollapsed,
  loadStyle,
  loadTheme,
  saveLastConversation,
  saveModelChoice,
  savePalette,
  saveSidebarCollapsed,
  saveStyle,
  saveTheme,
} from './lib/storage'
import type {
  ChatMessage,
  CloudVendor,
  DocumentInfo,
  HealthInfo,
  Palette,
  ProviderInfo,
  Style,
  Theme,
} from './lib/types'

const FALLBACK_MAX_INPUT_CHARS = 24_000

function newId(): string {
  return typeof crypto !== 'undefined' && 'randomUUID' in crypto
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(36).slice(2)}`
}

function systemTheme(): Theme {
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

/** Pinned first, then most recently updated. */
function sortConversations(list: ConversationSummary[]): ConversationSummary[] {
  return [...list].sort((a, b) => {
    if (a.pinned !== b.pinned) return a.pinned ? -1 : 1
    return b.updated_at.localeCompare(a.updated_at)
  })
}

export default function App() {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [draft, setDraft] = useState('')
  const [streaming, setStreaming] = useState(false)
  const [health, setHealth] = useState<HealthInfo | null>(null)
  const [healthError, setHealthError] = useState<string | null>(null)
  const [model, setModel] = useState(() => loadModelChoice()?.model ?? '')
  const [provider, setProvider] = useState(() => loadModelChoice()?.provider ?? 'ollama')
  const [apiKeys, setApiKeys] = useState(loadKeys)
  const [vendors, setVendors] = useState<CloudVendor[]>([])
  const [cloud, setCloud] = useState<Record<string, ProviderInfo>>({})
  const [keysOpen, setKeysOpen] = useState(false)
  const [theme, setTheme] = useState<Theme>(() => loadTheme() ?? systemTheme())
  const [style, setStyle] = useState<Style>(() => loadStyle() ?? 'line')
  const [palette, setPalette] = useState<Palette>(() => loadPalette() ?? 'style')
  const [collapsed, setCollapsed] = useState(loadSidebarCollapsed)
  const [activeTitle, setActiveTitle] = useState('')
  const [atBottom, setAtBottom] = useState(true)

  const [conversations, setConversations] = useState<ConversationSummary[]>([])
  const [activeId, setActiveId] = useState<string | null>(null)
  const [documents, setDocuments] = useState<DocumentInfo[]>([])
  const [documentsOn, setDocumentsOn] = useState(false)
  const [searchTerm, setSearchTerm] = useState('')
  const [listLoading, setListLoading] = useState(true)
  const [sidebarOpen, setSidebarOpen] = useState(false)

  const abortRef = useRef<AbortController | null>(null)
  const streamingRef = useRef(false)
  const scrollRef = useRef<HTMLDivElement>(null)
  const atBottomRef = useRef(true)
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const providersRef = useRef<ProviderInfo[]>([])
  const providerRef = useRef(provider)
  const apiKeysRef = useRef(apiKeys)
  const vendorsRef = useRef<CloudVendor[]>([])
  const loadingKeysRef = useRef(new Set<string>())

  useEffect(() => {
    document.documentElement.dataset.theme = theme
    saveTheme(theme)
  }, [theme])

  useEffect(() => {
    document.documentElement.dataset.style = style
    saveStyle(style)
  }, [style])

  useEffect(() => {
    document.documentElement.dataset.palette = palette
    savePalette(palette)
  }, [palette])

  useEffect(() => {
    saveSidebarCollapsed(collapsed)
  }, [collapsed])

  const checkHealth = useCallback(async () => {
    try {
      const info = await fetchHealth()
      setHealth(info)
      setHealthError(null)
    } catch (error) {
      setHealth(null)
      setHealthError(error instanceof Error ? error.message : 'Health check failed.')
    }
  }, [])

  useEffect(() => {
    void checkHealth()
    const interval = window.setInterval(() => {
      if (!document.hidden) void checkHealth()
    }, 30_000)
    return () => window.clearInterval(interval)
  }, [checkHealth])

  // The vendors that accept a user key, and the models for the keys we have.
  // Whatever failed earlier is tried again.
  const loadCloud = useCallback(async () => {
    if (vendorsRef.current.length === 0) {
      vendorsRef.current = await fetchCloudVendors()
      setVendors(vendorsRef.current)
    }
    await Promise.all(
      vendorsRef.current.map(async (vendor) => {
        const { name } = vendor
        const key = apiKeysRef.current[name]
        const loaded = providersRef.current.some((item) => item.name === name && item.reachable)
        if (!key || loaded || loadingKeysRef.current.has(name)) return
        loadingKeysRef.current.add(name)
        try {
          const info = await loadCloudProvider(vendor, key, () => apiKeysRef.current[name])
          if (info) setCloud((current) => ({ ...current, [name]: info }))
        } finally {
          loadingKeysRef.current.delete(name)
        }
      }),
    )
  }, [])

  // At startup, and again after every health check.
  useEffect(() => {
    loadCloud().catch(() => {
      /* without the list the app still works with the local providers */
    })
  }, [health, loadCloud])

  const providers = useMemo(
    () => [...(health?.providers ?? []), ...vendors.flatMap((vendor) => cloud[vendor.name] ?? [])],
    [health, vendors, cloud],
  )

  useEffect(() => {
    providersRef.current = providers
  }, [providers])

  useEffect(() => {
    providerRef.current = provider
  }, [provider])

  useEffect(() => {
    if (!health) return
    const next = nextSelection(providers, provider, model, provider in apiKeys)
    if (!next) return
    setProvider(next.provider)
    setModel(next.model)
  }, [health, providers, model, provider, apiKeys])

  useEffect(() => {
    if (model) saveModelChoice({ provider, model })
  }, [provider, model])

  const addKey = useCallback(async (vendor: CloudVendor, key: string, remember: boolean) => {
    // Only a key that works is stored.
    const info = await fetchCloudProvider(vendor, key)
    saveKey(vendor.name, key, remember)
    apiKeysRef.current = { ...apiKeysRef.current, [vendor.name]: key }
    setApiKeys(apiKeysRef.current)
    setCloud((current) => ({ ...current, [vendor.name]: info }))

    // Adding a key while the selected local provider is down is a request to use it.
    const selected = providerRef.current
    const works = providersRef.current.some(
      (item) => item.name === selected && item.reachable && item.models.length > 0,
    )
    if (!works && !(selected in apiKeysRef.current) && info.models.length > 0) {
      setProvider(vendor.name)
      setModel(pickModel(info.models, '', info.default_model))
    }
  }, [])

  const forgetKey = useCallback((name: string) => {
    removeKey(name)
    const others = <T,>(current: Record<string, T>): Record<string, T> =>
      Object.fromEntries(Object.entries(current).filter(([vendor]) => vendor !== name))
    apiKeysRef.current = others(apiKeysRef.current)
    setApiKeys(apiKeysRef.current)
    setCloud(others)
  }, [])

  useEffect(() => {
    const element = scrollRef.current
    if (element && atBottomRef.current) element.scrollTop = element.scrollHeight
  }, [messages, streaming])

  useEffect(() => {
    textareaRef.current?.focus()
  }, [])

  const loadDocuments = useCallback(async () => {
    try {
      setDocuments(await listDocuments())
    } catch {
      setDocuments([])
    }
  }, [])

  useEffect(() => {
    void loadDocuments()
  }, [loadDocuments])

  const handleUpload = useCallback(
    async (file: File) => {
      try {
        await uploadDocument(file)
        await loadDocuments()
        setDocumentsOn(true)
      } catch (error) {
        const text = error instanceof ApiError ? error.message : 'Upload failed.'
        setMessages((previous) => [
          ...previous,
          { id: newId(), role: 'assistant', content: '', createdAt: Date.now(), error: text },
        ])
      }
    },
    [loadDocuments],
  )

  const removeDocument = useCallback(
    async (id: string) => {
      try {
        await deleteDocument(id)
        await loadDocuments()
      } catch {
        /* the document simply stays */
      }
    },
    [loadDocuments],
  )

  const loadConversations = useCallback(async (search: string) => {
    try {
      setConversations(sortConversations(await listConversations(search)))
    } catch {
      /* the list stays; the banner at the top says enough */
    } finally {
      setListLoading(false)
    }
  }, [])

  useEffect(() => {
    const timer = window.setTimeout(
      () => {
        void loadConversations(searchTerm)
      },
      searchTerm ? 250 : 0,
    )
    return () => window.clearTimeout(timer)
  }, [searchTerm, loadConversations])

  const openConversation = useCallback(async (id: string) => {
    // Switching conversation stops a running answer; the backend keeps the partial one.
    abortRef.current?.abort()
    try {
      const detail = await getConversation(id)
      setActiveId(detail.id)
      setActiveTitle(detail.title)
      const loaded = detail.messages.map(asChatMessage)
      setMessages(loaded)
      if (detail.model) {
        const providerName =
          detail.provider ?? providerForConversation(loaded, providersRef.current, detail.model)
        if (providerName) setProvider(providerName)
        setModel(detail.model)
      }
      saveLastConversation(detail.id)
      setSidebarOpen(false)
      atBottomRef.current = true
      setAtBottom(true)
    } catch {
      saveLastConversation(null)
    }
  }, [])

  useEffect(() => {
    const lastId = loadLastConversation()
    if (lastId) void openConversation(lastId)
  }, [openConversation])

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

  const startTurn = useCallback(
    async (text: string) => {
      if (streamingRef.current) return
      streamingRef.current = true
      setStreaming(true)

      let conversationId = activeId
      if (!conversationId) {
        try {
          const next = await createConversation()
          conversationId = next.id
          setActiveId(next.id)
          setActiveTitle(titleForMessage(text))
          saveLastConversation(next.id)
          // Show the title right away; the server sets the same title on the first message.
          setConversations((current) =>
            sortConversations([{ ...next, title: titleForMessage(text) }, ...current]),
          )
        } catch {
          streamingRef.current = false
          setStreaming(false)
          setMessages([
            {
              id: newId(),
              role: 'assistant',
              content: '',
              createdAt: Date.now(),
              error:
                'Could not create a new conversation. Is the backend running the latest version? ' +
                'Restart it with .\\stop.cmd and .\\start.cmd and try again.',
            },
          ])
          return
        }
      }

      const history = messages.filter((message) => !message.error)
      const userMessage: ChatMessage = {
        id: newId(),
        role: 'user',
        content: text,
        createdAt: Date.now(),
      }
      const assistantId = newId()

      setMessages([
        ...history,
        userMessage,
        { id: assistantId, role: 'assistant', content: '', createdAt: Date.now() },
      ])
      atBottomRef.current = true
      setAtBottom(true)

      const controller = new AbortController()
      abortRef.current = controller
      let received = ''

      try {
        await streamChat([...history, userMessage], {
          signal: controller.signal,
          provider: provider || undefined,
          model: model || undefined,
          apiKey: apiKeys[provider],
          conversationId: conversationId,
          useDocuments: documentsOn,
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
                ? { ...message, error: 'The model returned no answer. Please try again.' }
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
          const message =
            error instanceof ApiError
              ? error.message
              : 'Something went wrong while fetching the answer.'
          setMessages((previous) =>
            previous.map((item) => (item.id === assistantId ? { ...item, error: message } : item)),
          )
        }
      } finally {
        abortRef.current = null
        streamingRef.current = false
        setStreaming(false)
        void loadConversations(searchTerm)
      }
    },
    [activeId, messages, model, provider, apiKeys, searchTerm, loadConversations, documentsOn],
  )

  const handleSend = useCallback(() => {
    const text = draft.trim()
    if (!text || streamingRef.current) return
    setDraft('')
    void startTurn(text)
  }, [draft, startTurn])

  const handlePick = useCallback(
    (prompt: string) => {
      if (streamingRef.current) return
      void startTurn(prompt)
    },
    [startTurn],
  )

  const handleRetry = useCallback(
    (assistantId: string) => {
      if (streamingRef.current) return
      const index = messages.findIndex((message) => message.id === assistantId)
      if (index < 1) return
      const lastUserMessage = [...messages.slice(0, index)]
        .reverse()
        .find((message) => message.role === 'user')
      if (!lastUserMessage) return
      void startTurn(lastUserMessage.content)
    },
    [messages, startTurn],
  )

  const regenerateAnswer = useCallback(
    async (assistantId: string) => {
      if (streamingRef.current || !activeId) return
      const index = messages.findIndex((message) => message.id === assistantId)
      // Only the last answer can be regenerated.
      if (index !== messages.length - 1) return
      const userIndex = messages
        .slice(0, index)
        .map((message) => message.role)
        .lastIndexOf('user')
      if (userIndex < 0) return

      const history = messages.slice(0, userIndex + 1)
      streamingRef.current = true
      setStreaming(true)
      setMessages([
        ...history,
        { id: assistantId, role: 'assistant', content: '', createdAt: Date.now() },
      ])

      const controller = new AbortController()
      abortRef.current = controller
      let received = ''

      try {
        await streamChat(history, {
          signal: controller.signal,
          model: model || undefined,
          provider: provider || undefined,
          apiKey: apiKeys[provider],
          conversationId: activeId,
          regenerate: true,
          useDocuments: documentsOn,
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
                ? { ...message, error: 'The model returned no answer.' }
                : message,
            ),
          )
        }
      } catch (error) {
        const text = error instanceof ApiError ? error.message : 'Regenerating failed.'
        setMessages((previous) =>
          previous.map((message) =>
            message.id === assistantId ? { ...message, error: text } : message,
          ),
        )
      } finally {
        abortRef.current = null
        streamingRef.current = false
        setStreaming(false)
        void loadConversations(searchTerm)
      }
    },
    [activeId, messages, model, provider, apiKeys, searchTerm, loadConversations, documentsOn],
  )

  const handleStop = useCallback(() => {
    abortRef.current?.abort()
  }, [])

  const newConversation = useCallback(() => {
    abortRef.current?.abort()
    setActiveId(null)
    setActiveTitle('')
    setMessages([])
    setDraft('')
    saveLastConversation(null)
    setSidebarOpen(false)
    textareaRef.current?.focus()
  }, [])

  const chooseModel = useCallback(
    (providerName: string, chosen: string) => {
      setProvider(providerName)
      setModel(chosen)
      if (activeId) {
        void updateConversation(activeId, { model: chosen, provider: providerName }).catch(() => {
          /* the conversation keeps its old model; the next turn sets it again */
        })
      }
    },
    [activeId],
  )

  // The title in the top bar only changes when the open conversation was renamed.
  const activeIdRef = useRef<string | null>(null)
  useEffect(() => {
    activeIdRef.current = activeId
  }, [activeId])

  const rename = useCallback(async (id: string, title: string) => {
    try {
      const updated = await updateConversation(id, { title: title })
      if (id === activeIdRef.current) setActiveTitle(updated.title)
      setConversations((current) =>
        sortConversations(
          current.map((conversation) => (conversation.id === id ? updated : conversation)),
        ),
      )
    } catch {
      /* the title stays as it was */
    }
  }, [])

  const pin = useCallback(async (id: string, pinned: boolean) => {
    try {
      const updated = await updateConversation(id, { pinned })
      setConversations((current) =>
        sortConversations(
          current.map((conversation) => (conversation.id === id ? updated : conversation)),
        ),
      )
    } catch {
      /* nothing wrong; the list stays */
    }
  }, [])

  const remove = useCallback(
    async (id: string) => {
      try {
        await deleteConversation(id)
      } catch {
        return
      }
      setConversations((current) => current.filter((conversation) => conversation.id !== id))
      if (id === activeId) {
        setActiveId(null)
        setActiveTitle('')
        setMessages([])
        saveLastConversation(null)
      }
    },
    [activeId],
  )

  const toggleTheme = useCallback(() => {
    setTheme((current) => (current === 'dark' ? 'light' : 'dark'))
  }, [])

  const lastAssistantId = [...messages]
    .reverse()
    .find((message) => message.role === 'assistant')?.id
  const maxChars = health?.max_input_chars ?? FALLBACK_MAX_INPUT_CHARS
  // With a cloud model the Ollama warnings are noise.
  const usingCloud = provider in apiKeys
  const cloudLabel = vendors.find((vendor) => usingCloud && vendor.name === provider)?.label

  return (
    <div className={`app${collapsed ? ' is-collapsed' : ''}`}>
      <Sidebar
        conversations={conversations}
        documents={documents}
        onDeleteDocument={(id) => void removeDocument(id)}
        activeId={activeId}
        searchTerm={searchTerm}
        loading={listLoading}
        open={sidebarOpen}
        onSearch={setSearchTerm}
        onSelect={(id) => void openConversation(id)}
        onNewChat={newConversation}
        onRename={(id, title) => void rename(id, title)}
        onPin={(id, pinned) => void pin(id, pinned)}
        onDelete={(id) => void remove(id)}
        onClose={() => setSidebarOpen(false)}
        onCollapse={() => setCollapsed(true)}
      />

      <div className="app__main">
        <TopBar
          health={health && { ...health, providers }}
          healthError={healthError}
          provider={provider}
          theme={theme}
          style={style}
          title={activeTitle || 'New conversation'}
          onStyle={setStyle}
          palette={palette}
          onPalette={setPalette}
          onExpand={() => setCollapsed(false)}
          onToggleTheme={toggleTheme}
          onTheme={setTheme}
          onNewChat={newConversation}
          onToggleSidebar={() => setSidebarOpen((open) => !open)}
          hasMessages={messages.length > 0}
        />

        <main className="chat" ref={scrollRef} onScroll={handleScroll}>
          <div className="chat__inner">
            {healthError && (
              <div className="notice notice--error" role="status">
                <AlertIcon size={16} />
                <div className="notice__body">
                  <strong>The backend is unreachable.</strong>
                  <p>Start the Python server on port 8000 and try again.</p>
                  <pre className="notice__code">uvicorn app.main:app --reload --port 8000</pre>
                </div>
                <button type="button" className="ghost-btn" onClick={() => void checkHealth()}>
                  <RefreshIcon size={13} />
                  <span>Check</span>
                </button>
              </div>
            )}

            {health && !health.ollama_reachable && !usingCloud && (
              <div className="notice notice--warn" role="status">
                <AlertIcon size={16} />
                <div className="notice__body">
                  <strong>Ollama is unreachable.</strong>
                  <p>Start Ollama and pull a model, or use your own API key.</p>
                  <pre className="notice__code">{`ollama serve\nollama pull ${health.model}`}</pre>
                </div>
                <button type="button" className="ghost-btn" onClick={() => void checkHealth()}>
                  <RefreshIcon size={13} />
                  <span>Check</span>
                </button>
                <button type="button" className="ghost-btn" onClick={() => setKeysOpen(true)}>
                  <span>API key</span>
                </button>
              </div>
            )}

            {health && health.ollama_reachable && !health.model_available && !usingCloud && (
              <div className="notice notice--warn" role="status">
                <AlertIcon size={16} />
                <div className="notice__body">
                  <strong>Model “{health.model}” was not found.</strong>
                  <p>Pull the model or choose a different one.</p>
                  <pre className="notice__code">{`ollama pull ${health.model}`}</pre>
                </div>
              </div>
            )}

            {messages.length === 0 ? (
              <EmptyState onPick={handlePick} />
            ) : (
              <div
                className="messages"
                role="log"
                aria-live="polite"
                aria-relevant="additions text"
              >
                {messages.map((message) => (
                  <MessageItem
                    key={message.id}
                    message={message}
                    streaming={streaming && message.id === lastAssistantId}
                    onRetry={handleRetry}
                    onRegenerate={(id) => void regenerateAnswer(id)}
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
            aria-label="Jump to the latest message"
            title="Jump to the latest message"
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
          providers={providers}
          provider={provider}
          model={model}
          onModelChange={chooseModel}
          onManageKeys={() => setKeysOpen(true)}
          cloudLabel={cloudLabel ?? null}
          documentCount={documents.length}
          documentsOn={documentsOn}
          onToggleDocuments={() => setDocumentsOn((current) => !current)}
          onUpload={(file) => void handleUpload(file)}
        />
      </div>

      {keysOpen && (
        <ApiKeysDialog
          vendors={vendors}
          keys={apiKeys}
          status={cloud}
          onAdd={addKey}
          onRemove={forgetKey}
          onClose={() => setKeysOpen(false)}
        />
      )}
    </div>
  )
}
