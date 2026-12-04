export type Role = 'user' | 'assistant'
export type Theme = 'light' | 'dark'

export interface ChatMessage {
  id: string
  role: Role
  content: string
  createdAt: number
  /** Foutmelding van de server; het bericht is dan geen geldig antwoord. */
  error?: string
  /** Gebruiker stopte de generatie halverwege. */
  stopped?: boolean
  /** Welk model dit antwoord gaf. */
  model?: string
  /** Documentfragmenten waarop het antwoord is gebaseerd. */
  sources?: Source[]
}

export interface ProviderInfo {
  name: string
  label: string
  reachable: boolean
  models: string[]
  default_model: string
  detail: string | null
}

export interface HealthInfo {
  status: string
  version?: string
  model: string
  base_url: string
  ollama_reachable: boolean
  model_available: boolean
  models: string[]
  providers?: ProviderInfo[]
  max_input_chars?: number
  max_messages?: number
  detail?: string
}

export interface Source {
  document: string
  position: number
  snippet: string
}

export interface DocumentInfo {
  id: string
  name: string
  size: number
  truncated: boolean
  created_at: string
}
