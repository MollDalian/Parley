/**
 * Picks the model that best matches what the user had already chosen.
 *
 * Ollama returns names with a tag ("llama3.2:latest"), while the configuration
 * vaak zonder tag staat ("llama3.2"). Vergelijk daarom ook zonder tag.
 */
import type { ChatMessage, ProviderInfo } from './types.ts'

/** Which provider serves this model? Needed to resume a conversation. */
export function providerForModel(providers: ProviderInfo[], model: string): string | null {
  const gevonden = providers.find((provider) => provider.models.includes(model))
  return gevonden ? gevonden.name : null
}

/**
 * The provider for a stored conversation. Two providers can offer a model with
 * the same name, so the one that actually answered wins.
 */
export function providerForConversation(
  messages: ChatMessage[],
  providers: ProviderInfo[],
  model: string,
): string | null {
  const answered = [...messages]
    .reverse()
    .find((message) => message.model === model && message.provider)
  return answered?.provider ?? providerForModel(providers, model)
}

/**
 * Which provider and model to select when the current choice is not on offer.
 * Returns null to keep the choice: it is valid, or the user has a key for this
 * provider and its model list is still loading or temporarily failing.
 */
export function nextSelection(
  providers: ProviderInfo[],
  provider: string,
  model: string,
  hasKey: boolean,
): { provider: string; model: string } | null {
  const active = providers.find((item) => item.name === provider)
  if (active?.models.includes(model)) return null
  if (hasKey && !active?.reachable) return null

  const usable = (item: ProviderInfo) => item.reachable && item.models.length > 0
  const target = active && usable(active) ? active : (providers.find(usable) ?? providers[0])
  if (!target) return null

  const chosen = pickModel(target.models, model, target.default_model)
  if (target.name === provider && chosen === model) return null
  return { provider: target.name, model: chosen }
}

export function pickModel(models: string[], current: string, fallback: string): string {
  const lijst = models.filter((naam) => naam.length > 0)
  if (lijst.length === 0) {
    return current || fallback
  }

  if (current && lijst.includes(current)) {
    return current
  }

  const huidigeBasis = current.split(':')[0]
  if (huidigeBasis) {
    const zelfdeBasis = lijst.find((naam) => naam.split(':')[0] === huidigeBasis)
    if (zelfdeBasis) {
      return zelfdeBasis
    }
  }

  const terugvalBasis = fallback.split(':')[0]
  const terugval =
    lijst.find((naam) => naam === fallback) ??
    lijst.find((naam) => naam.split(':')[0] === terugvalBasis)

  return terugval ?? lijst[0]
}
