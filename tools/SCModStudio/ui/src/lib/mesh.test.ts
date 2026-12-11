// The mesh that follows the painting (mesh step): a tier's grid whose squares split along painted edges, balanced,
// triangulated without T-junctions, each point carrying the painted bones' values.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { paintValue } from "./maps";
import { expectSound, pt } from "./fixtures/meshSound";
import { buildTierMesh, meshAttributes, meshBuildCount, needsMesh, paintingsDrawn, meshBuffers, meshNote, meshPath, MESH_TIERS, meshJson, meshOf, parseMesh, previewMesh, type TierMesh, type TierName } from "./mesh";
import { toBase64 } from "./masks";
import { paintSize, stroke } from "./paint";
import { removeBone, renameBone, type RigModel } from "./rig";

const fx = JSON.parse(readFileSync(new URL("./fixtures/rig_models.json", import.meta.url), "utf-8"));
const TIERS: TierName[] = ["light", "medium", "high", "ultra", "extreme"];

// a painting full left of x = edge, empty right of it
function halves(W: number, H: number, edge: number): Uint8Array {
  const [pw, ph] = paintSize(W, H);
  const a = new Uint8Array(pw * ph);
  for (let j = 0; j < ph; j++) for (let i = 0; i < pw; i++) a[j * pw + i] = i * 4 + 2 < edge ? 255 : 0;
  return a;
}

describe("buildTierMesh", { timeout: 60000 }, () => {
  it("a flat painting is the tier's grid", () => {
    const flat = new Uint8Array(paintSize(1920, 1080).reduce((a, b) => a * b));
    const m = buildTierMesh({ arm: flat }, ["arm"], 1920, 1080, "high");
    expect(m.points.length / 2).toBe(65 * 37);
  });

  it("splits along a painted edge, its squares small there", () => {
    const m = buildTierMesh({ arm: halves(1920, 1080, 700) }, ["arm"], 1920, 1080, "high");
    expect(m.points.length / 2).toBeGreaterThan(65 * 37);
    for (let t = 0; t < m.triangles.length; t += 3) {
      const xs = [0, 1, 2].map((k) => pt(m, m.triangles[t + k])[0]);
      if (Math.min(...xs) < 700 && Math.max(...xs) > 700) expect(Math.max(...xs) - Math.min(...xs), String(xs)).toBeLessThanOrEqual(8);
    }
  });

  for (const tier of TIERS) {
    it(`has no crack at ${tier}`, () => expectSound(buildTierMesh({ arm: halves(1920, 1080, 700) }, ["arm"], 1920, 1080, tier), 1920, 1080));
  }

  it("has no crack on a picture the grid doesn't divide (1366 x 768)", () => {
    for (const tier of TIERS) expectSound(buildTierMesh({ arm: halves(1366, 768, 501) }, ["arm"], 1366, 768, tier), 1366, 768);
  });

  it("keeps the cap, giving up the smallest squares first, still sound", () => {
    const cap = 65 * 37 + 50;
    const m = buildTierMesh({ arm: halves(1920, 1080, 700) }, ["arm"], 1920, 1080, "high", cap);
    expect(m.points.length / 2).toBeLessThanOrEqual(cap);
    expect(m.points.length / 2).toBeGreaterThanOrEqual(65 * 37);
    expectSound(m, 1920, 1080);
  });

  it("carries each painted bone's value at each point, as the painting reads there", () => {
    const [pw, ph] = paintSize(1920, 1080);
    const arm = halves(1920, 1080, 700), leg = new Uint8Array(pw * ph).map((_, k) => (k * 7) % 256);
    const m = buildTierMesh({ arm, leg }, ["arm", "leg"], 1920, 1080, "medium");
    expect(m.bones).toEqual(["arm", "leg"]);
    for (let i = 0; i < m.points.length / 2; i += 7) {
      const [x, y] = pt(m, i);
      expect(m.values.arm[i]).toBe(Math.round(paintValue(arm, pw, ph, x, y)));
      expect(m.values.leg[i]).toBe(Math.round(paintValue(leg, pw, ph, x, y)));
    }
  });

  it("names every tier with its grid", () => {
    expect(Object.fromEntries(TIERS.map((t) => [t, MESH_TIERS[t].grid]))).toEqual({
      light: [17, 10], medium: [33, 19], high: [65, 37], ultra: [97, 55], extreme: [129, 73] });
  });
});

// the sleeve fixture's model holds no painting bytes (the Studio reads paint/<bone>.png when a rig opens): one is
// drawn here, as the 1.3 video's sleeve strokes, so meshOf has a painted bone
function sleeveWithPaint(): RigModel {
  const m = fx.testing_sleeve as RigModel;
  const [pw, ph] = paintSize(m.size[0], m.size[1]);
  const a = new Uint8Array(pw * ph);
  for (const s of [[[585, 245], [630, 250], [672, 258]], [[595, 285], [635, 290], [668, 296]], [[605, 322], [640, 328], [662, 330]]] as [number, number][][]) {
    stroke(a, pw, ph, s, 90, false, 100);
  }
  return { ...m, paint: { bone3: toBase64(a) } };
}

describe("meshOf and its file", { timeout: 60000 }, () => {
  it("is null for a rig with nothing painted", () => {
    expect(meshOf(fx.testing_after as RigModel)).toBeNull();
  });

  it("has five tiers for the sleeve rig, its painted bone named", () => {
    const f = meshOf(sleeveWithPaint())!;
    expect(f.size).toEqual([1920, 1080]);
    expect(Object.keys(f.tiers).sort()).toEqual([...TIERS].sort());
    for (const t of TIERS) expect(f.tiers[t].bones).toEqual(["bone3"]);
  });

  it("round-trips through its JSON", () => {
    const f = meshOf(sleeveWithPaint())!;
    const g = parseMesh(meshJson(f));
    expect(g.size).toEqual(f.size);
    for (const t of TIERS) {
      expect(Array.from(g.tiers[t].points)).toEqual(Array.from(f.tiers[t].points));
      expect(Array.from(g.tiers[t].triangles)).toEqual(Array.from(f.tiers[t].triangles));
      expect(Array.from(g.tiers[t].values.bone3)).toEqual(Array.from(f.tiers[t].values.bone3));
    }
  });

  it("refuses a file that isn't a mesh", () => {
    expect(() => parseMesh('{"format": 2}')).toThrow();
    expect(() => parseMesh("not json")).toThrow();
    const f = JSON.parse(meshJson(meshOf(sleeveWithPaint())!));
    f.tiers.high.triangles = f.tiers.high.triangles.slice(0, 4);            // 3 bytes: not whole 16-bit indices
    expect(() => parseMesh(JSON.stringify(f))).toThrow();
  });
});

// a painted bone renamed, removed, or its painting erased to nothing: the mesh follows (Review Focus 2)
describe("meshOf follows the bones", { timeout: 60000 }, () => {
  it("names a renamed bone", () => {
    const m = renameBone(sleeveWithPaint(), "bone3", "sleeve", []);
    expect(meshOf(m)!.tiers.high.bones).toEqual(["sleeve"]);
  });
  it("is null once the painted bone is removed, or its painting is gone", () => {
    const p = sleeveWithPaint();
    const still = { ...p, motion: { animations: [], notes: [] }, bones: p.bones.map((b) => ({ ...b, used: [] })) } as RigModel;   // nothing names it
    expect(meshOf(removeBone(still, "bone3"))).toBeNull();
    expect(meshOf({ ...sleeveWithPaint(), paint: {} })).toBeNull();
  });
});

// the Studio's preview draws the tier's mesh (the mesh step)
describe("the preview's mesh", { timeout: 60000 }, () => {
  it("lays out WebGL buffers: positions, texture places, indices", () => {
    const m = buildTierMesh({ arm: halves(1920, 1080, 700) }, ["arm"], 1920, 1080, "light");
    const b = meshBuffers(m, 1920, 1080);
    const n = m.points.length / 2;
    expect(b.pos.length).toBe(2 * n);
    expect(b.uv[0]).toBe(m.points[0] / 1920);
    expect(b.uv[1]).toBe(m.points[1] / 1080);
    expect(b.index.length).toBe(m.triangles.length);
    expect(b.index).toBeInstanceOf(Uint16Array);
  });

  it("gives the painted bones' values as vec4 buffers, four bones a buffer", () => {
    const [pw, ph] = paintSize(1920, 1080);
    const flat = new Uint8Array(pw * ph).fill(51);
    const m = buildTierMesh({ a: flat, b: flat, c: flat, d: flat, e: flat }, ["a", "b", "c", "d", "e"], 1920, 1080, "light");
    const bufs = meshAttributes(m, ["e", "a"]);
    expect(bufs.length).toBe(1);
    expect(bufs[0][0]).toBeCloseTo(51 / 255, 6);
    expect(bufs[0][1]).toBeCloseTo(51 / 255, 6);
    expect(bufs[0][2]).toBe(0);
  });

  it("is built from the model's paintings now, and kept while they don't change (Review Focus 5)", () => {
    const m = sleeveWithPaint();
    const a = previewMesh(m, "high")!;
    expect(previewMesh({ ...m }, "high")).toBe(a);                           // same paintings: the same mesh
    const [pw, ph] = paintSize(1920, 1080);
    const other = new Uint8Array(pw * ph);
    stroke(other, pw, ph, [[900, 500]], 200, false, 100);
    const b = previewMesh({ ...m, paint: { bone3: toBase64(other) } }, "high")!;
    expect(b).not.toBe(a);
    expect(Array.from(b.values.bone3)).not.toEqual(Array.from(a.values.bone3));
    expect(previewMesh(fx.testing_after as RigModel, "high")).toBeNull();
  });
});

// the Mesh view: the triangles over the picture, and how many points
describe("the Mesh view", () => {
  const square: TierMesh = { points: new Float32Array([0, 0, 10, 0, 10, 10, 0, 10]), triangles: new Uint32Array([0, 1, 2, 0, 2, 3]),
                             bones: [], values: {} };
  it("draws each edge once", () => {
    const d = meshPath(square);
    expect(d.match(/M/g)!.length).toBe(5);
    expect(d).toContain("M0 0L10 0");
    expect(d).toContain("M0 0L10 10");
  });
  it("says the tier, its points and its cap", () => {
    const big = { ...square, points: new Float32Array(2 * 3120) };
    expect(meshNote("high", big, 3600)).toBe("High: 3,120 points of 3,600");
    expect(meshNote("light", square, 340)).toBe("Light: 4 points of 340");
  });
});

// the final review: a soft painting (the default brush) mustn't take the hard edge's points away over the cap
describe("soft paintings and the cap", { timeout: 120000 }, () => {
  // a large soft-painted area (the default brush, Hardness 0): seven overlapping 300 px strokes, as an arm painted soft
  function ramp(W: number, H: number): Uint8Array {
    const [pw, ph] = paintSize(W, H);
    const a = new Uint8Array(pw * ph);
    for (const y of [300, 380, 460, 540, 620, 700, 780]) stroke(a, pw, ph, [[1000, y], [1700, y + 40]], 300, false, 0);
    return a;
  }
  const near = (m: TierMesh, x: number) => {
    let n = 0;
    for (let i = 0; i < m.points.length / 2; i++) if (Math.abs(m.points[2 * i] - x) < 12) n++;
    return n;
  };

  for (const tier of ["ultra", "extreme"] as TierName[]) {
    it(`a soft ramp beside a hard edge leaves the edge's points at ${tier}`, () => {
      const hard = halves(1920, 1080, 700);
      const alone = buildTierMesh({ arm: hard }, ["arm"], 1920, 1080, tier);
      const both = buildTierMesh({ arm: hard, soft: ramp(1920, 1080) }, ["arm", "soft"], 1920, 1080, tier);
      expect(near(both, 700)).toBeGreaterThanOrEqual(near(alone, 700));
      expect(both.points.length / 2).toBeLessThan(alone.points.length / 2 * 1.5);
    });
  }

  it("a large soft area alone keeps its detail at Ultra and Extreme (no fall back to the bare grid)", () => {
    for (const tier of ["ultra", "extreme"] as TierName[]) {
      const m = buildTierMesh({ soft: ramp(1920, 1080) }, ["soft"], 1920, 1080, tier);
      const [c, r] = MESH_TIERS[tier].grid;
      expect(m.points.length / 2, tier).toBeGreaterThan(c * r);
      expect(m.points.length / 2, tier).toBeLessThanOrEqual(MESH_TIERS[tier].cap);
    }
  });

  it("over a tight cap, the hard edge keeps its smallest squares before anything else", () => {
    const hard = halves(1920, 1080, 700);
    const cap = buildTierMesh({ arm: hard }, ["arm"], 1920, 1080, "high").points.length / 2 + 50;   // the edge alone, and a little
    const m = buildTierMesh({ arm: hard, soft: ramp(1920, 1080) }, ["arm", "soft"], 1920, 1080, "high", cap);
    expect(m.points.length / 2).toBeLessThanOrEqual(cap);
    for (let t = 0; t < m.triangles.length; t += 3) {
      const xs = [0, 1, 2].map((k) => pt(m, m.triangles[t + k])[0]);
      if (Math.min(...xs) < 700 && Math.max(...xs) > 700) expect(Math.max(...xs) - Math.min(...xs)).toBeLessThanOrEqual(8);
    }
    expectSound(m, 1920, 1080);
  });
});

// the final review: a rig painted before the mesh step has no mesh until it's saved again: the window says so
describe("needsMesh", () => {
  it("is true for a painted rig whose folder has no mesh, false once it has, and for a rig painting nothing", () => {
    const m = sleeveWithPaint();
    expect(needsMesh({ ...m, meshed: false })).toBe(true);
    expect(needsMesh({ ...m, meshed: true })).toBe(false);
    expect(needsMesh({ ...(fx.testing_after as RigModel), meshed: false })).toBe(false);
  });
});

// the final review's minors: a smaller file, and the preview building only the tier it shows
describe("mesh.json is compact", { timeout: 60000 }, () => {
  it("keeps points on eighths of a pixel (so the file and the Studio hold the same points)", () => {
    const m = buildTierMesh({ arm: halves(1366, 768, 501) }, ["arm"], 1366, 768, "extreme");
    for (const v of m.points) expect(v * 8).toBe(Math.round(v * 8));
  });
  it("writes points as 16-bit eighths of a pixel and triangles as 16-bit indices", () => {
    const f = meshOf(sleeveWithPaint())!;
    const d = JSON.parse(meshJson(f));
    for (const t of TIERS) {
      const m = f.tiers[t];
      expect(d.tiers[t].index).toBe(16);
      expect(Buffer.from(d.tiers[t].points, "base64").length).toBe(m.points.length * 2);
      expect(Buffer.from(d.tiers[t].triangles, "base64").length).toBe(m.triangles.length * 2);
    }
  });
});

describe("the preview builds only the tier it shows", { timeout: 60000 }, () => {
  it("builds one tier, once, while the paintings don't change", () => {
    const m = sleeveWithPaint();
    const before = meshBuildCount();
    const a = previewMesh(m, "light");
    expect(meshBuildCount() - before).toBe(1);
    expect(previewMesh({ ...m }, "light")).toBe(a);
    expect(meshBuildCount() - before).toBe(1);
    previewMesh(m, "high");
    expect(meshBuildCount() - before).toBe(2);
  });
});

// the final review's minors: What moves reads the paintings at every tier now (the game draws them there too)
describe("paintingsDrawn", () => {
  it("gives each painted bone's painting, whatever the tier", () => {
    const p = paintingsDrawn(sleeveWithPaint())!;
    expect(Object.keys(p)).toEqual(["bone3"]);
    expect(p.bone3.length).toBe(paintSize(1920, 1080).reduce((a, b) => a * b));
  });
  it("is null for a rig painting nothing", () => {
    expect(paintingsDrawn(fx.testing_after as RigModel)).toBeNull();
  });
});

// a weak machine (Light, Medium) never draws more points than a machine two tiers up draws today (its grid): the
// graphics-card cost that tier already proves (no weak card to time here)
describe("the caps", () => {
  it("keep Light under today's High grid and Medium under today's Ultra grid", () => {
    const grid = (t: TierName) => MESH_TIERS[t].grid[0] * MESH_TIERS[t].grid[1];
    expect(MESH_TIERS.light.cap).toBeLessThanOrEqual(grid("high"));
    expect(MESH_TIERS.medium.cap).toBeLessThanOrEqual(grid("ultra"));
  });
});
