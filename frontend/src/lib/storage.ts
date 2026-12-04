import type { Theme } from './types'

const THEME_KEY = 'chatai.theme'
const LAATSTE_KEY = 'chatai.laatste-gesprek'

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
    /* opslag geblokkeerd */
  }
}

export function loadLastConversation(): string | null {
  try {
    return localStorage.getItem(LAATSTE_KEY)
  } catch {
    return null
  }
}

export function saveLastConversation(id: string | null): void {
  try {
    if (id) localStorage.setItem(LAATSTE_KEY, id)
    else localStorage.removeItem(LAATSTE_KEY)
  } catch {
    /* opslag geblokkeerd */
  }
}
