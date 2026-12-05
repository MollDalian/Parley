import { useEffect, useRef, useState } from 'react'
import { PALETTES, STYLES } from '../lib/styles'
import type { Palette, Style } from '../lib/types'

interface ViewMenuProps {
  style: Style
  palette: Palette
  onStyle: (style: Style) => void
  onPalette: (palette: Palette) => void
}

/** Top bar button with the choices for style (shape and type) and colour palette. */
export function ViewMenu({ style, palette, onStyle, onPalette }: ViewMenuProps) {
  const [open, setOpen] = useState(false)
  const wrapRef = useRef<HTMLDivElement>(null)
  const buttonRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (!open) return

    function outside(event: PointerEvent) {
      if (!wrapRef.current?.contains(event.target as Node)) setOpen(false)
    }

    function onEscape(event: KeyboardEvent) {
      if (event.key !== 'Escape') return
      setOpen(false)
      buttonRef.current?.focus()
    }

    document.addEventListener('pointerdown', outside)
    document.addEventListener('keydown', onEscape)
    return () => {
      document.removeEventListener('pointerdown', outside)
      document.removeEventListener('keydown', onEscape)
    }
  }, [open])

  return (
    <div className="view-menu" ref={wrapRef}>
      <button
        ref={buttonRef}
        type="button"
        className="view-menu__button"
        aria-expanded={open}
        onClick={() => setOpen((current) => !current)}
      >
        Weergave
      </button>

      {open && (
        <div className="view-menu__panel">
          <label>
            <span>Stijl</span>
            <select value={style} onChange={(event) => onStyle(event.target.value as Style)}>
              {STYLES.map((option) => (
                <option key={option.id} value={option.id}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>
          <label>
            <span>Kleur</span>
            <select value={palette} onChange={(event) => onPalette(event.target.value as Palette)}>
              {PALETTES.map((option) => (
                <option key={option.id} value={option.id}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>
        </div>
      )}
    </div>
  )
}
