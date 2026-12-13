// The Rigs section's kept state without a window: what the Preview keeps when another rig opens.
import { describe, expect, it } from "vitest";

import { lookForAnotherRig, type PreviewLook } from "./rigstate";

describe("the Preview's settings for another rig", () => {
  // 0.9.11 M1: the animation chosen carried over to the next rig that had one of that name
  it("goes back to Edit and the new rig's own animation, keeping the clock, speed, force, quality and bones", () => {
    const look: PreviewLook = { view: "preview", anim: "thrust", tier: "medium", period: 1.2, speed: 150, force: 80, bones: false };
    expect(lookForAnotherRig(look)).toEqual({ view: "edit", anim: null, tier: "medium", period: 1.2, speed: 150, force: 80,
                                              bones: false });
  });
});
