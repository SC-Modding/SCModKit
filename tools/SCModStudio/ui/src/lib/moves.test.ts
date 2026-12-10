// Moves by name (moves.ts, 1.3): "Swing up and down" and the rest as ordinary generator terms, the direction worked
// out from where the bone's part is (its pivot to its circle's centre), never from the bone's own rotation.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { MOVES, addMove, swingSign } from "./moves";
import { addTerm, newAnimation, useGenerators } from "./motion";
import type { RigModel } from "./rig";

const fx = JSON.parse(readFileSync(new URL("./fixtures/rig_models.json", import.meta.url), "utf-8"));

function limb(pivot: [number, number], centre: [number, number], rotation?: number): RigModel {
  return {
    size: [1920, 1080], root_floor: null, pin: {}, locked: null,
    bones: [{ name: "root", parent: null, px: 800, py: 400, used: [] },
            { name: "leg", parent: "root", px: pivot[0], py: pivot[1], used: [], ...(rotation ? { rotation } : {}) }],
    skin: [{ bone: "root", x: 800, y: 400, r: 200, s: null }, { bone: "leg", x: centre[0], y: centre[1], r: 80, s: null }],
    motion: { animations: [], notes: [] },
  };
}

const terms = (m: RigModel, anim: string, bone: string) =>
  m.motion!.animations.find((a) => a.name === anim)!.generators![bone];

describe("swingSign", () => {
  it("lifts both arms of the Testing rig (the turns checked to lift them: +15 and -15)", () => {
    const m = fx.testing_after as RigModel;
    expect(swingSign(m, "bone2")).toBe(1);
    expect(swingSign(m, "bone1")).toBe(-1);
  });

  it("swings a hanging limb outward, so a left and a right one mirror", () => {
    expect(swingSign(limb([700, 400], [690, 600]), "leg")).toBe(1);
    expect(swingSign(limb([900, 400], [910, 600]), "leg")).toBe(-1);
  });

  it("never reads the bone's own rotation (a Spine rig's)", () => {
    expect(swingSign(limb([700, 400], [690, 600], 90), "leg")).toBe(1);
  });
});

describe("addMove", () => {
  function withAnim(m: RigModel): RigModel {
    return useGenerators(newAnimation(m, "lift"), "lift");
  }

  it("makes a swing a turn push, signed to lift the tip", () => {
    const m = addMove(withAnim(fx.testing_after as RigModel), "lift", "bone2", "swing_up", 15);
    expect(terms(m, "lift", "bone2").turn).toEqual([{ kind: "push", amount: 15, lag: 0 }]);
    const s = addMove(withAnim(fx.testing_after as RigModel), "lift", "bone1", "swing_side", 15);
    expect(terms(s, "lift", "bone1").turn![0]).toMatchObject({ kind: "push", amount: 15 });
  });

  it("makes a bob an upward y push, and a slide pushes along the part's line", () => {
    const b = addMove(withAnim(limb([0, 0], [3, 4])), "lift", "leg", "bob", 10);
    expect(terms(b, "lift", "leg").y).toEqual([{ kind: "push", amount: -10, lag: 0 }]);
    const s = addMove(withAnim(limb([0, 0], [3, 4])), "lift", "leg", "slide", 10);
    expect(terms(s, "lift", "leg").x![0]).toMatchObject({ kind: "push", amount: 6 });
    expect(terms(s, "lift", "leg").y![0]).toMatchObject({ kind: "push", amount: 8 });
  });

  it("makes a wobble a turn wobble, signed like a swing", () => {
    const m = addMove(withAnim(fx.testing_after as RigModel), "lift", "bone1", "wobble", 15);
    expect(terms(m, "lift", "bone1").turn![0]).toMatchObject({ kind: "wobble", amount: -15 });
  });
});

describe("moves on a circle centred on its pivot (review)", () => {
  function onPivot(withParent: boolean): RigModel {
    return { size: [1920, 1080], root_floor: null, pin: {}, locked: null,
      bones: [{ name: "root", parent: null, px: 800, py: 400, used: [] },
              { name: "leg", parent: withParent ? "root" : null, px: 700, py: 400, used: [] }],
      skin: [{ bone: "root", x: 800, y: 400, r: 200, s: null }, { bone: "leg", x: 700, y: 400, r: 60, s: null }],
      motion: { animations: [], notes: [] } };
  }

  it("takes the part's line from its parent's pivot to its own", () => {
    expect(swingSign(onPivot(true), "leg")).toBe(1);                  // pointing left from the body: + lifts
    const m = addMove(useGenerators(newAnimation(onPivot(true), "s"), "s"), "s", "leg", "slide", 10);
    expect(terms(m, "s", "leg").x![0]).toMatchObject({ amount: -10 });
  });

  it("refuses with a plain reason when there's no line to go by", () => {
    expect(() => swingSign(onPivot(false), "leg")).toThrow(/joint/);
  });

  it("refuses an amount that isn't above 0", () => {
    const m = useGenerators(newAnimation(fx.testing_after as RigModel, "z"), "z");
    expect(() => addMove(m, "z", "bone2", "swing_up", 0)).toThrow(/more than 0/);
    expect(() => addMove(m, "z", "bone2", "bob", -3)).toThrow(/more than 0/);
  });
});

describe("trail (1.3 C)", () => {
  const anim = (m: RigModel) => useGenerators(newAnimation(m, "lift"), "lift");
  const turning = () => addTerm(anim(limb([0, 0], [3, 4])), "lift", "root", "turn", "push");

  it("is in Add a move, with no amount to give", () => {
    expect(MOVES.find((x) => x.name === "trail")).toMatchObject({ unit: "none", amount: 0 });
  });

  it("adds a trail on the bone's turn, its spring as Wobble's", () => {
    const m = addMove(turning(), "lift", "leg", "trail", 0);
    expect(terms(m, "lift", "leg").turn).toEqual([{ kind: "trail", k: 180, c: 11, gain: 1 }]);
  });

  it("refuses the first bone, and a parent that doesn't turn", () => {
    expect(() => addMove(turning(), "lift", "root", "trail", 0)).toThrow("root holds the rest: it has no parent to trail.");
    expect(() => addMove(anim(limb([0, 0], [3, 4])), "lift", "leg", "trail", 0))
      .toThrow("root doesn't turn here, so leg has nothing to trail.");
  });

  it("refuses an animation of keys by hand", () => {
    expect(() => addMove(newAnimation(limb([0, 0], [3, 4]), "lift"), "lift", "leg", "trail", 0)).toThrow();
  });
});
