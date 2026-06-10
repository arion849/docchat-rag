/** Tiny shared SVG glyphs from the design system (no icon library needed). */

export function DocGlyph({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 28 28" aria-hidden="true">
      <path
        d="M5 3 H17 L23 9 V25 H5 Z"
        fill="#fff"
        stroke="#1c1a17"
        strokeWidth="1.8"
        strokeLinejoin="round"
      />
      <path d="M17 3 V9 H23 Z" fill="#1c1a17" opacity="0.9" />
    </svg>
  );
}

export function SendIcon({ size = 16 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 16 16" aria-hidden="true">
      <path
        d="M2.5 8 H13 M13 8 L8.5 3.5 M13 8 L8.5 12.5"
        stroke="currentColor"
        strokeWidth="1.8"
        fill="none"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function Dots() {
  return (
    <span className="dc-dots" aria-label="thinking">
      <i></i>
      <i></i>
      <i></i>
    </span>
  );
}
