import type { Palette, Style, Theme } from '../lib/types'
import { LogoMark } from './Logo'

interface ThemePreviewProps {
  style: Style
  palette: Palette
  theme: Theme
}

/**
 * Miniature of the app. The data attributes give it its own set of theme tokens,
 * so it can show a combination that is not active. Everything is sized in em:
 * the font size of the surrounding element sets the scale.
 */
export function ThemePreview({ style, palette, theme }: ThemePreviewProps) {
  return (
    <span
      className="preview"
      data-style={style}
      data-palette={palette}
      data-theme={theme}
      aria-hidden="true"
    >
      <span className="preview__sidebar">
        <span className="preview__brand">
          <LogoMark className="preview__mark" />
          Parley
        </span>
        <span className="preview__new">+ New chat</span>
        <span className="preview__item preview__item--active">WebSockets</span>
        <span className="preview__item">Coffee bar names</span>
        <span className="preview__item">Error message</span>
      </span>

      <span className="preview__main">
        <span className="preview__topbar">WebSockets</span>
        <span className="preview__chat">
          <span className="preview__question">When do I pick WebSockets?</span>
          <span className="preview__heading">Rules of thumb</span>
          <span className="preview__answer">
            Decide by who needs to talk. If only the server sends updates, SSE is the simpler
            choice.
          </span>
          <span className="preview__code">
            <span className="hljs-keyword">const</span> source ={' '}
            <span className="hljs-keyword">new</span> EventSource(
            <span className="hljs-string">'/api'</span>)
          </span>
        </span>
        <span className="preview__composer">
          <span className="preview__placeholder">Ask a question…</span>
          <span className="preview__send">{style === 'line' ? 'Send' : '↑'}</span>
        </span>
      </span>
    </span>
  )
}
