import type { HealthInfo, Theme } from '../lib/types'
import { MenuIcon, MoonIcon, PlusIcon, SparkIcon, SunIcon } from './icons'

type Status = {
  tone: 'ok' | 'warn' | 'off' | 'idle'
  label: string
  title?: string
}

function statusOf(health: HealthInfo | null, healthError: string | null, model: string): Status {
  if (healthError) {
    return { tone: 'off', label: 'Backend offline', title: healthError }
  }
  if (!health) {
    return { tone: 'idle', label: 'Verbinden…' }
  }
  if (!health.ollama_reachable) {
    return {
      tone: 'off',
      label: 'Ollama offline',
      title: health.detail ?? `Geen verbinding met ${health.base_url}`,
    }
  }
  if (!health.model_available) {
    return {
      tone: 'warn',
      label: 'Model ontbreekt',
      title: health.detail ?? `Model '${model}' is niet gevonden`,
    }
  }
  return { tone: 'ok', label: 'Verbonden', title: `${model} via ${health.base_url}` }
}

interface TopBarProps {
  health: HealthInfo | null
  healthError: string | null
  model: string
  onModelChange: (model: string) => void
  theme: Theme
  onToggleTheme: () => void
  onNewChat: () => void
  onToggleSidebar: () => void
  hasMessages: boolean
}

export function TopBar({
  health,
  healthError,
  model,
  onModelChange,
  theme,
  onToggleTheme,
  onNewChat,
  onToggleSidebar,
  hasMessages,
}: TopBarProps) {
  const status = statusOf(health, healthError, model)
  const models = health?.models ?? []
  const showPicker = models.length > 1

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

        <div className="brand">
          <span className="brand__mark" aria-hidden="true">
            <SparkIcon size={15} />
          </span>
          <span className="brand__name">Chat AI</span>
        </div>

        <div className="topbar__status">
          <span className={`status status--${status.tone}`} title={status.title}>
            <span className="status__dot" aria-hidden="true" />
            <span className="status__label">{status.label}</span>
          </span>

          {showPicker && (
            <label className="model-picker">
              <span className="sr-only">Model</span>
              <select value={model} onChange={(event) => onModelChange(event.target.value)}>
                {models.map((name) => (
                  <option key={name} value={name}>
                    {name}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>

        <div className="topbar__actions">
          <button
            type="button"
            className="icon-btn"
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
