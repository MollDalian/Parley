import type { Palette, Style } from './types'

/** Available styles; the first is the default. Colours and shapes live in styles.css. */
export const STYLES: readonly { id: Style; label: string }[] = [
  { id: 'line', label: 'Lijn' },
  { id: 'salon', label: 'Salon' },
  { id: 'deepsea', label: 'Diepzee' },
]

/** Colour palettes, independent of the style; 'style' keeps the colours of the style itself. */
export const PALETTES: readonly { id: Palette; label: string }[] = [
  { id: 'style', label: 'Van de stijl' },
  { id: 'ink', label: 'Inkt en papier' },
  { id: 'marine', label: 'Marine en ivoor' },
  { id: 'forest', label: 'Bosgroen en crème' },
  { id: 'bordeaux', label: 'Bordeaux en zand' },
  { id: 'petrol', label: 'Petrol en mist' },
  { id: 'ochre', label: 'Oker en antraciet' },
]
