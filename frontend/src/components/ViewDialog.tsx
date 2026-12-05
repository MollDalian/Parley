import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { PALETTES, STYLES } from '../lib/styles'
import type { Palette, Style, Theme } from '../lib/types'
import { CloseIcon } from './icons'
import { ThemePreview } from './ThemePreview'

interface ViewDialogProps {
  style: Style
  palette: Palette
  theme: Theme
  onStyle: (style: Style) => void
  onPalette: (palette: Palette) => void
  onTheme: (theme: Theme) => void
}

const THEMES: readonly { id: Theme; label: string }[] = [
  { id: 'light', label: 'Licht' },
  { id: 'dark', label: 'Donker' },
]

interface ChoiceProps {
  name: string
  label: string
  checked: boolean
  onChoose: () => void
  children?: ReactNode
}

function Choice({ name, label, checked, onChoose, children }: ChoiceProps) {
  return (
    <label className="choice">
      <input type="radio" name={name} checked={checked} onChange={onChoose} />
      <span className="choice__card">
        {children}
        <span className="choice__label">{label}</span>
      </span>
    </label>
  )
}

/** Top bar button that opens a dialog to pick style, colours and light or dark. */
export function ViewDialog({
  style,
  palette,
  theme,
  onStyle,
  onPalette,
  onTheme,
}: ViewDialogProps) {
  const [open, setOpen] = useState(false)
  const dialogRef = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    // showModal gives the backdrop, the focus trap and closing with Escape.
    if (open) dialogRef.current?.showModal()
  }, [open])

  return (
    <>
      <button
        type="button"
        className="view-button"
        aria-haspopup="dialog"
        onClick={() => setOpen(true)}
      >
        Weergave
      </button>

      {open && (
        <dialog
          ref={dialogRef}
          className="view-dialog"
          aria-labelledby="view-dialog-title"
          onClose={() => setOpen(false)}
          onClick={(event) => {
            // Only a click on the backdrop has the dialog itself as target.
            if (event.target === event.currentTarget) event.currentTarget.close()
          }}
        >
          <div className="view-dialog__inner">
            <header className="view-dialog__head">
              <h2 id="view-dialog-title">Weergave</h2>
              <button
                type="button"
                className="icon-btn"
                onClick={() => dialogRef.current?.close()}
                aria-label="Sluiten"
                title="Sluiten"
              >
                <CloseIcon size={17} />
              </button>
            </header>

            <div className="view-dialog__body">
              <div className="view-dialog__large">
                <ThemePreview style={style} palette={palette} theme={theme} />
              </div>

              <fieldset className="view-dialog__group view-dialog__group--themes">
                <legend>Licht of donker</legend>
                {THEMES.map((option) => (
                  <Choice
                    key={option.id}
                    name="theme"
                    label={option.label}
                    checked={theme === option.id}
                    onChoose={() => onTheme(option.id)}
                  />
                ))}
              </fieldset>

              <fieldset className="view-dialog__group">
                <legend>Stijl</legend>
                {STYLES.map((option) => (
                  <Choice
                    key={option.id}
                    name="style"
                    label={option.label}
                    checked={style === option.id}
                    onChoose={() => onStyle(option.id)}
                  >
                    <ThemePreview style={option.id} palette={palette} theme={theme} />
                  </Choice>
                ))}
              </fieldset>

              <fieldset className="view-dialog__group">
                <legend>Kleur</legend>
                {PALETTES.map((option) => (
                  <Choice
                    key={option.id}
                    name="palette"
                    label={option.label}
                    checked={palette === option.id}
                    onChoose={() => onPalette(option.id)}
                  >
                    <ThemePreview style={style} palette={option.id} theme={theme} />
                  </Choice>
                ))}
              </fieldset>
            </div>

            <footer className="view-dialog__foot">
              <span>Je keuze wordt meteen toegepast en onthouden.</span>
              <button
                type="button"
                className="view-dialog__done"
                onClick={() => dialogRef.current?.close()}
              >
                Klaar
              </button>
            </footer>
          </div>
        </dialog>
      )}
    </>
  )
}
