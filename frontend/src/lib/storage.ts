import { PALETTES, STYLES } from './styles.ts'
import type { Palette, Style, Theme } from './types'

const THEME_KEY = 'chatai.theme'
const LAST_KEY = 'chatai.last-conversation'
const STYLE_KEY = 'chatai.style'
const PALETTE_KEY = 'chatai.palette'
const SIDEBAR_KEY = 'chatai.sidebar'
const SIDEBAR_WIDTH_KEY = 'chatai.sidebar-width'
const MODEL_KEY = 'chatai.model'

export const SIDEBAR_WIDTH = { min: 220, default: 264, max: 480 } as const

export function clampSidebarWidth(width: number): number {
  return Math.round(Math.min(SIDEBAR_WIDTH.max, Math.max(SIDEBAR_WIDTH.min, width)))
}

export function loadTheme(): Theme | null {
  try {
    const value = localStorage.getItem(THEME_KEY)
    return value === 'light' || value === 'dark' ? value : null
  } catch {
    return null
  }
}

export function saveTheme(theme: Theme): void {
  try {
    localStorage.setItem(THEME_KEY, theme)
  } catch {
    /* storage blocked */
  }
}

/** Reads a stored choice; anything that is not a known option counts as absent. */
function loadChoice<T extends string>(key: string, options: readonly { id: T }[]): T | null {
  try {
    const value = localStorage.getItem(key)
    return options.find((option) => option.id === value)?.id ?? null
  } catch {
    return null
  }
}

function store(key: string, value: string): void {
  try {
    localStorage.setItem(key, value)
  } catch {
    /* storage blocked */
  }
}

export function loadStyle(): Style | null {
  return loadChoice(STYLE_KEY, STYLES)
}

export function saveStyle(style: Style): void {
  store(STYLE_KEY, style)
}

export function loadPalette(): Palette | null {
  return loadChoice(PALETTE_KEY, PALETTES)
}

export function savePalette(palette: Palette): void {
  store(PALETTE_KEY, palette)
}

export function loadSidebarCollapsed(): boolean {
  try {
    return localStorage.getItem(SIDEBAR_KEY) === 'collapsed'
  } catch {
    return false
  }
}

export function saveSidebarCollapsed(collapsed: boolean): void {
  store(SIDEBAR_KEY, collapsed ? 'collapsed' : 'open')
}

export function loadSidebarWidth(): number {
  try {
    const value = Number.parseInt(localStorage.getItem(SIDEBAR_WIDTH_KEY) ?? '', 10)
    return Number.isNaN(value) ? SIDEBAR_WIDTH.default : clampSidebarWidth(value)
  } catch {
    return SIDEBAR_WIDTH.default
  }
}

export function saveSidebarWidth(width: number): void {
  store(SIDEBAR_WIDTH_KEY, String(width))
}

export interface ModelChoice {
  provider: string
  model: string
}

export function loadModelChoice(): ModelChoice | null {
  try {
    const value = JSON.parse(
      localStorage.getItem(MODEL_KEY) ?? 'null',
    ) as Partial<ModelChoice> | null
    return typeof value?.provider === 'string' && typeof value.model === 'string'
      ? { provider: value.provider, model: value.model }
      : null
  } catch {
    return null
  }
}

export function saveModelChoice(choice: ModelChoice): void {
  store(MODEL_KEY, JSON.stringify(choice))
}

export function loadLastConversation(): string | null {
  try {
    return localStorage.getItem(LAST_KEY)
  } catch {
    return null
  }
}

export function saveLastConversation(id: string | null): void {
  try {
    if (id) localStorage.setItem(LAST_KEY, id)
    else localStorage.removeItem(LAST_KEY)
  } catch {
    /* storage blocked */
  }
}
