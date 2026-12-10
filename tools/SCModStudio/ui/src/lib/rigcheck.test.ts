// The Rigs page's checks (rigcheck.ts) on real rigs (fixtures/rig_models.json): a newcomer's first rig raises both
// warnings, every rig SC Motion ships (which look right in the game) and the fixed rig raise none.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { makeRoom, rigWarnings } from "./rigcheck";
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
    expect(rigWarnings(fx.testing_after as RigModel)).toEqual([]);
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
