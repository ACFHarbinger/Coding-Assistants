import { describe, expect, it } from "vitest";
import { cappedPixelRatio, orbitLoopAllowed } from "./orbitPolicy";

describe("3D orbit policy (#387)", () => {
  it("caps the pixel ratio at 1", () => {
    expect(cappedPixelRatio(2)).toBe(1);
    expect(cappedPixelRatio(3.5)).toBe(1);
    expect(cappedPixelRatio(0.75)).toBe(0.75);
    expect(cappedPixelRatio(undefined)).toBe(1);
    expect(cappedPixelRatio(Number.NaN)).toBe(1);
  });

  it("runs the orbit loop only while the toggle is on, the view is visible, and motion is allowed", () => {
    expect(orbitLoopAllowed({ orbit: false, visible: true, reducedMotion: false })).toBe(false);
    expect(orbitLoopAllowed({ orbit: true, visible: false, reducedMotion: false })).toBe(false);
    expect(orbitLoopAllowed({ orbit: true, visible: true, reducedMotion: true })).toBe(false);
    expect(orbitLoopAllowed({ orbit: true, visible: true, reducedMotion: false })).toBe(true);
  });
});
