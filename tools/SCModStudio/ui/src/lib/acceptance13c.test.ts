// Step 1.3 C's acceptance, without a window: on the Testing rig (the rite's hero picture), a sleeve bone added under
// the left arm and the sleeve painted onto it owns the sleeve, leaves the chest as it was, and takes a Trail.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { addMove } from "./moves";
import { paintSize, paintStroke, startPaint, stroke } from "./paint";
import { drawnSkin, shares } from "./reach";
import { addBoneDragged, type RigModel } from "./rig";

const fx = JSON.parse(readFileSync(new URL("./fixtures/rig_models.json", import.meta.url), "utf-8"));

describe("acceptance 1.3 C", () => {
  it("the sleeve on its own bone, painted to it: it owns the sleeve, the chest stays as it was", () => {
    const m0 = fx.testing_after as RigModel;                              // bone2: the left arm, its tip out left
    const added = addBoneDragged(m0, "sleeve", [600, 210], [470, 170]).model;
    expect(added.bones.find((b) => b.name === "sleeve")!.parent).toBe("bone2");
    const a = startPaint(added, "sleeve");
    const [pw, ph] = paintSize(1920, 1080);
    stroke(a, pw, ph, [[490, 165], [550, 185]], 156, false);           // the arm circle's far half, 0.6 of its radius
    const { model } = paintStroke(added, "sleeve", a);
    const drawn = drawnSkin(model, "high");
    for (const [x, y] of [[490, 165], [520, 175], [550, 185]]) {
      expect(shares(model, drawn, x, y).sleeve, `${x},${y}`).toBeGreaterThanOrEqual(0.8);
    }
    expect(shares(model, drawn, 800, 330).sleeve).toBeLessThan(0.05);   // the chest's middle
    // the chest's points move as the bones' shares mix their moves: shares within 5% of right after the bone was added
    const was = drawnSkin(added, "high");
    for (const [x, y] of [[800, 330], [760, 420], [840, 420], [900, 300]]) {
      const before = shares(added, was, x, y), after = shares(model, drawn, x, y);
      const moved = Object.keys({ ...before, ...after }).reduce((t, b) => t + Math.abs((after[b] ?? 0) - (before[b] ?? 0)), 0);
      expect(moved, `${x},${y}`).toBeLessThan(0.05);
    }
    const trailed = addMove(model, "moveup", "sleeve", "trail", 0);
    expect(trailed.motion!.animations.find((x) => x.name === "moveup")!.generators!.sleeve!.turn)
      .toEqual([{ kind: "trail", k: 180, c: 11, gain: 1 }]);
  });
});
