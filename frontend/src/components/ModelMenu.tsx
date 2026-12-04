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
 * Modelkeuze als popover, zoals in de Claude-app: een compacte trigger onder
 * het invoerveld en een menu dat naar boven opent.
 */
export function ModelMenu({ providers, provider, model, onModelChange }: ModelMenuProps) {
  const [open, setOpen] = useState(false)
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
      ...(menuRef.current?.querySelectorAll<HTMLButtonElement>('[role="menuitemradio"]') ?? []),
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

  if (opties.length === 0) return null

  return (
    <div className="model-menu-wrap" ref={wikkelRef}>
      <button
        ref={triggerRef}
        type="button"
        className={`model-trigger${open ? ' is-open' : ''}`}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((huidig) => !huidig)}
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
          {providers.map((item) => {
            if (item.models.length === 0) return null
            return (
              <div key={item.name} className="model-menu__groep">
                <span className="model-menu__kop">
                  {item.label}
                  {item.reachable ? '' : ' (offline)'}
                </span>
                {item.models.map((naam) => {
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
              Meer modellen? Haal er een op met <code>ollama pull &lt;naam&gt;</code> of stel een
              tweede provider in.
            </p>
          )}
        </div>
      )}
    </div>
  )
}
