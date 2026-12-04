import { useCallback, useEffect, useRef, useState } from 'react'
import { Composer } from './components/Composer'
import { EmptyState } from './components/EmptyState'
import { MessageItem } from './components/MessageItem'
import { Sidebar } from './components/Sidebar'
import { TopBar } from './components/TopBar'
import { AlertIcon, ArrowDownIcon, RefreshIcon } from './components/icons'
import { ApiError, fetchHealth, streamChat } from './lib/api'
import {
  alsChatBericht,
  createConversation,
  deleteConversation,
  getConversation,
  listConversations,
  titelVoorBericht,
  updateConversation,
} from './lib/conversations'
import type { ConversationSummary } from './lib/conversations'
import { deleteDocument, listDocuments, uploadDocument } from './lib/documents'
import { pickModel, providerVoorModel } from './lib/models'
import { loadLaatsteGesprek, loadTheme, saveLaatsteGesprek, saveTheme } from './lib/storage'
import type { ChatMessage, DocumentInfo, HealthInfo, Theme } from './lib/types'

const FALLBACK_MAX_INPUT_CHARS = 24_000

function newId(): string {
  return typeof crypto !== 'undefined' && 'randomUUID' in crypto
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(36).slice(2)}`
}

function systemTheme(): Theme {
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

/** Vastgepind bovenaan, daarna op laatst bijgewerkt. */
function sorteerGesprekken(lijst: ConversationSummary[]): ConversationSummary[] {
  return [...lijst].sort((a, b) => {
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
  const [model, setModel] = useState('')
  const [provider, setProvider] = useState('ollama')
  const [theme, setTheme] = useState<Theme>(() => loadTheme() ?? systemTheme())
  const [atBottom, setAtBottom] = useState(true)

  const [gesprekken, setGesprekken] = useState<ConversationSummary[]>([])
  const [actiefId, setActiefId] = useState<string | null>(null)
  const [documenten, setDocumenten] = useState<DocumentInfo[]>([])
  const [documentsOn, setDocumentsOn] = useState(false)
  const [zoekterm, setZoekterm] = useState('')
  const [ladenLijst, setLadenLijst] = useState(true)
  const [zijbalkOpen, setZijbalkOpen] = useState(false)

  const abortRef = useRef<AbortController | null>(null)
  const streamingRef = useRef(false)
  const scrollRef = useRef<HTMLDivElement>(null)
  const atBottomRef = useRef(true)
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const healthRef = useRef<HealthInfo | null>(null)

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
    healthRef.current = health
  }, [health])

  useEffect(() => {
    if (!health) return
    const provs = health.providers ?? []
    if (provs.length === 0) return

    const actief = provs.find((item) => item.name === provider)
    if (actief && actief.models.includes(model)) return

    const doel = provs.find((item) => item.reachable && item.models.length > 0) ?? provs[0]
    const gekozen = pickModel(doel.models, model, doel.default_model)
    if (gekozen !== model) setModel(gekozen)
    if (doel.name !== provider) setProvider(doel.name)
  }, [health, model, provider])

  useEffect(() => {
    const element = scrollRef.current
    if (element && atBottomRef.current) element.scrollTop = element.scrollHeight
  }, [messages, streaming])

  useEffect(() => {
    textareaRef.current?.focus()
  }, [])

  const laadDocumenten = useCallback(async () => {
    try {
      setDocumenten(await listDocuments())
    } catch {
      setDocumenten([])
    }
  }, [])

  const uploadDocument_ = useCallback(
    async (bestand: File) => {
      try {
        await uploadDocument(bestand)
        await laadDocumenten()
        setDocumentsOn(true)
      } catch (error) {
        const tekst = error instanceof ApiError ? error.message : 'Uploaden is mislukt.'
        setMessages((vorige) => [
          ...vorige,
          { id: newId(), role: 'assistant', content: '', createdAt: Date.now(), error: tekst },
        ])
      }
    },
    [laadDocumenten],
  )

  const verwijderDocument_ = useCallback(
    async (id: string) => {
      try {
        await deleteDocument(id)
        await laadDocumenten()
      } catch {
        /* het document blijft dan staan */
      }
    },
    [laadDocumenten],
  )

  const laadGesprekken = useCallback(async (zoek: string) => {
    try {
      setGesprekken(sorteerGesprekken(await listConversations(zoek)))
    } catch {
      /* lijst blijft staan; de melding bovenaan zegt genoeg */
    } finally {
      setLadenLijst(false)
    }
  }, [])

  useEffect(() => {
    const timer = window.setTimeout(
      () => {
        void laadGesprekken(zoekterm)
      },
      zoekterm ? 250 : 0,
    )
    return () => window.clearTimeout(timer)
  }, [zoekterm, laadGesprekken])

  const openGesprek = useCallback(async (id: string) => {
    // Wisselen van gesprek stopt een lopend antwoord; de backend bewaart het deel.
    abortRef.current?.abort()
    try {
      const detail = await getConversation(id)
      setActiefId(detail.id)
      setMessages(detail.messages.map(alsChatBericht))
      if (detail.model) {
        const naam = providerVoorModel(healthRef.current?.providers ?? [], detail.model)
        if (naam) setProvider(naam)
        setModel(detail.model)
      }
      saveLaatsteGesprek(detail.id)
      setZijbalkOpen(false)
      atBottomRef.current = true
      setAtBottom(true)
    } catch {
      saveLaatsteGesprek(null)
    }
  }, [])

  useEffect(() => {
    const laatste = loadLaatsteGesprek()
    if (laatste) void openGesprek(laatste)
  }, [openGesprek])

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
    async (tekst: string) => {
      if (streamingRef.current) return
      streamingRef.current = true
      setStreaming(true)

      let gesprekId = actiefId
      if (!gesprekId) {
        try {
          const nieuw = await createConversation()
          gesprekId = nieuw.id
          setActiefId(nieuw.id)
          saveLaatsteGesprek(nieuw.id)
          // Meteen de titel tonen; de server zet dezelfde titel bij het eerste bericht.
          setGesprekken((huidig) =>
            sorteerGesprekken([{ ...nieuw, title: titelVoorBericht(tekst) }, ...huidig]),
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
                'Kon geen nieuw gesprek aanmaken. Draait de backend in de nieuwste versie? ' +
                'Herstart hem met .\\stop.cmd en .\\start.cmd en probeer opnieuw.',
            },
          ])
          return
        }
      }

      const basis = messages.filter((bericht) => !bericht.error)
      const userMessage: ChatMessage = {
        id: newId(),
        role: 'user',
        content: tekst,
        createdAt: Date.now(),
      }
      const assistantId = newId()

      setMessages([
        ...basis,
        userMessage,
        { id: assistantId, role: 'assistant', content: '', createdAt: Date.now() },
      ])
      atBottomRef.current = true
      setAtBottom(true)

      const controller = new AbortController()
      abortRef.current = controller
      let received = ''

      try {
        await streamChat([...basis, userMessage], {
          signal: controller.signal,
          provider: provider || undefined,
          model: model || undefined,
          conversationId: gesprekId,
          useDocuments: documentsOn,
          callbacks: {
            onDelta: (chunk) => {
              received += chunk
              setMessages((vorige) =>
                vorige.map((bericht) =>
                  bericht.id === assistantId
                    ? { ...bericht, content: bericht.content + chunk }
                    : bericht,
                ),
              )
            },
          },
        })

        if (!received.trim() && !controller.signal.aborted) {
          setMessages((vorige) =>
            vorige.map((bericht) =>
              bericht.id === assistantId
                ? { ...bericht, error: 'Het model gaf geen antwoord. Probeer het opnieuw.' }
                : bericht,
            ),
          )
        }
      } catch (error) {
        if (controller.signal.aborted) {
          setMessages((vorige) =>
            vorige.map((bericht) =>
              bericht.id === assistantId ? { ...bericht, stopped: true } : bericht,
            ),
          )
        } else {
          const bericht =
            error instanceof ApiError
              ? error.message
              : 'Er ging iets mis bij het ophalen van het antwoord.'
          setMessages((vorige) =>
            vorige.map((item) => (item.id === assistantId ? { ...item, error: bericht } : item)),
          )
        }
      } finally {
        abortRef.current = null
        streamingRef.current = false
        setStreaming(false)
        void laadGesprekken(zoekterm)
      }
    },
    [actiefId, messages, model, provider, zoekterm, laadGesprekken, documentsOn],
  )

  const handleSend = useCallback(() => {
    const tekst = draft.trim()
    if (!tekst || streamingRef.current) return
    setDraft('')
    void startTurn(tekst)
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
      const index = messages.findIndex((bericht) => bericht.id === assistantId)
      if (index < 1) return
      const vraag = [...messages.slice(0, index)]
        .reverse()
        .find((bericht) => bericht.role === 'user')
      if (!vraag) return
      void startTurn(vraag.content)
    },
    [messages, startTurn],
  )

  const regenereer = useCallback(
    async (assistantId: string) => {
      if (streamingRef.current || !actiefId) return
      const index = messages.findIndex((bericht) => bericht.id === assistantId)
      // Alleen het laatste antwoord kan opnieuw.
      if (index !== messages.length - 1) return
      const gebruikerIndex = messages
        .slice(0, index)
        .map((bericht) => bericht.role)
        .lastIndexOf('user')
      if (gebruikerIndex < 0) return

      const basis = messages.slice(0, gebruikerIndex + 1)
      streamingRef.current = true
      setStreaming(true)
      setMessages([
        ...basis,
        { id: assistantId, role: 'assistant', content: '', createdAt: Date.now() },
      ])

      const controller = new AbortController()
      abortRef.current = controller
      let received = ''

      try {
        await streamChat(basis, {
          signal: controller.signal,
          model: model || undefined,
          provider: provider || undefined,
          conversationId: actiefId,
          regenerate: true,
          useDocuments: documentsOn,
          callbacks: {
            onDelta: (chunk) => {
              received += chunk
              setMessages((vorige) =>
                vorige.map((bericht) =>
                  bericht.id === assistantId
                    ? { ...bericht, content: bericht.content + chunk }
                    : bericht,
                ),
              )
            },
          },
        })
        if (!received.trim() && !controller.signal.aborted) {
          setMessages((vorige) =>
            vorige.map((bericht) =>
              bericht.id === assistantId
                ? { ...bericht, error: 'Het model gaf geen antwoord.' }
                : bericht,
            ),
          )
        }
      } catch (error) {
        const tekst = error instanceof ApiError ? error.message : 'Opnieuw genereren is mislukt.'
        setMessages((vorige) =>
          vorige.map((bericht) =>
            bericht.id === assistantId ? { ...bericht, error: tekst } : bericht,
          ),
        )
      } finally {
        abortRef.current = null
        streamingRef.current = false
        setStreaming(false)
        void laadGesprekken(zoekterm)
      }
    },
    [actiefId, messages, model, provider, zoekterm, laadGesprekken, documentsOn],
  )

  const handleStop = useCallback(() => {
    abortRef.current?.abort()
  }, [])

  const nieuwGesprek = useCallback(() => {
    abortRef.current?.abort()
    setActiefId(null)
    setMessages([])
    setDraft('')
    saveLaatsteGesprek(null)
    setZijbalkOpen(false)
    textareaRef.current?.focus()
  }, [])

  const kiesModel = useCallback(
    (naam: string, gekozen: string) => {
      setProvider(naam)
      setModel(gekozen)
      if (actiefId) {
        void updateConversation(actiefId, { model: gekozen }).catch(() => {
          /* het gesprek houdt zijn oude model; de volgende beurt zet het opnieuw */
        })
      }
    },
    [actiefId],
  )

  const hernoem = useCallback(async (id: string, titel: string) => {
    try {
      const bijgewerkt = await updateConversation(id, { title: titel })
      setGesprekken((huidig) =>
        sorteerGesprekken(huidig.map((gesprek) => (gesprek.id === id ? bijgewerkt : gesprek))),
      )
    } catch {
      /* titel blijft zoals hij was */
    }
  }, [])

  const pin = useCallback(async (id: string, pinned: boolean) => {
    try {
      const bijgewerkt = await updateConversation(id, { pinned })
      setGesprekken((huidig) =>
        sorteerGesprekken(huidig.map((gesprek) => (gesprek.id === id ? bijgewerkt : gesprek))),
      )
    } catch {
      /* niets aan de hand; de lijst blijft */
    }
  }, [])

  const verwijder = useCallback(
    async (id: string) => {
      try {
        await deleteConversation(id)
      } catch {
        return
      }
      setGesprekken((huidig) => huidig.filter((gesprek) => gesprek.id !== id))
      if (id === actiefId) {
        setActiefId(null)
        setMessages([])
        saveLaatsteGesprek(null)
      }
    },
    [actiefId],
  )

  const toggleTheme = useCallback(() => {
    setTheme((huidig) => (huidig === 'dark' ? 'light' : 'dark'))
  }, [])

  const lastAssistantId = [...messages]
    .reverse()
    .find((bericht) => bericht.role === 'assistant')?.id
  const maxChars = health?.max_input_chars ?? FALLBACK_MAX_INPUT_CHARS

  return (
    <div className="app">
      <Sidebar
        gesprekken={gesprekken}
        documenten={documenten}
        onVerwijderDocument={(id) => void verwijderDocument_(id)}
        actiefId={actiefId}
        zoekterm={zoekterm}
        laden={ladenLijst}
        open={zijbalkOpen}
        onZoek={setZoekterm}
        onKies={(id) => void openGesprek(id)}
        onNieuw={nieuwGesprek}
        onHernoem={(id, titel) => void hernoem(id, titel)}
        onPin={(id, pinned) => void pin(id, pinned)}
        onVerwijder={(id) => void verwijder(id)}
        onSluit={() => setZijbalkOpen(false)}
      />

      <div className="app__hoofd">
        <TopBar
          health={health}
          healthError={healthError}
          provider={provider}
          theme={theme}
          onToggleTheme={toggleTheme}
          onNewChat={nieuwGesprek}
          onToggleSidebar={() => setZijbalkOpen((open) => !open)}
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
              <div
                className="messages"
                role="log"
                aria-live="polite"
                aria-relevant="additions text"
              >
                {messages.map((bericht) => (
                  <MessageItem
                    key={bericht.id}
                    message={bericht}
                    streaming={streaming && bericht.id === lastAssistantId}
                    onRetry={handleRetry}
                    onRegenerate={(id) => void regenereer(id)}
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
          providers={health?.providers ?? []}
          provider={provider}
          model={model}
          onModelChange={kiesModel}
          documentCount={documenten.length}
          documentsOn={documentsOn}
          onToggleDocuments={() => setDocumentsOn((huidig) => !huidig)}
          onUpload={(bestand) => void uploadDocument_(bestand)}
        />
      </div>
    </div>
  )
}
