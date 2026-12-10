// Posing by dragging (posing.ts, step 1.3 B): how far a drag turns a part about its pivot, or slides it, on the
// picture (y down, a turn clockwise positive), and what the Studio says after it.
import { describe, expect, it } from "vitest";
import { dragSlide, dragTurn, isDrag, poseNote } from "./posing";

describe("dragTurn", () => {
  it("measures the turn about the pivot, clockwise positive", () => {
    expect(dragTurn([0, 0], [-100, 0], [0, -100])).toBeCloseTo(90);     // a part pointing left, tip lifted
    expect(dragTurn([0, 0], [100, 0], [0, -100])).toBeCloseTo(-90);     // pointing right, tip lifted
  });

  it("never jumps when the drag passes behind the pivot", () => {
    const v = dragTurn([0, 0], [-100, 5], [-100, -5]);                  // just below-left to just above-left
    expect(Math.abs(v)).toBeLessThan(10);
  });

  it("is 0 for a press without a move", () => {
    expect(dragTurn([0, 0], [-100, 0], [-100, 0])).toBe(0);
    expect(dragTurn([5, 5], [5, 5], [40, 40])).toBe(0);                 // a press on the pivot itself: no angle
  });
});

describe("dragSlide", () => {
  it("is the pointer's move, right and down", () => {
    expect(dragSlide([10, 10], [13, 6])).toEqual([3, -4]);
  });
});

describe("poseNote", () => {
  it("says which side was set", () => {
    expect(poseNote("arm_l", "up", false)).toBe("arm_l: up set. Drag again for down.");
    expect(poseNote("arm_l", "down", false)).toBe("arm_l: down set.");
    expect(poseNote("arm_l", "up", true)).toBe("arm_l: up set.");
  });
});

describe("isDrag (review)", () => {
  it("takes a press with a shake under 4 screen pixels as a click", () => {
    expect(isDrag([100, 100], [102, 101])).toBe(false);
    expect(isDrag([100, 100], [100, 105])).toBe(true);
  });
});
