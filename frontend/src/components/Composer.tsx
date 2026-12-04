import { useEffect } from 'react'
import type { KeyboardEvent, RefObject } from 'react'
import type { ProviderInfo } from '../lib/types'
import { ModelMenu } from './ModelMenu'
import { SendIcon, StopIcon } from './icons'

interface ComposerProps {
  value: string
  onChange: (value: string) => void
  onSubmit: () => void
  onStop: () => void
  streaming: boolean
  maxChars: number
  textareaRef: RefObject<HTMLTextAreaElement | null>
  providers: ProviderInfo[]
  provider: string
  model: string
  onModelChange: (provider: string, model: string) => void
}

export function Composer({
  value,
  onChange,
  onSubmit,
  onStop,
  streaming,
  maxChars,
  textareaRef,
  providers,
  provider,
  model,
  onModelChange,
}: ComposerProps) {
  // Tekstveld groeit mee met de inhoud, tot een maximum.
  useEffect(() => {
    const element = textareaRef.current
    if (!element) return
    element.style.height = 'auto'
    element.style.height = `${Math.min(element.scrollHeight, 220)}px`
  }, [value, textareaRef])

  const tooLong = value.length > maxChars
  const showCounter = value.length > maxChars * 0.8

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key !== 'Enter' || event.shiftKey || event.nativeEvent.isComposing) return
    event.preventDefault()
    if (!streaming && !tooLong) onSubmit()
  }

  return (
    <div className="composer">
      <form
        className={`composer__box${tooLong ? ' composer__box--invalid' : ''}`}
        onSubmit={(event) => {
          event.preventDefault()
          if (!streaming && !tooLong) onSubmit()
        }}
      >
        <label className="sr-only" htmlFor="prompt">
          Bericht
        </label>
        <textarea
          id="prompt"
          ref={textareaRef}
          rows={1}
          value={value}
          placeholder="Stel een vraag…"
          spellCheck
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={handleKeyDown}
        />
        {streaming ? (
          <button
            type="button"
            className="send send--stop"
            onClick={onStop}
            title="Stop met genereren"
            aria-label="Stop met genereren"
          >
            <StopIcon size={14} />
          </button>
        ) : (
          <button
            type="submit"
            className="send"
            disabled={value.trim().length === 0 || tooLong}
            title="Verstuur (Enter)"
            aria-label="Verstuur bericht"
          >
            <SendIcon size={16} />
          </button>
        )}
      </form>

      <div className="composer__meta">
        <ModelMenu
          providers={providers}
          provider={provider}
          model={model}
          onModelChange={onModelChange}
        />
        <span className="composer__hint">
          Enter om te sturen · Shift+Enter voor een nieuwe regel
        </span>
        {showCounter && (
          <span className={`composer__count${tooLong ? ' is-over' : ''}`}>
            {value.length}/{maxChars}
          </span>
        )}
      </div>
    </div>
  )
}
