/**
 * Kiest het model dat het beste past bij wat de gebruiker al had gekozen.
 *
 * Ollama levert namen met een tag ("llama3.2:latest"), terwijl de configuratie
 * vaak zonder tag staat ("llama3.2"). Vergelijk daarom ook zonder tag.
 */
import type { ProviderInfo } from './types.ts'

/** Welke provider levert dit model? Nodig om een gesprek te hervatten. */
export function providerVoorModel(providers: ProviderInfo[], model: string): string | null {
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
