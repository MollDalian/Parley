import { useState } from 'react'
import type { ChatMessage } from '../lib/types'
import { Markdown } from './Markdown'
import { AlertIcon, CheckIcon, CopyIcon, RefreshIcon, SparkIcon } from './icons'

function TypingDots() {
  return (
    <span className="typing" role="status" aria-label="De AI is aan het antwoorden">
      <span />
      <span />
      <span />
    </span>
  )
}

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false)

  async function copy() {
    try {
      await navigator.clipboard.writeText(text)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1600)
    } catch {
      /* klembord geweigerd */
    }
  }

  return (
    <button type="button" className="ghost-btn" onClick={copy} title="Kopieer antwoord">
      {copied ? <CheckIcon size={13} /> : <CopyIcon size={13} />}
      <span>{copied ? 'Gekopieerd' : 'Kopiëren'}</span>
    </button>
  )
}

interface MessageItemProps {
  message: ChatMessage
  streaming: boolean
  onRetry: (id: string) => void
  onRegenerate?: (id: string) => void
}

export function MessageItem({ message, streaming, onRetry, onRegenerate }: MessageItemProps) {
  const isUser = message.role === 'user'

  return (
    <article className={`msg${isUser ? ' msg--user' : ' msg--assistant'}`}>
      <div className="msg__avatar" aria-hidden="true">
        {isUser ? 'J' : <SparkIcon size={14} />}
      </div>

      <div className="msg__body">
        <div className="msg__head">
          <span className="msg__author">{isUser ? 'Jij' : 'AI'}</span>
          {message.stopped && <span className="chip">Gestopt</span>}
          {!isUser && message.model && (
            <span className="chip chip--model" title={`Model: ${message.model}`}>
              {message.model}
            </span>
          )}
          {message.error && (
            <span className="chip chip--error">
              <AlertIcon size={11} /> Fout
            </span>
          )}
        </div>

        {message.error ? (
          <div className="error-box" role="alert">
            <p>{message.error}</p>
            <button type="button" className="ghost-btn" onClick={() => onRetry(message.id)}>
              <RefreshIcon size={13} />
              <span>Opnieuw proberen</span>
            </button>
          </div>
        ) : (
          <div className={`msg__content${streaming ? ' is-streaming' : ''}`}>
            {message.content ? (
              <Markdown content={message.content} />
            ) : streaming ? (
              <TypingDots />
            ) : null}
          </div>
        )}

        {!isUser && message.sources && message.sources.length > 0 && (
          <div className="msg__sources">
            <span className="msg__sources-label">Bronnen</span>
            {message.sources.map((bron) => (
              <span
                key={`${bron.document}-${bron.position}`}
                className="chip chip--source"
                title={bron.snippet}
              >
                {bron.document} #{bron.position}
              </span>
            ))}
          </div>
        )}

        {!isUser && !streaming && message.content.length > 0 && (
          <div className="msg__actions">
            <CopyButton text={message.content} />
            {onRegenerate && (
              <button
                type="button"
                className="ghost-btn"
                onClick={() => onRegenerate(message.id)}
                title="Opnieuw genereren"
              >
                <RefreshIcon size={13} />
                <span>Opnieuw genereren</span>
              </button>
            )}
          </div>
        )}
      </div>
    </article>
  )
}
