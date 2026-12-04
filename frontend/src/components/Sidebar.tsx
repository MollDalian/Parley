import { useEffect, useRef, useState } from 'react'
import { exportUrl } from '../lib/conversations'
import type { ConversationSummary } from '../lib/conversations'
import type { DocumentInfo } from '../lib/types'
import {
  CloseIcon,
  DownloadIcon,
  PencilIcon,
  PinIcon,
  PlusIcon,
  SearchIcon,
  TrashIcon,
} from './icons'

const datumFormatter = new Intl.DateTimeFormat('nl-NL', { day: 'numeric', month: 'short' })

function datum(iso: string): string {
  const tijd = Date.parse(iso)
  return Number.isNaN(tijd) ? '' : datumFormatter.format(new Date(tijd))
}

function maat(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} kB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

interface SidebarProps {
  conversations: ConversationSummary[]
  documenten: DocumentInfo[]
  onDeleteDocument: (id: string) => void
  activeId: string | null
  searchTerm: string
  laden: boolean
  open: boolean
  onSearch: (term: string) => void
  onSelect: (id: string) => void
  onNewChat: () => void
  onRename: (id: string, title: string) => void
  onPin: (id: string, pinned: boolean) => void
  onDelete: (id: string) => void
  onClose: () => void
}

export function Sidebar({
  conversations,
  documenten,
  onDeleteDocument,
  activeId,
  searchTerm,
  laden,
  open,
  onSearch,
  onSelect,
  onNewChat,
  onRename,
  onPin,
  onDelete,
  onClose,
}: SidebarProps) {
  const [bewerkId, setBewerkId] = useState<string | null>(null)
  const [concept, setConcept] = useState('')
  const invoerRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (bewerkId) invoerRef.current?.select()
  }, [bewerkId])

  function startBewerken(conversation: ConversationSummary) {
    setBewerkId(conversation.id)
    setConcept(conversation.title)
  }

  function saveTitle() {
    if (!bewerkId) return
    const title = concept.trim()
    if (title) onRename(bewerkId, title)
    setBewerkId(null)
  }

  function remove(conversation: ConversationSummary) {
    if (window.confirm(`Gesprek "${conversation.title}" verwijderen?`)) {
      onDelete(conversation.id)
    }
  }

  const empty = laden ? 'Laden…' : searchTerm ? 'Niets gevonden.' : 'Nog geen gesprekken.'

  return (
    <>
      {open && (
        <button
          type="button"
          className="sidebar__overlay"
          aria-label="Zijbalk sluiten"
          onClick={onClose}
        />
      )}

      <aside className={`sidebar${open ? ' is-open' : ''}`} aria-label="Gesprekken">
        <div className="sidebar__head">
          <span className="sidebar__heading">Gesprekken</span>
          <div className="sidebar__buttons">
            <button
              type="button"
              className="icon-btn"
              onClick={onNewChat}
              title="Nieuw gesprek"
              aria-label="Nieuw gesprek"
            >
              <PlusIcon size={17} />
            </button>
            <button
              type="button"
              className="icon-btn sidebar__close"
              onClick={onClose}
              title="Zijbalk sluiten"
              aria-label="Zijbalk sluiten"
            >
              <CloseIcon size={17} />
            </button>
          </div>
        </div>

        <label className="sidebar__search">
          <SearchIcon size={15} />
          <span className="sr-only">Gesprekken zoeken</span>
          <input
            type="search"
            value={searchTerm}
            placeholder="Zoeken…"
            onChange={(event) => onSearch(event.target.value)}
          />
        </label>

        <ul className="sidebar__list">
          {conversations.length === 0 && <li className="sidebar__empty">{empty}</li>}

          {conversations.map((conversation) => (
            <li
              key={conversation.id}
              className={`conversation${conversation.id === activeId ? ' is-active' : ''}`}
            >
              {bewerkId === conversation.id ? (
                <input
                  ref={invoerRef}
                  className="conversation__input"
                  value={concept}
                  aria-label="Titel wijzigen"
                  onChange={(event) => setConcept(event.target.value)}
                  onBlur={saveTitle}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter') {
                      event.preventDefault()
                      saveTitle()
                    }
                    if (event.key === 'Escape') {
                      event.preventDefault()
                      setBewerkId(null)
                    }
                  }}
                />
              ) : (
                <button
                  type="button"
                  className="conversation__button"
                  onClick={() => onSelect(conversation.id)}
                >
                  <span className="conversation__title">{conversation.title}</span>
                  <span className="conversation__meta">
                    {conversation.pinned && <PinIcon size={11} />}
                    {datum(conversation.updated_at)}
                  </span>
                </button>
              )}

              <div className="conversation__actions">
                <button
                  type="button"
                  className="icon-btn icon-btn--klein"
                  onClick={() => onPin(conversation.id, !conversation.pinned)}
                  title={conversation.pinned ? 'Losmaken' : 'Vastpinnen'}
                  aria-label={conversation.pinned ? 'Losmaken' : 'Vastpinnen'}
                >
                  <PinIcon size={14} />
                </button>
                <button
                  type="button"
                  className="icon-btn icon-btn--klein"
                  onClick={() => startBewerken(conversation)}
                  title="Titel wijzigen"
                  aria-label="Titel wijzigen"
                >
                  <PencilIcon size={14} />
                </button>
                <a
                  className="icon-btn icon-btn--klein"
                  href={exportUrl(conversation.id)}
                  download
                  title="Exporteren als Markdown"
                  aria-label="Exporteren als Markdown"
                >
                  <DownloadIcon size={14} />
                </a>
                <button
                  type="button"
                  className="icon-btn icon-btn--klein"
                  onClick={() => remove(conversation)}
                  title="Verwijderen"
                  aria-label="Verwijderen"
                >
                  <TrashIcon size={14} />
                </button>
              </div>
            </li>
          ))}
        </ul>

        {documenten.length > 0 && (
          <section className="sidebar__docs" aria-label="Documenten">
            <span className="sidebar__heading">Documenten</span>
            <ul className="doc-list">
              {documenten.map((document) => (
                <li key={document.id} className="doc">
                  <span className="doc__name" title={document.name}>
                    {document.name}
                  </span>
                  <span className="doc__size">
                    {maat(document.size)}
                    {document.truncated && ' · ingekort'}
                  </span>
                  <button
                    type="button"
                    className="icon-btn icon-btn--klein"
                    onClick={() => onDeleteDocument(document.id)}
                    title="Document verwijderen"
                    aria-label={`Document ${document.name} verwijderen`}
                  >
                    <TrashIcon size={14} />
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}
      </aside>
    </>
  )
}
