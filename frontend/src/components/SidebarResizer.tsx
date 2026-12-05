import { clampSidebarWidth, SIDEBAR_WIDTH } from '../lib/storage'

interface SidebarResizerProps {
  width: number
  onChange: (width: number) => void
}

const STEP = 16

/** Drag, use the arrow keys, or double-click to go back to the default width. */
export function SidebarResizer({ width, onChange }: SidebarResizerProps) {
  return (
    <div
      className="sidebar__resizer"
      role="separator"
      aria-orientation="vertical"
      aria-label="Breedte van de zijbalk"
      aria-valuenow={width}
      aria-valuemin={SIDEBAR_WIDTH.min}
      aria-valuemax={SIDEBAR_WIDTH.max}
      tabIndex={0}
      title="Sleep om de breedte te wijzigen, dubbelklik om te herstellen"
      onPointerDown={(event) => {
        if (event.button !== 0) return
        // No text selection while dragging.
        event.preventDefault()
        event.currentTarget.setPointerCapture(event.pointerId)
      }}
      onPointerMove={(event) => {
        // The sidebar starts at the left edge, so the pointer position is the width.
        if (event.currentTarget.hasPointerCapture(event.pointerId)) {
          onChange(clampSidebarWidth(event.clientX))
        }
      }}
      onDoubleClick={() => onChange(SIDEBAR_WIDTH.default)}
      onKeyDown={(event) => {
        const step = event.key === 'ArrowLeft' ? -STEP : event.key === 'ArrowRight' ? STEP : 0
        if (!step) return
        event.preventDefault()
        onChange(clampSidebarWidth(width + step))
      }}
    />
  )
}
