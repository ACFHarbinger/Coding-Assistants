/**
 * Safety gate for the one 3D collaboration view (#387).
 * Later 3D scenes reuse this instead of copying the loop rules.
 */

/** Cap the drawing-buffer ratio at 1 so WebKitGTK is not asked for a retina buffer. */
export function cappedPixelRatio(devicePixelRatio: number | undefined): number {
  const ratio = typeof devicePixelRatio === "number" && Number.isFinite(devicePixelRatio) && devicePixelRatio > 0
    ? devicePixelRatio
    : 1;
  return Math.min(ratio, 1);
}

/**
 * The orbit loop is allowed only while the toggle is on, the view is on screen
 * (and the document is visible), and the user has not requested reduced motion.
 */
export function orbitLoopAllowed(input: { orbit: boolean; visible: boolean; reducedMotion: boolean }): boolean {
  return input.orbit && input.visible && !input.reducedMotion;
}
