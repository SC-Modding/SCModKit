// Fix all (1.3 C): every warning that has a fix, in one model (one undo step); painted bones left alone.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { fixAll, fixAllNote } from "./fixall";
import { rigWarnings } from "./rigcheck";
import type { RigModel } from "./rig";

const fx = JSON.parse(readFileSync(new URL("./fixtures/rig_models.json", import.meta.url), "utf-8"));

// root holding the picture; arm (moved by an animation) with a tiny circle, its pivot at its tip as newcomers put it
function tiny(): RigModel {
  return {
    size: [1920, 1080], root_floor: null, pin: {}, locked: null,
    bones: [{ name: "root", parent: null, px: 900, py: 500, used: [] },
            { name: "arm", parent: "root", px: 1100, py: 500, used: [] }],
    skin: [{ bone: "root", x: 960, y: 540, r: 600, s: null }, { bone: "arm", x: 1100, y: 500, r: 9, s: null }],
    motion: { animations: [{ name: "lift", length: 0.8, made: "generators", per_stroke: 16, used: [], keys: {},
                             generators: { arm: { turn: [{ kind: "push", amount: 15, lag: 0 }] } } }], notes: [] },
  };
}

describe("fixAll", () => {
  it("clears every warning of the newcomer's first rig in one model", () => {
    const before = fx.testing_before as RigModel;
    expect(rigWarnings(before).length).toBeGreaterThan(0);
    const { model, done } = fixAll(before);
    expect(rigWarnings(model)).toEqual([]);
    expect(done.length).toBeGreaterThan(0);
    expect(rigWarnings(before).length).toBeGreaterThan(0);              // the model before: as it was (undo)
  });

  it("places a tiny circle's bone again from a joint 70% of the way to its parent", () => {
    const { model, done } = fixAll(tiny());
    const arm = model.bones.find((b) => b.name === "arm")!;
    expect([arm.px, arm.py]).toEqual([960, 500]);                        // 1100 + 0.7 * (900 - 1100)
    const c = model.skin.find((x) => x.bone === "arm")!;
    expect([c.x, c.y, c.r]).toEqual([1030, 500, 70]);                    // along the part, joint to tip
    expect(done).toContain("placed arm again");
  });

  it("leaves a painted bone alone: its paint is its reach", () => {
    const m: RigModel = { ...tiny(), dabs: { arm: [[1150, 520, 60, 20]] } };
    expect(rigWarnings(m)).toEqual([]);
    expect(fixAll(m)).toEqual({ model: m, done: [] });
  });

  it("returns the same model when nothing needs fixing", () => {
    const after = fx.testing_after as RigModel;
    expect(fixAll(after)).toEqual({ model: after, done: [] });
  });

  it("says what it did, and to check", () => {
    expect(fixAllNote(["made room for arm", "placed hand again"]))
      .toBe("Fix all: made room for arm, placed hand again. Check them in What moves.");
  });
});

describe("a painted first bone (review)", () => {
  it("raises no body-wide warning: its reach is its paint, which Make room can't shrink", () => {
    const m: RigModel = { ...tiny(), skin: [{ bone: "root", x: 960, y: 540, r: 1900, s: 0.001 }, { bone: "arm", x: 1050, y: 500, r: 60, s: null }],
                          dabs: { root: [[960, 540, 400, 20]] } };
    expect(rigWarnings(m).filter((w) => w.kind === "body_all")).toEqual([]);
  });
});
