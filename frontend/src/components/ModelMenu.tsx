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
  const wrapRef = useRef<HTMLDivElement>(null)
  const triggerRef = useRef<HTMLButtonElement>(null)
  const menuRef = useRef<HTMLDivElement>(null)

  const options = useMemo(
    () =>
      providers.flatMap((item) =>
        item.models.map((name) => ({ provider: item.name, model: name })),
      ),
    [providers],
  )

  const activeLabel = providers.find((item) => item.name === provider)?.label ?? ''

  useEffect(() => {
    if (!open) return

    function handleOutside(event: PointerEvent) {
      if (!wrapRef.current?.contains(event.target as Node)) setOpen(false)
    }

    function escape(event: globalThis.KeyboardEvent) {
      if (event.key !== 'Escape') return
      setOpen(false)
      triggerRef.current?.focus()
    }

    document.addEventListener('pointerdown', handleOutside)
    document.addEventListener('keydown', escape)
    return () => {
      document.removeEventListener('pointerdown', handleOutside)
      document.removeEventListener('keydown', escape)
    }
  }, [open])

  useEffect(() => {
    if (!open) return
    const items = menuRef.current?.querySelectorAll<HTMLButtonElement>('[role="menuitemradio"]')
    if (!items || items.length === 0) return
    const buttons = [...items]
    const index = Math.max(
      buttons.findIndex((item) => item.getAttribute('aria-checked') === 'true'),
      0,
    )
    buttons.at(index)?.focus()
  }, [open])

  function handleArrows(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return
    const items = [
      ...(menuRef.current?.querySelectorAll<HTMLButtonElement>('[role^="menuitem"]') ?? []),
    ]
    if (items.length === 0) return
    event.preventDefault()
    const current = items.indexOf(document.activeElement as HTMLButtonElement)
    const next =
      event.key === 'ArrowDown'
        ? (current + 1 + items.length) % items.length
        : (current - 1 + items.length) % items.length
    items[next]?.focus()
  }

  function choose(providerName: string, modelName: string) {
    onModelChange(providerName, modelName)
    setOpen(false)
    triggerRef.current?.focus()
  }

  function toggle() {
    setFilter('')
    setOpen((current) => !current)
  }

  function manageKeys() {
    setOpen(false)
    onManageKeys()
  }

  if (options.length === 0 && !providers.some((item) => item.cloud)) {
    return (
      <button type="button" className="model-trigger" onClick={onManageKeys}>
        Add API key
      </button>
    )
  }

  const needle = filter.trim().toLowerCase()

  return (
    <div className="model-menu-wrap" ref={wrapRef}>
      <button
        ref={triggerRef}
        type="button"
        className={`model-trigger${open ? ' is-open' : ''}`}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={toggle}
      >
        <span className="model-trigger__name">{model}</span>
        {activeLabel && <span className="model-trigger__meta">{activeLabel}</span>}
        <ChevronDownIcon size={13} />
      </button>

      {open && (
        <div
          ref={menuRef}
          className="model-menu"
          role="menu"
          aria-label="Choose model"
          onKeyDown={handleArrows}
        >
          {options.length >= FILTER_FROM && (
            <input
              type="search"
              className="model-menu__filter"
              value={filter}
              placeholder="Search models…"
              aria-label="Search models"
              onChange={(event) => setFilter(event.target.value)}
            />
          )}

          {providers.map((item) => {
            const models = item.models.filter((name) => name.toLowerCase().includes(needle))
            // A cloud provider that failed stays visible, so it does not just vanish.
            const offline = item.cloud && !item.reachable && !needle
            if (models.length === 0 && !offline) return null
            return (
              <div key={item.name} className="model-menu__group">
                <span className="model-menu__heading">
                  {item.label}
                  {item.reachable ? '' : ' (offline)'}
                </span>
                {models.map((name) => {
                  const chosen = item.name === provider && name === model
                  return (
                    <button
                      key={`${item.name}::${name}`}
                      type="button"
                      role="menuitemradio"
                      aria-checked={chosen}
                      className="model-menu__item"
                      onClick={() => choose(item.name, name)}
                    >
                      <span>{name}</span>
                      {chosen && <CheckIcon size={15} />}
                    </button>
                  )
                })}
              </div>
            )
          })}

          {options.length <= 1 && (
            <p className="model-menu__footer">
              More models? Pull one with <code>ollama pull &lt;name&gt;</code> or add an API key.
            </p>
          )}

          <div className="model-menu__group">
            <button type="button" role="menuitem" className="model-menu__item" onClick={manageKeys}>
              Manage API keys…
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
