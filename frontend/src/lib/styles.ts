import type { Palette, Style } from './types'

/** Available styles; the first is the default. Colours and shapes live in styles.css. */
export const STYLES: readonly { id: Style; label: string }[] = [
  { id: 'line', label: 'Line' },
  { id: 'salon', label: 'Salon' },
  { id: 'deepsea', label: 'Deep sea' },
]

/** Colour palettes, independent of the style; 'style' keeps the colours of the style itself. */
export const PALETTES: readonly { id: Palette; label: string }[] = [
  { id: 'style', label: 'Style default' },
  { id: 'ink', label: 'Ink and paper' },
  { id: 'marine', label: 'Navy and ivory' },
  { id: 'forest', label: 'Forest green and cream' },
  { id: 'bordeaux', label: 'Burgundy and sand' },
  { id: 'petrol', label: 'Teal and mist' },
  { id: 'ochre', label: 'Ochre and charcoal' },
]
