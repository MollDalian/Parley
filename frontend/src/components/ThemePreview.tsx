import type { Palette, Style, Theme } from '../lib/types'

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
          <span className="preview__mark" />
          Parley
        </span>
        <span className="preview__new">+ Nieuw gesprek</span>
        <span className="preview__item preview__item--active">WebSockets</span>
        <span className="preview__item">Koffiebar namen</span>
        <span className="preview__item">Foutmelding</span>
      </span>

      <span className="preview__main">
        <span className="preview__topbar">WebSockets</span>
        <span className="preview__chat">
          <span className="preview__question">Wanneer kies ik WebSockets?</span>
          <span className="preview__heading">Vuistregels</span>
          <span className="preview__answer">
            Kies op basis van wie er moet praten. Stuurt alleen de server updates, dan is SSE
            eenvoudiger.
          </span>
          <span className="preview__code">
            <span className="hljs-keyword">const</span> bron ={' '}
            <span className="hljs-keyword">new</span> EventSource(
            <span className="hljs-string">'/api'</span>)
          </span>
        </span>
        <span className="preview__composer">
          <span className="preview__placeholder">Stel een vraag…</span>
          <span className="preview__send">{style === 'line' ? 'Verstuur' : '↑'}</span>
        </span>
      </span>
    </span>
  )
}
