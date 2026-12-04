/**
 * Picks the model that best matches what the user had already chosen.
 *
 * Ollama returns names with a tag ("llama3.2:latest"), while the configuration
 * vaak zonder tag staat ("llama3.2"). Vergelijk daarom ook zonder tag.
 */
import type { ProviderInfo } from './types.ts'

/** Which provider serves this model? Needed to resume a conversation. */
export function providerForModel(providers: ProviderInfo[], model: string): string | null {
  const gevonden = providers.find((provider) => provider.models.includes(model))
  return gevonden ? gevonden.name : null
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
