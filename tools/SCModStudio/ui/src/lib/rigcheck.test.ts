// The Rigs page's checks (rigcheck.ts) on real rigs (fixtures/rig_models.json): a newcomer's first rig raises both
// warnings, every rig SC Motion ships (which look right in the game) and the fixed rig raise none.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { faintAreas, makeRoom, rigWarnings } from "./rigcheck";
import { paintSize } from "./paint";
import { shares } from "./reach";
import type { RigModel } from "./rig";

const fx = JSON.parse(readFileSync(new URL("./fixtures/rig_models.json", import.meta.url), "utf-8"));

function ownAtCentre(m: RigModel, bone: string): number {
  const c = m.skin.find((s) => s.bone === bone)!;
  return shares(m, m.skin.map((s) => s.bone), c.x, c.y)[bone];
}

describe("rigWarnings", () => {
  it("catches the newcomer's first rig: tiny circles, and a body that holds everything", () => {
    const w = rigWarnings(fx.testing_before as RigModel);
    const tiny = w.filter((x) => x.kind === "tiny");
    expect(tiny.map((x) => x.bones[0]).sort()).toEqual(["bone1", "bone2"]);
    expect(tiny.find((x) => x.bones[0] === "bone2")!.text).toContain("9 px");
    expect(tiny.every((x) => x.fix === "place_again")).toBe(true);
    const body = w.filter((x) => x.kind === "body_all");
    expect(body.length).toBe(1);
    expect([...body[0].bones].sort()).toEqual(["bone1", "bone2"]);
    expect(body[0].fix).toBe("make_room");
  });

  it("raises nothing on the rigs SC Motion ships, nor on the fixed rig", () => {
    for (const [name, m] of Object.entries(fx.shipped as Record<string, RigModel>)) {
      expect(rigWarnings(m), name).toEqual([]);
    }
    // 1.3.1: the fixed rig's arms still pull faintly on her head (the 1.3 video's wobble): only that is left
    expect(rigWarnings(fx.testing_after as RigModel).map((w) => [w.kind, w.bones[0]]))
      .toEqual([["faint", "bone2"], ["faint", "bone1"]]);
  });

  it("raises nothing on a root-only rig or one with no animation", () => {
    const one: RigModel = { size: [1920, 1080], bones: [{ name: "root", parent: null, px: 960, py: 540, used: [] }],
      skin: [{ bone: "root", x: 960, y: 540, r: 1920, s: null }], root_floor: null, pin: {}, locked: null };
    expect(rigWarnings(one)).toEqual([]);
    const still: RigModel = { ...(fx.testing_before as RigModel), motion: { animations: [], notes: [] } };
    expect(rigWarnings(still)).toEqual([]);
  });
});

describe("makeRoom", () => {
  it("shrinks the body's circle until each named bone owns 80% at its centre", () => {
    const before = fx.testing_before as RigModel;
    const after = makeRoom(before, ["bone1", "bone2"]);
    expect(ownAtCentre(after, "bone1")).toBeGreaterThanOrEqual(0.8);
    expect(ownAtCentre(after, "bone2")).toBeGreaterThanOrEqual(0.8);
    expect(after.skin[0].r).toBeLessThan(before.skin[0].r);
    expect(rigWarnings(after).filter((w) => w.kind === "body_all")).toEqual([]);
  });

  it("changes nothing when there's room already", () => {
    const one: RigModel = { size: [1920, 1080], bones: [{ name: "root", parent: null, px: 960, py: 540, used: [] }],
      skin: [{ bone: "root", x: 960, y: 540, r: 1920, s: null }], root_floor: null, pin: {}, locked: null };
    expect(makeRoom(one, [])).toBe(one);
    const fine = makeRoom(fx.testing_before as RigModel, ["bone1", "bone2"]);   // room made once
    expect(makeRoom(fine, ["bone1", "bone2"])).toBe(fine);
  });
});

describe("makeRoom on a circle it can't help", () => {
  // review: a bone whose circle's centre is on the body's centre can't gain by shrinking the body (at distance 0 the
  // weight doesn't change with the radius): the body's circle must stay, not end at 20 px
  it("leaves the model as it was", () => {
    const m: RigModel = { size: [1920, 1080], root_floor: null, pin: {}, locked: null,
      bones: [{ name: "root", parent: null, px: 800, py: 330, used: [] },
              { name: "torso", parent: "root", px: 800, py: 500, used: [] }],
      skin: [{ bone: "root", x: 800, y: 330, r: 280, s: null }, { bone: "torso", x: 800, y: 330, r: 60, s: null }] };
    expect(makeRoom(m, ["torso"])).toBe(m);
  });
});

// 1.3.1: an arm's soft reach on what the body holds (her head, her chest), far from the arm itself: on the 1.3
// video's rig both arms pull a few percent there and her body wobbles when they swing
describe("the faint-reach warning", () => {
  const sleeve = fx.testing_sleeve as RigModel;

  it("names both arms on the 1.3 video's rig, and not the sleeve", () => {
    const faint = rigWarnings(sleeve, null).filter((w) => w.kind === "faint");
    expect(faint.map((w) => w.bones[0])).toEqual(["bone2", "bone1"]);          // skin order (root, bone2, bone1, bone3)
    for (const w of faint) {
      expect(w.fix).toBe("fade");
      expect(w.share).toBeGreaterThan(0.05);
      expect(w.share).toBeLessThan(0.25);
      const b = w.bones[0], n = Math.round(w.share! * 100);
      expect(w.text).toBe(`${b} pulls a little on what the body holds (up to ${n}%): it wobbles when ${b} moves.`);
    }
  });

  it("can be held (while a rig's paintings are still being read): no faint warning then", () => {
    expect(rigWarnings(sleeve, null, false).filter((w) => w.kind === "faint")).toEqual([]);
    expect(rigWarnings(sleeve, null, true).filter((w) => w.kind === "faint").length).toBe(2);
  });

  it("runs on every fixture rig with no picture, without a throw", () => {
    for (const m of [...Object.values(fx.shipped), fx.testing_before, fx.testing_after, sleeve]) {
      expect(() => rigWarnings(m as RigModel, null)).not.toThrow();
    }
  });

  it("leaves alone where the picture is see-through", () => {
    const [pw, ph] = paintSize(sleeve.size[0], sleeve.size[1]);
    const mask = new Uint8Array(pw * ph);
    // a picture that only shows her right arm (picture 900 to 1250 across, 60 to 330 down): nothing for bone1 to wobble
    for (let j = Math.floor(60 / 4); j < Math.ceil(330 / 4); j++) {
      for (let i = Math.floor(900 / 4); i < Math.ceil(1250 / 4); i++) mask[j * pw + i] = 1;
    }
    const faint = rigWarnings(sleeve, mask).filter((w) => w.kind === "faint").map((w) => w.bones[0]);
    expect(faint).not.toContain("bone1");
  });

  it("doesn't count a part's own soft edge where it meets the body", () => {
    const m: RigModel = {
      ...sleeve, dabs: {}, paint: {},
      skin: [{ bone: "root", x: 800, y: 330, r: 280, s: null }, { bone: "bone2", x: 590, y: 190, r: 90, s: null }],
      bones: sleeve.bones.filter((b) => b.name === "root" || b.name === "bone2"),
    } as RigModel;
    expect(rigWarnings(m, null).filter((w) => w.kind === "faint")).toEqual([]);
  });

  it("marks what's to go: nothing near the arm, all of it far over the body", () => {
    const [pw] = paintSize(sleeve.size[0], sleeve.size[1]);
    const go = faintAreas(sleeve, "bone2", null);
    const at = (x: number, y: number) => go[Math.floor(y / 4) * pw + Math.floor(x / 4)];
    expect(at(800, 120)).toBe(1);                // her head
    expect(at(590, 190)).toBe(0);                // the arm itself
  });

  it("takes under 50 ms on the 1.3 video's rig", () => {
    let best = Infinity;
    for (let k = 0; k < 5; k++) {
      const t = performance.now();
      rigWarnings(sleeve, null);
      best = Math.min(best, performance.now() - t);
    }
    expect(best).toBeLessThan(50);
  });
});
