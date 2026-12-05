import { useEffect, useRef, useState } from 'react'
import type { CSSProperties } from 'react'
import { exportUrl } from '../lib/conversations'
import type { ConversationSummary } from '../lib/conversations'
import { groupConversations } from '../lib/groups'
import { loadSidebarWidth, saveSidebarWidth } from '../lib/storage'
import type { DocumentInfo } from '../lib/types'
import {
  CloseIcon,
  DotsIcon,
  DownloadIcon,
  PanelIcon,
  PencilIcon,
  PinIcon,
  PlusIcon,
  SearchIcon,
  TrashIcon,
} from './icons'
import { Logo } from './Logo'
import { SidebarResizer } from './SidebarResizer'

// Matches .conversation__menu in styles.css; the height is a generous estimate.
const MENU_WIDTH = 220
const MENU_HEIGHT = 180

/** Places the menu at its button, opening upwards when there is no room below. */
function menuPosition(button: HTMLElement): CSSProperties {
  const rect = button.getBoundingClientRect()
  const left = Math.max(8, rect.right - MENU_WIDTH)
  return rect.bottom + MENU_HEIGHT > window.innerHeight
    ? { left, bottom: window.innerHeight - rect.top + 4 }
    : { left, top: rect.bottom + 4 }
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} kB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

interface SidebarProps {
  conversations: ConversationSummary[]
  documents: DocumentInfo[]
  onDeleteDocument: (id: string) => void
  activeId: string | null
  searchTerm: string
  loading: boolean
  open: boolean
  onSearch: (term: string) => void
  onSelect: (id: string) => void
  onNewChat: () => void
  onRename: (id: string, title: string) => void
  onPin: (id: string, pinned: boolean) => void
  onDelete: (id: string) => void
  onClose: () => void
  onCollapse: () => void
}

export function Sidebar({
  conversations,
  documents,
  onDeleteDocument,
  activeId,
  searchTerm,
  loading,
  open,
  onSearch,
  onSelect,
  onNewChat,
  onRename,
  onPin,
  onDelete,
  onClose,
  onCollapse,
}: SidebarProps) {
  const [editingId, setEditingId] = useState<string | null>(null)
  const [draftTitle, setDraftTitle] = useState('')
  const [menuId, setMenuId] = useState<string | null>(null)
  const [menuStyle, setMenuStyle] = useState<CSSProperties>({})
  const [width, setWidth] = useState(loadSidebarWidth)
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (editingId) inputRef.current?.select()
  }, [editingId])

  useEffect(() => {
    saveSidebarWidth(width)
  }, [width])

  // The menu is fixed to the screen, so it cannot follow its row.
  useEffect(() => {
    if (!menuId) return
    const close = () => setMenuId(null)
    window.addEventListener('resize', close)
    return () => window.removeEventListener('resize', close)
  }, [menuId])

  function startEditing(conversation: ConversationSummary) {
    setMenuId(null)
    setEditingId(conversation.id)
    setDraftTitle(conversation.title)
  }

  function saveTitle() {
    if (!editingId) return
    const title = draftTitle.trim()
    if (title) onRename(editingId, title)
    setEditingId(null)
  }

  function remove(conversation: ConversationSummary) {
    if (window.confirm(`Delete conversation "${conversation.title}"?`)) {
      onDelete(conversation.id)
    }
  }

  const empty = loading ? 'Loading…' : searchTerm ? 'Nothing found.' : 'No conversations yet.'

  function renderRow(conversation: ConversationSummary) {
    const menuOpen = menuId === conversation.id

    return (
      <li
        key={conversation.id}
        className={`conversation${conversation.id === activeId ? ' is-active' : ''}`}
        onKeyDown={(event) => {
          if (event.key === 'Escape') setMenuId(null)
        }}
        onBlur={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget)) setMenuId(null)
        }}
      >
        <div className="conversation__row">
          {editingId === conversation.id ? (
            <input
              ref={inputRef}
              className="conversation__input"
              value={draftTitle}
              aria-label="Rename conversation"
              onChange={(event) => setDraftTitle(event.target.value)}
              onBlur={saveTitle}
              onKeyDown={(event) => {
                if (event.key === 'Enter') {
                  event.preventDefault()
                  saveTitle()
                }
                if (event.key === 'Escape') {
                  event.preventDefault()
                  setEditingId(null)
                }
              }}
            />
          ) : (
            <button
              type="button"
              className="conversation__button"
              title={conversation.title}
              aria-current={conversation.id === activeId ? 'true' : undefined}
              onClick={() => onSelect(conversation.id)}
            >
              {conversation.title}
            </button>
          )}
          <button
            type="button"
            className="icon-btn icon-btn--small conversation__more"
            aria-expanded={menuOpen}
            aria-label={`Actions for ${conversation.title}`}
            title="Actions"
            onClick={(event) => {
              // Safari does not focus a button on click; without focus onBlur never closes.
              // No scrolling here: a scroll of the list closes the menu.
              event.currentTarget.focus({ preventScroll: true })
              setMenuStyle(menuPosition(event.currentTarget))
              setMenuId(menuOpen ? null : conversation.id)
            }}
          >
            <DotsIcon size={15} />
          </button>
        </div>

        {menuOpen && (
          <div
            className="conversation__menu"
            style={menuStyle}
            onMouseDown={(event) => event.preventDefault()}
          >
            <button
              type="button"
              onClick={() => {
                setMenuId(null)
                onPin(conversation.id, !conversation.pinned)
              }}
            >
              <PinIcon size={14} />
              <span>{conversation.pinned ? 'Unpin' : 'Pin'}</span>
            </button>
            <button type="button" onClick={() => startEditing(conversation)}>
              <PencilIcon size={14} />
              <span>Rename</span>
            </button>
            <a href={exportUrl(conversation.id)} download>
              <DownloadIcon size={14} />
              <span>Export as Markdown</span>
            </a>
            <button type="button" onClick={() => remove(conversation)}>
              <TrashIcon size={14} />
              <span>Delete</span>
            </button>
          </div>
        )}
      </li>
    )
  }

  return (
    <>
      {open && (
        <button
          type="button"
          className="sidebar__overlay"
          aria-label="Close sidebar"
          onClick={onClose}
        />
      )}

      <aside
        className={`sidebar${open ? ' is-open' : ''}`}
        aria-label="Conversations"
        style={{ '--sidebar-width': `${width}px` } as CSSProperties}
      >
        <div className="sidebar__head">
          <span className="sidebar__brand">
            <Logo />
          </span>
          <button
            type="button"
            className="icon-btn sidebar__collapse"
            onClick={onCollapse}
            title="Collapse sidebar"
            aria-label="Collapse sidebar"
          >
            <PanelIcon size={17} />
          </button>
          <button
            type="button"
            className="icon-btn sidebar__close"
            onClick={onClose}
            title="Close sidebar"
            aria-label="Close sidebar"
          >
            <CloseIcon size={17} />
          </button>
        </div>

        <button type="button" className="sidebar__new" onClick={onNewChat}>
          <PlusIcon size={15} />
          <span>New conversation</span>
        </button>

        <label className="sidebar__search">
          <SearchIcon size={15} />
          <span className="sr-only">Search conversations</span>
          <input
            type="search"
            value={searchTerm}
            placeholder="Search…"
            onChange={(event) => onSearch(event.target.value)}
          />
        </label>

        <div className="sidebar__list" onScroll={() => setMenuId(null)}>
          {conversations.length === 0 && <p className="sidebar__empty">{empty}</p>}

          {groupConversations(conversations).map((group) => (
            <section key={group.label}>
              <h2 className="sidebar__heading">{group.label}</h2>
              <ul>{group.conversations.map(renderRow)}</ul>
            </section>
          ))}
        </div>

        {documents.length > 0 && (
          <section className="sidebar__docs" aria-label="Documents">
            <span className="sidebar__heading">Documents</span>
            <ul className="doc-list">
              {documents.map((document) => (
                <li key={document.id} className="doc">
                  <span className="doc__name" title={document.name}>
                    {document.name}
                  </span>
                  <span className="doc__size">
                    {formatSize(document.size)}
                    {document.truncated && ' · truncated'}
                  </span>
                  <button
                    type="button"
                    className="icon-btn icon-btn--small"
                    onClick={() => onDeleteDocument(document.id)}
                    title="Delete document"
                    aria-label={`Delete document ${document.name}`}
                  >
                    <TrashIcon size={14} />
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}

        <SidebarResizer width={width} onChange={setWidth} />
      </aside>
    </>
  )
}
