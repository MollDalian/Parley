import { useState } from 'react'
import type { ChatMessage } from '../lib/types'
import { Markdown } from './Markdown'
import { AlertIcon, CheckIcon, CopyIcon, RefreshIcon } from './icons'

function TypingDots() {
  return (
    <span className="typing" role="status" aria-label="The AI is replying">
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
      /* clipboard refused */
    }
  }

  return (
    <button type="button" className="ghost-btn" onClick={() => void copy()} title="Copy answer">
      {copied ? <CheckIcon size={13} /> : <CopyIcon size={13} />}
      <span>{copied ? 'Copied' : 'Copy'}</span>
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
  const showModel = !isUser && Boolean(message.model)
  const hasHead = message.stopped === true || Boolean(message.error) || showModel

  return (
    <article className={`msg${isUser ? ' msg--user' : ' msg--assistant'}`}>
      <div className="msg__body">
        <span className="sr-only">{isUser ? 'You' : 'AI'}</span>
        {hasHead && (
          <div className="msg__head">
            {message.stopped && <span className="chip">Stopped</span>}
            {!isUser && message.model && (
              <span className="chip chip--model" title={`Model: ${message.model}`}>
                {message.model}
              </span>
            )}
            {message.error && (
              <span className="chip chip--error">
                <AlertIcon size={11} /> Error
              </span>
            )}
          </div>
        )}

        {message.error ? (
          <div className="error-box" role="alert">
            <p>{message.error}</p>
            <button type="button" className="ghost-btn" onClick={() => onRetry(message.id)}>
              <RefreshIcon size={13} />
              <span>Try again</span>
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
            <span className="msg__sources-label">Sources</span>
            {message.sources.map((source) => (
              <span
                key={`${source.document}-${source.position}`}
                className="chip chip--source"
                title={source.snippet}
              >
                {source.document} #{source.position}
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
                title="Regenerate"
              >
                <RefreshIcon size={13} />
                <span>Regenerate</span>
              </button>
            )}
          </div>
        )}
      </div>
    </article>
  )
}
