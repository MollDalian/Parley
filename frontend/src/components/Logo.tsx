/** The mark: two messages going back and forth. */
export function LogoMark({ size, className }: { size?: number; className: string }) {
  return (
    <svg
      className={className}
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      stroke="currentColor"
      strokeWidth={6}
      aria-hidden="true"
      focusable="false"
    >
      <rect x="6" y="12" width="38" height="16" rx="8" fill="currentColor" stroke="none" />
      <rect x="20" y="36" width="38" height="16" rx="8" />
    </svg>
  )
}

/** Parley logo: the mark with the stacked name beside it. */
export function Logo({ size = 30 }: { size?: number }) {
  return (
    <span className="logo" role="img" aria-label="Parley">
      <LogoMark size={size} className="logo__mark" />
      <span className="logo__word" aria-hidden="true">
        <span>PAR</span>
        <span className="logo__accent">LEY</span>
      </span>
    </span>
  )
}
