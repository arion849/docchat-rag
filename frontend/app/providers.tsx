"use client";

/**
 * Client-side providers for the app. MotionConfig with reducedMotion="user"
 * disables transform/layout animations (keeping opacity fades) whenever the
 * OS prefers-reduced-motion setting is on.
 */

import { MotionConfig } from "motion/react";

export default function Providers({ children }: { children: React.ReactNode }) {
  return <MotionConfig reducedMotion="user">{children}</MotionConfig>;
}
