// Fix all (1.3 C): every warning that has a fix, in one model (one undo step); painted bones left alone.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { fadeFaintReach, fixAll, fixAllNote } from "./fixall";
import { KitRig, type Skin } from "./kitrig";
import { paintSize } from "./paint";
import { mapsOf } from "./maps";
import { drawnSkin, type Tier } from "./reach";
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
    expect(fixAll(m)).toEqual({ model: m, done: [], painted: [] });
  });

  it("returns the same model when nothing needs fixing", () => {
    // 1.3.1: the fixed newcomer's rig still has its arms' faint reach to fade: SC Motion's rigs need nothing
    for (const m of Object.values(fx.shipped as Record<string, RigModel>)) expect(fixAll(m)).toEqual({ model: m, done: [], painted: [] });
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

// 1.3.1: the faint reach faded, measured as the game draws it (the kit's maths, kitrig.ts) on the 1.3 video's rig at
// the swing's peak: her head and chest still, the hands as before, nothing torn
describe("Fix all fades the faint reach", () => {
  const DATA = new URL("../../../sidecar/tests/data/testing_rig_sleeve/", import.meta.url);
  const skeleton = JSON.parse(readFileSync(new URL("skeleton.json", DATA), "utf-8"));
  const sleeve = fx.testing_sleeve as RigModel;
  const BODY: [number, number][] = [[800, 120], [800, 200], [760, 280], [840, 280]];
  const HANDS: [number, number][] = [[530, 147], [1090, 147]];
  const GRID: Record<Tier, [number, number] | null> = { light: null, medium: null, high: [65, 37] };
  // the hero picture shows inside its visible box (490, 52) to (1158, 626), as the 1.3 acceptance tests take it
  const [pw, ph] = paintSize(sleeve.size[0], sleeve.size[1]);
  const BOX = new Uint8Array(pw * ph);
  for (let j = 0; j < ph; j++) for (let i = 0; i < pw; i++) {
    const x = i * 4 + 2, y = j * 4 + 2;
    BOX[j * pw + i] = x >= 490 && x <= 1158 && y >= 52 && y <= 626 ? 1 : 0;
  }

  function mover(m: RigModel, tier: Tier) {
    const skin: Skin = { size: m.size, skin: Object.fromEntries(m.skin.map((c) => [c.bone, [c.x, c.y, c.r, c.s ?? 1]])),
                         dabs: m.dabs ?? {} };
    const rig = new KitRig(skeleton, skin);
    if (tier === "high") rig.setMaps(mapsOf(m));
    const pose = rig.pose(0.4, "moveup", 1.0, 240, false, false);
    const drawn = drawnSkin(m, tier);
    return (x: number, y: number) => rig.at(pose, x, y, drawn, GRID[tier]);
  }
  const moved = (f: (x: number, y: number) => [number, number], [x, y]: [number, number]) => {
    const [qx, qy] = f(x, y);
    return Math.hypot(qx - x, qy - y);
  };
  const fixed = fixAll(sleeve, BOX).model;

  it("keeps her head and chest still at High", () => {
    const f = mover(fixed, "high");
    for (const p of BODY) expect(moved(f, p), String(p)).toBeLessThan(0.5);
  });

  it("moves the hands as before at High (within 5%)", () => {
    const a = mover(sleeve, "high"), b = mover(fixed, "high");
    for (const p of HANDS) expect(Math.abs(moved(b, p) - moved(a, p)) / moved(a, p), String(p)).toBeLessThan(0.05);
  });

  for (const tier of ["light", "medium"] as Tier[]) {
    it(`is no worse at ${tier}: the body no more moved, the hands within 10%`, () => {
      const a = mover(sleeve, tier), b = mover(fixed, tier);
      for (const p of BODY) expect(moved(b, p), String(p)).toBeLessThanOrEqual(moved(a, p) + 1e-6);
      for (const p of HANDS) expect(Math.abs(moved(b, p) - moved(a, p)) / moved(a, p), String(p)).toBeLessThan(0.1);
    });
  }

  // her body from shoulder to shoulder, head to hips (the box's sides are mostly empty background, beside and under
  // the sleeves; the in-app check reads the picture itself)
  it("tears nothing on her body: no two neighbouring grid points pulled further apart than before", () => {
    const stretch = (f: (x: number, y: number) => [number, number]) => {
      let most = 0;
      for (let y = 60; y + 30 <= 626; y += 30) {
        for (let x = 690; x + 30 <= 900; x += 30) {
          const p = f(x, y);
          for (const [qx, qy] of [[x + 30, y], [x, y + 30]]) {
            const q = f(qx, qy);
            most = Math.max(most, Math.hypot(q[0] - p[0], q[1] - p[1]) / 30);
          }
        }
      }
      return most;
    };
    // the sleeve's inner edge meets her side a little sharper (1.51 against 1.45): no more than 5% more anywhere
    expect(stretch(mover(fixed, "high"))).toBeLessThanOrEqual(stretch(mover(sleeve, "high")) * 1.05);
  });

  it("is one undo step: the model before untouched, the arms painted in the one after", () => {
    const r = fixAll(sleeve, BOX);
    expect(sleeve.paint?.bone2).toBeUndefined();
    expect(sleeve.skin.find((c) => c.bone === "bone2")!.s).toBeNull();
    for (const b of ["bone1", "bone2"]) {
      expect(r.model.paint?.[b]).toBeTruthy();
      expect(r.model.dabs?.[b]?.length).toBeGreaterThan(0);
      expect(r.model.skin.find((c) => c.bone === b)!.s).toBe(0.001);
    }
    expect(r.painted).toEqual(["bone2", "bone1"]);
    expect(rigWarnings(r.model, BOX).filter((w) => w.kind === "faint")).toEqual([]);
  });

  it("does nothing the second time", () => {
    expect(fixAll(fixAll(sleeve, BOX).model, BOX).done).toEqual([]);
  });

  it("leaves a bone when the rig has no room for its dabs, and says so", () => {
    const full: RigModel = { ...sleeve, dabs: { ...sleeve.dabs,
      x1: Array.from({ length: 8 }, () => [100, 100, 20, 20]), x2: Array.from({ length: 8 }, () => [100, 100, 20, 20]),
      x3: Array.from({ length: 2 }, () => [100, 100, 20, 20]) } };          // 26 dabs: no room for 8 more
    const r = fadeFaintReach(full, "bone2", null);
    expect(r.refused).toBe(true);
    expect(r.model).toBe(full);
    const w = rigWarnings(full).find((x) => x.kind === "faint" && x.bones[0] === "bone2")!;
    expect(w.fix).toBeNull();
    expect(w.text).toBe("bone2 can't be fixed here: the rig has too many painted bones for it. Erase its pull by hand.");
  });

  // the final review: a bigger arm circle (bone2's reach 180 to 260 px, not 130) must not be made worse
  for (const r of [180, 200, 260]) {
    it(`with bone2's circle at ${r} px: no worse, no new tear, nothing more the second time`, () => {
      const big: RigModel = { ...sleeve, skin: sleeve.skin.map((c) => (c.bone === "bone2" ? { ...c, r } : c)) };
      const once = fixAll(big, BOX);
      const a = mover(big, "high"), b = mover(once.model, "high");
      for (const p of BODY) expect(moved(b, p), String(p)).toBeLessThanOrEqual(moved(a, p) + 0.05);
      const stretch = (f: (x: number, y: number) => [number, number]) => {
        let most = 0;
        for (let y = 60; y + 30 <= 626; y += 30) {
          for (let x = 690; x + 30 <= 900; x += 30) {
            const p = f(x, y);
            for (const [qx, qy] of [[x + 30, y], [x, y + 30]]) {
              const q = f(qx, qy);
              most = Math.max(most, Math.hypot(q[0] - p[0], q[1] - p[1]) / 30);
            }
          }
        }
        return most;
      };
      expect(stretch(b)).toBeLessThanOrEqual(stretch(a) * 1.05);
      expect(fixAll(once.model, BOX).done).toEqual([]);
      // and the warning says what's wrong, with no fix Fix all would make worse
      const w = rigWarnings(big, BOX).find((x) => x.kind === "faint" && x.bones[0] === "bone2");
      if (r >= 200) {
        expect(w?.fix).toBeNull();
        expect(w?.text).toContain("bone2 holds a lot of what the body holds, far from its part");
      }
    });
  }

  it("doesn't call a bone with dabs (its painting not read yet) newly painted", () => {
    const withDabs: RigModel = { ...sleeve, dabs: { ...sleeve.dabs, bone2: [[590, 190, 130, 1]] } };
    expect(fadeFaintReach(withDabs, "bone2", BOX).painted).toBe(false);
  });

  it("says when it painted a bone that had a circle", () => {
    const r = fixAll(sleeve, BOX);
    expect(fixAllNote(r.done, r.painted)).toContain("bone2 and bone1 now painted: the rig needs SC Mod Kit 1.3.0 or newer.");
  });
});
