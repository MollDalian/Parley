import type { HealthInfo, ProviderInfo, Theme } from '../lib/types'
import { MenuIcon, MoonIcon, PlusIcon, SparkIcon, SunIcon } from './icons'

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

  const actief = actieveProvider(health, provider)
  if (actief) {
    if (!actief.reachable) {
      return {
        tone: 'off',
        label: `${actief.label} offline`,
        title: actief.detail ?? undefined,
      }
    }
    if (actief.detail) {
      return { tone: 'warn', label: 'Model ontbreekt', title: actief.detail }
    }
    return { tone: 'ok', label: 'Verbonden', title: `${actief.label}: ${actief.default_model}` }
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
  model: string
  onModelChange: (provider: string, model: string) => void
  theme: Theme
  onToggleTheme: () => void
  onNewChat: () => void
  onToggleSidebar: () => void
  hasMessages: boolean
}

export function TopBar({
  health,
  healthError,
  provider,
  model,
  onModelChange,
  theme,
  onToggleTheme,
  onNewChat,
  onToggleSidebar,
  hasMessages,
}: TopBarProps) {
  const status = statusOf(health, healthError, provider)
  const providers = health?.providers ?? []
  const opties = providers.flatMap((item) => item.models.map((naam) => ({ item, naam })))
  const waarde = `${provider}::${model}`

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

          {opties.length === 1 && (
            <span className="model-pill" title={`Provider: ${opties[0].item.label}`}>
              {opties[0].naam}
            </span>
          )}

          {opties.length > 1 && (
            <label className="model-picker">
              <span className="sr-only">Model</span>
              <select
                value={waarde}
                onChange={(event) => {
                  const [gekozenProvider, ...rest] = event.target.value.split('::')
                  onModelChange(gekozenProvider, rest.join('::'))
                }}
              >
                {providers.map((item) => (
                  <optgroup
                    key={item.name}
                    label={item.reachable ? item.label : `${item.label} (offline)`}
                  >
                    {item.models.map((naam) => (
                      <option key={`${item.name}::${naam}`} value={`${item.name}::${naam}`}>
                        {naam}
                      </option>
                    ))}
                  </optgroup>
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
