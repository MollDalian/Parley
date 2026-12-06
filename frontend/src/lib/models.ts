/**
 * Picks the model that best matches what the user had already chosen.
 *
 * Ollama returns names with a tag ("llama3.2:latest"), while the configuration
 * often has none ("llama3.2"). So compare without the tag as well.
 */
import type { ChatMessage, ProviderInfo } from './types.ts'

/** Which provider serves this model? Needed to resume a conversation. */
export function providerForModel(providers: ProviderInfo[], model: string): string | null {
  const found = providers.find((provider) => provider.models.includes(model))
  return found ? found.name : null
}

/**
 * The provider for a conversation that has none stored. Two providers can offer a
 * model with the same name, so the one that actually answered wins.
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
 * It never moves the user to another cloud provider: that would send messages
 * to a vendor they did not choose.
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
  const local = providers.filter((item) => !item.cloud)
  const target = active && usable(active) ? active : (local.find(usable) ?? local.at(0))
  if (!target) return null

  // A model name means nothing to another provider that has no list to match it.
  const current = target.name !== provider && target.models.length === 0 ? '' : model
  const chosen = pickModel(target.models, current, target.default_model)
  if (target.name === provider && chosen === model) return null
  return { provider: target.name, model: chosen }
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
