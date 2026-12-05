import { useEffect, useMemo, useRef, useState } from 'react'
import type { KeyboardEvent } from 'react'
import type { ProviderInfo } from '../lib/types'
import { CheckIcon, ChevronDownIcon } from './icons'

interface ModelMenuProps {
  providers: ProviderInfo[]
  provider: string
  model: string
  onModelChange: (provider: string, model: string) => void
  onManageKeys: () => void
}

/** From this many models on, the menu gets a filter field. */
const FILTER_FROM = 12

/**
 * Model choice as a popover, like the Claude app: a compact trigger under
 * the input, and a menu that opens upwards.
 */
export function ModelMenu({
  providers,
  provider,
  model,
  onModelChange,
  onManageKeys,
}: ModelMenuProps) {
  const [open, setOpen] = useState(false)
  const [filter, setFilter] = useState('')
  const wikkelRef = useRef<HTMLDivElement>(null)
  const triggerRef = useRef<HTMLButtonElement>(null)
  const menuRef = useRef<HTMLDivElement>(null)

  const opties = useMemo(
    () =>
      providers.flatMap((item) =>
        item.models.map((naam) => ({ provider: item.name, model: naam })),
      ),
    [providers],
  )

  const activeLabel = providers.find((item) => item.name === provider)?.label ?? ''

  useEffect(() => {
    if (!open) return

    function buiten(event: PointerEvent) {
      if (!wikkelRef.current?.contains(event.target as Node)) setOpen(false)
    }

    function escape(event: globalThis.KeyboardEvent) {
      if (event.key !== 'Escape') return
      setOpen(false)
      triggerRef.current?.focus()
    }

    document.addEventListener('pointerdown', buiten)
    document.addEventListener('keydown', escape)
    return () => {
      document.removeEventListener('pointerdown', buiten)
      document.removeEventListener('keydown', escape)
    }
  }, [open])

  useEffect(() => {
    if (!open) return
    const items = menuRef.current?.querySelectorAll<HTMLButtonElement>('[role="menuitemradio"]')
    if (!items || items.length === 0) return
    const index = Math.max(
      [...items].findIndex((item) => item.getAttribute('aria-checked') === 'true'),
      0,
    )
    items[index]?.focus()
  }, [open])

  function navigeer(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return
    const items = [
      ...(menuRef.current?.querySelectorAll<HTMLButtonElement>('[role^="menuitem"]') ?? []),
    ]
    if (items.length === 0) return
    event.preventDefault()
    const huidig = items.indexOf(document.activeElement as HTMLButtonElement)
    const volgende =
      event.key === 'ArrowDown'
        ? (huidig + 1 + items.length) % items.length
        : (huidig - 1 + items.length) % items.length
    items[volgende]?.focus()
  }

  function choose(naam: string, gekozen: string) {
    onModelChange(naam, gekozen)
    setOpen(false)
    triggerRef.current?.focus()
  }

  function toggle() {
    setFilter('')
    setOpen((huidig) => !huidig)
  }

  function manageKeys() {
    setOpen(false)
    onManageKeys()
  }

  if (opties.length === 0) {
    return (
      <button type="button" className="model-trigger" onClick={onManageKeys}>
        API-sleutel toevoegen
      </button>
    )
  }

  const needle = filter.trim().toLowerCase()

  return (
    <div className="model-menu-wrap" ref={wikkelRef}>
      <button
        ref={triggerRef}
        type="button"
        className={`model-trigger${open ? ' is-open' : ''}`}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={toggle}
      >
        <span className="model-trigger__naam">{model}</span>
        {activeLabel && <span className="model-trigger__meta">{activeLabel}</span>}
        <ChevronDownIcon size={13} />
      </button>

      {open && (
        <div
          ref={menuRef}
          className="model-menu"
          role="menu"
          aria-label="Model kiezen"
          onKeyDown={navigeer}
        >
          {opties.length >= FILTER_FROM && (
            <input
              type="search"
              className="model-menu__filter"
              value={filter}
              placeholder="Zoek een model…"
              aria-label="Zoek een model"
              onChange={(event) => setFilter(event.target.value)}
            />
          )}

          {providers.map((item) => {
            const models = item.models.filter((naam) => naam.toLowerCase().includes(needle))
            if (models.length === 0) return null
            return (
              <div key={item.name} className="model-menu__groep">
                <span className="model-menu__kop">
                  {item.label}
                  {item.reachable ? '' : ' (offline)'}
                </span>
                {models.map((naam) => {
                  const gekozen = item.name === provider && naam === model
                  return (
                    <button
                      key={`${item.name}::${naam}`}
                      type="button"
                      role="menuitemradio"
                      aria-checked={gekozen}
                      className="model-menu__item"
                      onClick={() => choose(item.name, naam)}
                    >
                      <span>{naam}</span>
                      {gekozen && <CheckIcon size={15} />}
                    </button>
                  )
                })}
              </div>
            )
          })}

          {opties.length <= 1 && (
            <p className="model-menu__voet">
              Meer modellen? Haal er een op met <code>ollama pull &lt;naam&gt;</code> of voeg een
              API-sleutel toe.
            </p>
          )}

          <div className="model-menu__groep">
            <button type="button" role="menuitem" className="model-menu__item" onClick={manageKeys}>
              API-sleutels beheren…
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
