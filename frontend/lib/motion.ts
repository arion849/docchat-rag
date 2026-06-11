/**
 * Shared motion vocabulary — every animated component pulls its springs,
 * durations, and variants from here so the whole app moves with one accent.
 */

import type { Transition, Variants } from "motion/react";

/** Springs, loudest to softest. */
export const spring = {
  /** Pills, checkmarks, spine dots — quick and snappy. */
  pop: { type: "spring", stiffness: 520, damping: 30 } as Transition,
  /** Cards, bubbles, phase elements. */
  gentle: { type: "spring", stiffness: 260, damping: 28 } as Transition,
  /** Landing entrance — unhurried. */
  slow: { type: "spring", stiffness: 170, damping: 26 } as Transition,
};

/** Crossfades (phase swaps, backdrops). */
export const fade: Transition = { duration: 0.22, ease: "easeOut" };

export const fadeUp = {
  initial: { opacity: 0, y: 10 },
  animate: { opacity: 1, y: 0 },
};

export const popIn = {
  initial: { opacity: 0, scale: 0.5 },
  animate: { opacity: 1, scale: 1 },
};

/** Question bubble slides in from the right (the user's side). */
export const questionIn = {
  initial: { opacity: 0, x: 24 },
  animate: { opacity: 1, x: 0 },
};

/** Answer card slides in from the left (the document's side). */
export const answerIn = {
  initial: { opacity: 0, x: -24 },
  animate: { opacity: 1, x: 0 },
};

/** Landing: parent staggers, items rise in on the slow spring. */
export const landingContainer: Variants = {
  initial: {},
  animate: { transition: { staggerChildren: 0.07 } },
};

export const landingItem: Variants = {
  initial: { opacity: 0, y: 14 },
  animate: { opacity: 1, y: 0, transition: spring.slow },
};
