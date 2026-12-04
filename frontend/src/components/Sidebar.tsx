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
  gesprekken: ConversationSummary[]
  documenten: DocumentInfo[]
  onVerwijderDocument: (id: string) => void
  actiefId: string | null
  zoekterm: string
  laden: boolean
  open: boolean
  onZoek: (term: string) => void
  onKies: (id: string) => void
  onNieuw: () => void
  onHernoem: (id: string, titel: string) => void
  onPin: (id: string, pinned: boolean) => void
  onVerwijder: (id: string) => void
  onSluit: () => void
}

export function Sidebar({
  gesprekken,
  documenten,
  onVerwijderDocument,
  actiefId,
  zoekterm,
  laden,
  open,
  onZoek,
  onKies,
  onNieuw,
  onHernoem,
  onPin,
  onVerwijder,
  onSluit,
}: SidebarProps) {
  const [bewerkId, setBewerkId] = useState<string | null>(null)
  const [concept, setConcept] = useState('')
  const invoerRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (bewerkId) invoerRef.current?.select()
  }, [bewerkId])

  function startBewerken(gesprek: ConversationSummary) {
    setBewerkId(gesprek.id)
    setConcept(gesprek.title)
  }

  function bewaarTitel() {
    if (!bewerkId) return
    const titel = concept.trim()
    if (titel) onHernoem(bewerkId, titel)
    setBewerkId(null)
  }

  function verwijder(gesprek: ConversationSummary) {
    if (window.confirm(`Gesprek "${gesprek.title}" verwijderen?`)) {
      onVerwijder(gesprek.id)
    }
  }

  const leeg = laden ? 'Laden…' : zoekterm ? 'Niets gevonden.' : 'Nog geen gesprekken.'

  return (
    <>
      {open && (
        <button
          type="button"
          className="sidebar__overlay"
          aria-label="Zijbalk sluiten"
          onClick={onSluit}
        />
      )}

      <aside className={`sidebar${open ? ' is-open' : ''}`} aria-label="Gesprekken">
        <div className="sidebar__head">
          <span className="sidebar__kop">Gesprekken</span>
          <div className="sidebar__knoppen">
            <button
              type="button"
              className="icon-btn"
              onClick={onNieuw}
              title="Nieuw gesprek"
              aria-label="Nieuw gesprek"
            >
              <PlusIcon size={17} />
            </button>
            <button
              type="button"
              className="icon-btn sidebar__sluit"
              onClick={onSluit}
              title="Zijbalk sluiten"
              aria-label="Zijbalk sluiten"
            >
              <CloseIcon size={17} />
            </button>
          </div>
        </div>

        <label className="sidebar__zoek">
          <SearchIcon size={15} />
          <span className="sr-only">Gesprekken zoeken</span>
          <input
            type="search"
            value={zoekterm}
            placeholder="Zoeken…"
            onChange={(event) => onZoek(event.target.value)}
          />
        </label>

        <ul className="sidebar__lijst">
          {gesprekken.length === 0 && <li className="sidebar__leeg">{leeg}</li>}

          {gesprekken.map((gesprek) => (
            <li
              key={gesprek.id}
              className={`gesprek${gesprek.id === actiefId ? ' is-actief' : ''}`}
            >
              {bewerkId === gesprek.id ? (
                <input
                  ref={invoerRef}
                  className="gesprek__invoer"
                  value={concept}
                  aria-label="Titel wijzigen"
                  onChange={(event) => setConcept(event.target.value)}
                  onBlur={bewaarTitel}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter') {
                      event.preventDefault()
                      bewaarTitel()
                    }
                    if (event.key === 'Escape') {
                      event.preventDefault()
                      setBewerkId(null)
                    }
                  }}
                />
              ) : (
                <button type="button" className="gesprek__knop" onClick={() => onKies(gesprek.id)}>
                  <span className="gesprek__titel">{gesprek.title}</span>
                  <span className="gesprek__meta">
                    {gesprek.pinned && <PinIcon size={11} />}
                    {datum(gesprek.updated_at)}
                  </span>
                </button>
              )}

              <div className="gesprek__acties">
                <button
                  type="button"
                  className="icon-btn icon-btn--klein"
                  onClick={() => onPin(gesprek.id, !gesprek.pinned)}
                  title={gesprek.pinned ? 'Losmaken' : 'Vastpinnen'}
                  aria-label={gesprek.pinned ? 'Losmaken' : 'Vastpinnen'}
                >
                  <PinIcon size={14} />
                </button>
                <button
                  type="button"
                  className="icon-btn icon-btn--klein"
                  onClick={() => startBewerken(gesprek)}
                  title="Titel wijzigen"
                  aria-label="Titel wijzigen"
                >
                  <PencilIcon size={14} />
                </button>
                <a
                  className="icon-btn icon-btn--klein"
                  href={exportUrl(gesprek.id)}
                  download
                  title="Exporteren als Markdown"
                  aria-label="Exporteren als Markdown"
                >
                  <DownloadIcon size={14} />
                </a>
                <button
                  type="button"
                  className="icon-btn icon-btn--klein"
                  onClick={() => verwijder(gesprek)}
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
            <span className="sidebar__kop">Documenten</span>
            <ul className="doc-lijst">
              {documenten.map((document) => (
                <li key={document.id} className="doc">
                  <span className="doc__naam" title={document.name}>
                    {document.name}
                  </span>
                  <span className="doc__maat">
                    {maat(document.size)}
                    {document.truncated && ' · ingekort'}
                  </span>
                  <button
                    type="button"
                    className="icon-btn icon-btn--klein"
                    onClick={() => onVerwijderDocument(document.id)}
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
