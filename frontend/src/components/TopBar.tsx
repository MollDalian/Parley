import type { HealthInfo, Palette, ProviderInfo, Style, Theme } from '../lib/types'
import { MenuIcon, MoonIcon, PanelIcon, PlusIcon, SunIcon } from './icons'
import { ViewDialog } from './ViewDialog'

type Status = {
  tone: 'ok' | 'warn' | 'off' | 'idle'
  label: string
  title?: string
}

function actieveProvider(health: HealthInfo | null, provider: string): ProviderInfo | undefined {
  return health?.providers?.find((item) => item.name === provider)
}

function statusOf(health: HealthInfo | null, healthError: string | null, provider: string): Status {
  if (healthError) {
    return { tone: 'off', label: 'Backend offline', title: healthError }
  }
  if (!health) {
    return { tone: 'idle', label: 'Verbinden…' }
  }

  const active = actieveProvider(health, provider)
  if (active) {
    if (!active.reachable) {
      return {
        tone: 'off',
        label: `${active.label} offline`,
        title: active.detail ?? undefined,
      }
    }
    if (active.detail) {
      return { tone: 'warn', label: 'Model ontbreekt', title: active.detail }
    }
    return { tone: 'ok', label: 'Verbonden', title: `${active.label}: ${active.default_model}` }
  }

  if (!health.ollama_reachable) {
    return { tone: 'off', label: 'Ollama offline', title: health.detail }
  }
  if (!health.model_available) {
    return { tone: 'warn', label: 'Model ontbreekt', title: health.detail }
  }
  return { tone: 'ok', label: 'Verbonden', title: health.model }
}

interface TopBarProps {
  health: HealthInfo | null
  healthError: string | null
  provider: string
  theme: Theme
  style: Style
  title: string
  onStyle: (style: Style) => void
  palette: Palette
  onPalette: (palette: Palette) => void
  onExpand: () => void
  onToggleTheme: () => void
  onTheme: (theme: Theme) => void
  onNewChat: () => void
  onToggleSidebar: () => void
  hasMessages: boolean
}

export function TopBar({
  health,
  healthError,
  provider,
  theme,
  style,
  title,
  onStyle,
  palette,
  onPalette,
  onExpand,
  onToggleTheme,
  onTheme,
  onNewChat,
  onToggleSidebar,
  hasMessages,
}: TopBarProps) {
  const status = statusOf(health, healthError, provider)

  return (
    <header className="topbar">
      <div className="topbar__inner">
        <button
          type="button"
          className="icon-btn topbar__menu"
          onClick={onToggleSidebar}
          title="Gesprekken"
          aria-label="Gesprekken openen"
        >
          <MenuIcon size={17} />
        </button>

        <button
          type="button"
          className="icon-btn topbar__expand"
          onClick={onExpand}
          title="Zijbalk uitklappen"
          aria-label="Zijbalk uitklappen"
        >
          <PanelIcon size={17} />
        </button>

        <span className="topbar__title" title={title}>
          {title}
        </span>

        <div className="topbar__status">
          <span className={`status status--${status.tone}`} title={status.title}>
            <span className="status__dot" aria-hidden="true" />
            <span className="status__label">{status.label}</span>
          </span>
        </div>

        <div className="topbar__actions">
          <ViewDialog
            style={style}
            palette={palette}
            theme={theme}
            onStyle={onStyle}
            onPalette={onPalette}
            onTheme={onTheme}
          />
          <button
            type="button"
            className="icon-btn topbar__new"
            onClick={onNewChat}
            disabled={!hasMessages}
            title="Nieuw gesprek"
            aria-label="Nieuw gesprek"
          >
            <PlusIcon size={17} />
          </button>
          <button
            type="button"
            className="icon-btn"
            onClick={onToggleTheme}
            title={theme === 'dark' ? 'Schakel naar licht thema' : 'Schakel naar donker thema'}
            aria-label={theme === 'dark' ? 'Schakel naar licht thema' : 'Schakel naar donker thema'}
          >
            {theme === 'dark' ? <SunIcon size={17} /> : <MoonIcon size={17} />}
          </button>
        </div>
      </div>
    </header>
  )
}
