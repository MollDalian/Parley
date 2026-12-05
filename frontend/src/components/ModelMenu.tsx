import { useEffect, useMemo, useRef, useState } from 'react'
import type { KeyboardEvent } from 'react'
import type { ProviderInfo } from '../lib/types'
import { CheckIcon, ChevronDownIcon } from './icons'

interface ModelMenuProps {
  providers: ProviderInfo[]
  provider: string
  model: string
  onModelChange: (provider: string, model: string) => void
}

/**
 * Model choice as a popover, like the Claude app: a compact trigger under
 * the input, and a menu that opens upwards.
 */
export function ModelMenu({ providers, provider, model, onModelChange }: ModelMenuProps) {
  const [open, setOpen] = useState(false)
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
    const index = Math.max(
      [...items].findIndex((item) => item.getAttribute('aria-checked') === 'true'),
      0,
    )
    items[index]?.focus()
  }, [open])

  function handleArrows(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return
    const items = [
      ...(menuRef.current?.querySelectorAll<HTMLButtonElement>('[role="menuitemradio"]') ?? []),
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

  if (options.length === 0) return null

  return (
    <div className="model-menu-wrap" ref={wrapRef}>
      <button
        ref={triggerRef}
        type="button"
        className={`model-trigger${open ? ' is-open' : ''}`}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((current) => !current)}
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
          {providers.map((item) => {
            if (item.models.length === 0) return null
            return (
              <div key={item.name} className="model-menu__group">
                <span className="model-menu__heading">
                  {item.label}
                  {item.reachable ? '' : ' (offline)'}
                </span>
                {item.models.map((name) => {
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
              More models? Pull one with <code>ollama pull &lt;name&gt;</code> or set up a second
              provider.
            </p>
          )}
        </div>
      )}
    </div>
  )
}
