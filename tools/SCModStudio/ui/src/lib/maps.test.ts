// The exact painting at High and up (maps.ts, 1.3 D): each painting sampled at the grid's points (maps.json, what the
// kit loads), the bones mapped, the file's text, and the preview's attribute buffers.
import { describe, expect, it } from "vitest";
import { decodedPaint, MAP_GRIDS, mapAttributes, mappedBones, mapsJson, mapsNotes, mapsOf, paintPull, parseMaps, sampleMap } from "./maps";
import { paintSize, toBase64 } from "./paint";
import type { RigModel } from "./rig";

function painted(bones: string[], size: [number, number] = [1920, 1080], fill = (x: number, y: number) => (x < 240 ? 255 : 0)): RigModel {
  const [pw, ph] = paintSize(size[0], size[1]);
  const a = new Uint8Array(pw * ph);
  for (let j = 0; j < ph; j++) for (let i = 0; i < pw; i++) a[j * pw + i] = fill(i, j);
  return {
    size, root_floor: null, pin: {}, locked: null,
    bones: [{ name: "root", parent: null, px: 0, py: 0, used: [] }, ...bones.map((b) => ({ name: b, parent: "root", px: 0, py: 0, used: [] }))],
    skin: [{ bone: "root", x: 960, y: 540, r: 900, s: null }, ...bones.map((b) => ({ bone: b, x: 0, y: 0, r: 20, s: 0.001 }))],
    paint: Object.fromEntries(bones.map((b) => [b, toBase64(a)])),
  };
}

describe("sampleMap", () => {
  it("samples the painting at each grid point", () => {
    const [pw, ph] = paintSize(1920, 1080);
    const a = new Uint8Array(pw * ph);
    for (let j = 0; j < ph; j++) for (let i = 0; i < 240; i++) a[j * pw + i] = 255;
    const v = sampleMap(a, pw, ph, 1920, 1080, 65, 37);
    expect(v.length).toBe(65 * 37);
    for (let i = 0; i < 65; i++) {
      const x = (i * 1920) / 64;
      if (x < 950) expect(v[10 * 65 + i], `x ${x}`).toBe(255);
      if (x > 975) expect(v[10 * 65 + i], `x ${x}`).toBe(0);
    }
  });

  it("reads the painting's last pixel at the last point (1366 x 768)", () => {
    const [pw, ph] = paintSize(1366, 768);
    const a = new Uint8Array(pw * ph);
    a[pw * ph - 1] = 77;
    expect(sampleMap(a, pw, ph, 1366, 768, 65, 37)[65 * 37 - 1]).toBe(77);
  });
});

describe("mapped bones and the file", () => {
  it("maps the first 16 painted bones in skin order", () => {
    const names = Array.from({ length: 17 }, (_, i) => `b${i}`);
    expect(mappedBones(painted(names))).toEqual(names.slice(0, 16));
    expect(mappedBones(painted([]))).toEqual([]);
  });

  it("writes the three grids, and reads back the same bytes", () => {
    const maps = mapsOf(painted(["arm"]))!;
    expect(Object.keys(maps.grids)).toEqual(MAP_GRIDS.map(([c, r]) => `${c}x${r}`));
    const text = mapsJson(maps);
    expect(JSON.parse(text).format).toBe(1);
    expect(JSON.parse(text).size).toEqual([1920, 1080]);
    const back = parseMaps(text);
    expect(back.grids["97x55"].arm).toEqual(maps.grids["97x55"].arm);
    expect(mapsOf(painted([]))).toBeNull();
  });

  it("names a painted bone with dabs but no painting", () => {
    const m: RigModel = { ...painted(["arm"]), dabs: { arm: [[1, 1, 5, 20]], leg: [[2, 2, 5, 20]] } };
    expect(mapsNotes(m)).toEqual(["leg has no painting here: at High it uses its dabs until it's painted again."]);
  });
});

describe("the preview's buffers and What moves", () => {
  it("puts bone q at a_m(q / 4), component q % 4, as value / 255", () => {
    const m = painted(["arm", "leg"]);
    const maps = mapsOf(m)!;
    const bufs = mapAttributes(maps, "65x37", ["arm", "leg"]);
    expect(bufs.length).toBe(1);
    expect(bufs[0].length).toBe(65 * 37 * 4);
    expect(bufs[0][0]).toBeCloseTo(1, 6);                  // point 0, arm (x 0: painted)
    expect(bufs[0][1]).toBeCloseTo(1, 6);                  // point 0, leg
    expect(bufs[0][64 * 4]).toBeCloseTo(0, 6);             // point 64 (x 1920): not painted
  });

  it("gives a painting's pull at any spot (20 where full)", () => {
    const [pw, ph] = paintSize(1920, 1080);
    const a = new Uint8Array(pw * ph).fill(255);
    expect(paintPull(a, pw, ph, 500, 500)).toBeCloseTo(20, 6);
  });
});

describe("decoded paintings (review of 1.3 D, minor)", () => {
  it("decodes a painting once: the same text gives the same bytes back", () => {
    const text = toBase64(new Uint8Array([1, 2, 3, 250]));
    const a = decodedPaint(text);
    expect(a).toEqual(new Uint8Array([1, 2, 3, 250]));
    expect(decodedPaint(text)).toBe(a);
    expect(decodedPaint(toBase64(new Uint8Array([9])))).not.toBe(a);
  });
});
