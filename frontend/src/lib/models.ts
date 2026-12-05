/**
 * Picks the model that best matches what the user had already chosen.
 *
 * Ollama returns names with a tag ("llama3.2:latest"), while the configuration
 * often has none ("llama3.2"). So compare without the tag as well.
 */
import type { ProviderInfo } from './types.ts'

/** Which provider serves this model? Needed to resume a conversation. */
export function providerForModel(providers: ProviderInfo[], model: string): string | null {
  const found = providers.find((provider) => provider.models.includes(model))
  return found ? found.name : null
}

export function pickModel(models: string[], current: string, fallback: string): string {
  const list = models.filter((name) => name.length > 0)
  if (list.length === 0) {
    return current || fallback
  }

  if (current && list.includes(current)) {
    return current
  }

  const currentBase = current.split(':')[0]
  if (currentBase) {
    const sameBase = list.find((name) => name.split(':')[0] === currentBase)
    if (sameBase) {
      return sameBase
    }
  }

  const fallbackBase = fallback.split(':')[0]
  const match =
    list.find((name) => name === fallback) ??
    list.find((name) => name.split(':')[0] === fallbackBase)

  return match ?? list[0]
}
