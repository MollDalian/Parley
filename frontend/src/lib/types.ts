export type Role = 'user' | 'assistant'
export type Theme = 'light' | 'dark'
export type Style = 'line' | 'salon' | 'deepsea'
export type Palette = 'style' | 'ink' | 'marine' | 'forest' | 'bordeaux' | 'petrol' | 'ochre'

export interface ChatMessage {
  id: string
  role: Role
  content: string
  createdAt: number
  /** Error message from the server; the message is not a valid answer then. */
  error?: string
  /** The user stopped the generation halfway. */
  stopped?: boolean
  /** Which model produced this answer. */
  model?: string
  /** Which provider served that model. */
  provider?: string
  /** Document fragments the answer is based on. */
  sources?: Source[]
}

export interface ProviderInfo {
  name: string
  label: string
  reachable: boolean
  models: string[]
  default_model: string
  detail: string | null
  /** Runs on the user's own key; never selected without being asked. */
  cloud?: boolean
}

/** A vendor the user can add with their own API key. */
export interface CloudVendor {
  name: string
  label: string
  key_url: string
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
