// The kit's weights and drawn bones over the Studio's rig model (reach.ts), against the kit's own numbers
// (fixtures/kitrig.json): what the What moves view and the rig's checks show must be what the game draws.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { boneColour, drawnSkin, movedBones, pointText, rgb, shares, tintAt, tintPixels } from "./reach";
import type { RigModel } from "./rig";

const fx = JSON.parse(readFileSync(new URL("./fixtures/kitrig.json", import.meta.url), "utf-8"));

function fromKitSkin(skin: { size: [number, number]; skin: Record<string, number[]>; detail?: string[];
                             root_floor?: number }): RigModel {
  const names = Object.keys(skin.skin);
  return {
    size: skin.size,
    bones: names.map((n, i) => ({ name: n, parent: i ? names[0] : null, px: 0, py: 0,
                                  used: (skin.detail ?? []).includes(n) ? ["detail"] : [] })),
    skin: names.map((n) => {
      const [x, y, r, s] = skin.skin[n];
      return { bone: n, x, y, r, s: s ?? null };
    }),
    root_floor: skin.root_floor ?? null,
    pin: {},
    locked: null,
  };
}

function model(circles: [string, number, number, number, number?][], floor: number | null = null): RigModel {
  return {
    size: [1920, 1080],
    bones: circles.map(([n], i) => ({ name: n, parent: i ? circles[0][0] : null, px: 0, py: 0, used: [] })),
    skin: circles.map(([n, x, y, r, s]) => ({ bone: n, x, y, r, s: s ?? null })),
    root_floor: floor,
    pin: {},
    locked: null,
  };
}

describe("drawnSkin", () => {
  it("draws the bones the kit draws at each tier", () => {
    const m = fromKitSkin(fx.skin);
    expect(drawnSkin(m, "light")).toEqual(fx.drawn.light);
    expect(drawnSkin(m, "high")).toEqual(fx.drawn.high);
  });

  it("over the tier's count drops the detail bones first, then the last ones (the kit's rule)", () => {
    const names = ["r", "a", "b", "c", "d", "e", "f", "g", "h", "i", "k"];       // 11 bones, medium draws 9
    const m = model(names.map((n, i) => [n, i * 10, 0, 50] as [string, number, number, number]));
    m.bones.find((b) => b.name === "c")!.used = ["detail"];
    expect(drawnSkin(m, "medium")).toEqual(["r", "a", "b", "d", "e", "f", "g", "h", "i"]);
  });
});

describe("shares", () => {
  it("are the kit's weights, shared out", () => {
    const m = model([["root", 0, 0, 100], ["arm", 100, 0, 50]]);
    const sh = shares(m, ["root", "arm"], 100, 0);
    expect(sh.arm).toBeCloseTo(1 / (1 + Math.exp(-1)), 6);
    expect(sh.root + sh.arm).toBeCloseTo(1, 9);
  });

  it("take a circle's strength, and the floor (0.02 when the rig has none)", () => {
    const m = model([["root", 0, 0, 100], ["arm", 100, 0, 50, 2]]);
    const sh = shares(m, ["root", "arm"], 100, 0);
    expect(sh.arm).toBeCloseTo(2 / (2 + Math.exp(-1)), 6);
    const far = shares(model([["root", 0, 0, 10], ["arm", 100, 0, 10]]), ["root", "arm"], 2000, 2000);
    expect(far.root).toBeCloseTo(1, 6);                    // the floor holds what no circle reaches
  });
});

describe("movedBones", () => {
  const base = model([["root", 0, 0, 100], ["a", 0, 0, 10], ["b", 0, 0, 10]]);
  it("marks a bone a keys animation turns or moves, and one a generator moves", () => {
    const m: RigModel = { ...base, motion: { notes: [], animations: [
      { name: "k", length: 1, made: "keys", per_stroke: null, used: [], generators: null,
        keys: { a: { rotate: [{ time: 0, turn: 0, stepped: false }, { time: 0.5, turn: 12, stepped: false }] } } },
      { name: "g", length: 1, made: "generators", per_stroke: 16, used: [], keys: {},
        generators: { b: { turn: [{ kind: "push", amount: 10, lag: 0 }] } } },
    ] } };
    expect([...movedBones(m)].sort()).toEqual(["a", "b"]);
  });

  it("marks nothing for an animation that keeps every bone still", () => {
    const m: RigModel = { ...base, motion: { notes: [], animations: [
      { name: "still", length: 0, made: "keys", per_stroke: null, used: [], generators: null,
        keys: { root: { translate: [{ time: 0, x: 0, y: 0, stepped: false }] } } },
    ] } };
    expect(movedBones(m).size).toBe(0);
  });
});

describe("the What moves view's colours", () => {
  it("gives each of the first twelve bones its own colour", () => {
    const cs = Array.from({ length: 12 }, (_, i) => boneColour(i));
    expect(new Set(cs).size).toBe(12);
    expect(cs.every((c) => /^#[0-9a-f]{6}$/.test(c))).toBe(true);
  });

  it("tints a spot by the bones' shares there", () => {
    const colours: Record<string, [number, number, number]> = { a: [255, 0, 0], b: [0, 0, 255] };
    const [r, g, b, alpha] = tintAt({ a: 1 }, colours);
    expect([r, g, b]).toEqual([255, 0, 0]);
    expect(alpha).toBeGreaterThan(0);
    expect(tintAt({ a: 0.5, b: 0.5 }, colours).slice(0, 3)).toEqual([127.5, 0, 127.5]);
  });
});

describe("pointText", () => {
  it("says the bones' shares at a spot, the biggest first, leaving out under 1%", () => {
    const m = model([["root", 0, 0, 100], ["arm", 100, 0, 50], ["far", 5000, 5000, 10]]);
    const t = pointText(m, ["root", "arm", "far"], 100, 0);
    expect(t).toBe("Here: arm 73%, root 27%");
  });
});

describe("tintPixels", () => {
  // review: the tint's per-spot work allocated on each of 129,600 spots; the fast loop must give the same colours
  it("gives what shares and tintAt give, spot by spot", () => {
    const m = model([["root", 40, 20, 30], ["arm", 70, 10, 15, 2], ["leg", 20, 35, 10]], 0.03);
    m.size = [80, 40];
    const drawn = ["root", "arm", "leg"];
    const px = tintPixels(m, drawn, 0.5);
    expect(px.length).toBe(40 * 20 * 4);
    const colours = Object.fromEntries(m.bones.map((b, i) => [b.name, rgb(boneColour(i))]));
    for (const [x, y] of [[0, 0], [17, 9], [39, 19], [30, 5]]) {
      const want = tintAt(shares(m, drawn, (x + 0.5) / 0.5, (y + 0.5) / 0.5), colours);
      const o = (y * 40 + x) * 4;
      for (let k = 0; k < 4; k++) expect(px[o + k]).toBeCloseTo(Math.round(want[k]), 0);
    }
  });
});

describe("shares with dabs (1.3 C)", () => {
  it("add each bone's dabs to its pull", () => {
    const m = { ...model([["root", 0, 0, 1000], ["arm", 500, 0, 30]]), dabs: { arm: [[200, 200, 40, 20]] as [number, number, number, number][] } };
    expect(shares(m, ["root", "arm"], 200, 200).arm).toBeGreaterThan(0.95);
    expect(shares(model([["root", 0, 0, 1000], ["arm", 500, 0, 30]]), ["root", "arm"], 200, 200).arm).toBeLessThan(0.01);
  });
});

describe("tintPixels with dabs (1.3 C review)", () => {
  it("tints by the dabs too: what shares and tintAt give, spot by spot", () => {
    const m: RigModel = { ...model([["root", 40, 20, 30], ["arm", 70, 10, 0.5, 0.001]], 0.03),
                          dabs: { arm: [[20, 30, 6, 20], [60, 30, 4, 5]] } };
    m.size = [80, 40];
    const drawn = ["root", "arm"];
    const px = tintPixels(m, drawn, 0.5);
    const colours = Object.fromEntries(m.bones.map((b, i) => [b.name, rgb(boneColour(i))]));
    for (const [x, y] of [[10, 15], [30, 15], [0, 0], [20, 10]]) {
      const want = tintAt(shares(m, drawn, (x + 0.5) / 0.5, (y + 0.5) / 0.5), colours);
      const o = (y * 40 + x) * 4;
      for (let k = 0; k < 4; k++) expect(px[o + k], `${x},${y}`).toBeCloseTo(Math.round(want[k]), 0);
    }
  });
});

describe("What moves at High (1.3 D)", () => {
  it("takes a painted bone's pull from its painting, in shares and the tint alike", () => {
    const m: RigModel = { ...model([["root", 0, 0, 1000], ["arm", 70, 10, 5, 0.001]], 0.03), dabs: { arm: [[70, 10, 5, 20]] } };
    m.size = [80, 40];
    const a = new Uint8Array(20 * 10);
    for (let j = 0; j < 10; j++) for (let i = 0; i < 10; i++) a[j * 20 + i] = 255;   // the left half painted
    const painted = { arm: a };
    const drawn = ["root", "arm"];
    expect(shares(m, drawn, 10, 20, painted).arm).toBeGreaterThan(0.9);
    expect(shares(m, drawn, 70, 10, painted).arm).toBeLessThan(0.05);       // its dabs not used at High
    const px = tintPixels(m, drawn, 0.5, painted);
    const colours = Object.fromEntries(m.bones.map((b, i) => [b.name, rgb(boneColour(i))]));
    for (const [x, y] of [[5, 10], [35, 5], [20, 19]]) {
      const want = tintAt(shares(m, drawn, (x + 0.5) / 0.5, (y + 0.5) / 0.5, painted), colours);
      const o = (y * 40 + x) * 4;
      for (let k = 0; k < 4; k++) expect(px[o + k], `${x},${y}`).toBeCloseTo(Math.round(want[k]), 0);
    }
  });
});
