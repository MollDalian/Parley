import { useEffect, useRef } from 'react'
import type { KeyboardEvent, RefObject } from 'react'
import type { ProviderInfo } from '../lib/types'
import { ModelMenu } from './ModelMenu'
import { PaperclipIcon, SendIcon, StopIcon } from './icons'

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
  onManageKeys: () => void
  /** Name of the cloud provider in use, or null for a local model. */
  cloudLabel: string | null
  documentCount: number
  documentsOn: boolean
  onToggleDocuments: () => void
  onUpload: (file: File) => void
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
  onManageKeys,
  cloudLabel,
  documentCount,
  documentsOn,
  onToggleDocuments,
  onUpload,
}: ComposerProps) {
  const fileRef = useRef<HTMLInputElement>(null)
  // The text field grows with the content, up to a maximum.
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
          Message
        </label>
        <textarea
          id="prompt"
          ref={textareaRef}
          rows={1}
          value={value}
          placeholder="Ask a question…"
          spellCheck
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={handleKeyDown}
        />
        <div className="composer__meta">
          <button
            type="button"
            className="icon-btn composer__attach"
            onClick={() => fileRef.current?.click()}
            title="Add document (.txt, .md or .pdf)"
            aria-label="Add document"
          >
            <PaperclipIcon size={15} />
          </button>
          <input
            ref={fileRef}
            type="file"
            accept=".txt,.md,.markdown,.pdf,text/plain,text/markdown,application/pdf"
            className="sr-only"
            onChange={(event) => {
              const file = event.target.files?.[0]
              if (file) onUpload(file)
              event.target.value = ''
            }}
          />
          <ModelMenu
            providers={providers}
            provider={provider}
            model={model}
            onModelChange={onModelChange}
            onManageKeys={onManageKeys}
          />
          {documentCount > 0 && (
            <button
              type="button"
              className={`composer__docs${documentsOn ? ' is-on' : ''}`}
              onClick={onToggleDocuments}
              aria-pressed={documentsOn}
              title={documentsOn ? 'Answers are based on your documents' : 'Documents are off'}
            >
              Documents ({documentCount})
            </button>
          )}
          <span className="composer__hint">
            {cloudLabel
              ? `Your messages${documentsOn ? ' and document excerpts' : ''} go to ${cloudLabel}`
              : 'Enter to send · Shift+Enter for a new line'}
          </span>
          {showCounter && (
            <span className={`composer__count${tooLong ? ' is-over' : ''}`}>
              {value.length}/{maxChars}
            </span>
          )}
          {streaming ? (
            <button
              type="button"
              className="send send--stop"
              onClick={onStop}
              title="Stop generating"
              aria-label="Stop generating"
            >
              <StopIcon size={14} />
            </button>
          ) : (
            <button
              type="submit"
              className="send"
              disabled={value.trim().length === 0 || tooLong}
              title="Send (Enter)"
              aria-label="Send message"
            >
              <span className="send__label">Send</span>
              <SendIcon size={16} />
            </button>
          )}
        </div>
      </form>
    </div>
  )
}
