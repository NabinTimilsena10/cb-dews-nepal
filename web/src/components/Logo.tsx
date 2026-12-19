/** The CB-DEWS mark: a raindrop over a wave inside a shield. Same drawing as public/favicon.svg. */
export function Logo({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true" focusable="false">
      <path d="M16 2 4 6.5v8.2C4 22.3 9.1 28.2 16 30c6.9-1.8 12-7.7 12-15.3V6.5z" fill="#fff" />
      <path d="M16 7.5c-2.6 3.4-4.2 6-4.2 8a4.2 4.2 0 0 0 8.4 0c0-2-1.6-4.6-4.2-8z" fill="#0d47a1" />
      <path d="M7.5 21.5c2.1 0 2.1-1.5 4.2-1.5s2.1 1.5 4.3 1.5 2.1-1.5 4.3-1.5 2.1 1.5 4.2 1.5" fill="none" stroke="#ef6c00" strokeWidth="2" strokeLinecap="round" />
    </svg>
  )
}
