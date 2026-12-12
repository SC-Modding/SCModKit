// AI fill (stage 2): what the window sends ComfyUI (the picture around the hole over green, the hole pre-filled, scaled
// 1.25 times to a multiple of 8; the mask grown and softened) and how its picture comes back into the hole.
import { describe, expect, it } from "vitest";

import { aiInputs, aiPlace } from "./aifill";
import type { Box } from "./cuts";

const W = 64, H = 64;
const box: Box = [20, 20, 40, 44];
const [bw, bh] = [box[2] - box[0], box[3] - box[1]];
const picture = { width: W, height: H, data: new Uint8ClampedArray(W * H * 4).map((_, i) => (i % 4 === 3 ? (i >> 2) % 2 ? 255 : 0 : 90)) };
// the hole: the box's middle (x 24-35, y 24-39); the start: the built-in fill, solid on the left half, see-through right
const hole = new Uint8ClampedArray(bw * bh * 4);
const start = new Uint8ClampedArray(bw * bh * 4);
for (let y = 0; y < bh; y++) for (let x = 0; x < bw; x++) {
  const i = (y * bw + x) * 4, inside = x >= 4 && x < 16 && y >= 4 && y < 20;
  hole.set([255, 255, 255, inside ? 255 : 0], i);
  start.set(inside ? (x < 10 ? [200, 100, 50, 255] : [0, 0, 0, 0]) : [0, 0, 0, 0], i);
}

describe("aiInputs", () => {
  it("sends the crop at least 1024 px on its short side, a multiple of 8 (SDXL draws garbage much smaller)", () => {
    const { crop, mask, place } = aiInputs(picture, box, start, hole);
    // the crop: the box grown by half its larger side (12), clipped: x 8-52, y 8-56 (44 x 48), scaled to 1024 x 1117
    expect([place.x, place.y, place.w, place.h]).toEqual([8, 8, 44, 48]);
    expect([crop.width, crop.height]).toEqual([1024, 1120]);
    expect([place.sw, place.sh]).toEqual([1024, 1120]);
    expect([mask.width, mask.height]).toEqual([1024, 1120]);
    let clear = 0;                                                                      // opaque, over green
    for (let i = 3; i < crop.data.length; i += 4) if (crop.data[i] !== 255) clear++;
    expect(clear).toBe(0);
  });

  it("puts the picture over green (keyed out of what comes back) and pre-fills the hole", () => {
    const { crop, place } = aiInputs({ ...picture, data: new Uint8ClampedArray(W * H * 4) }, box, start, hole);
    // a see-through picture over green: green far from the hole
    const corner = 0;
    expect([...crop.data.subarray(corner, corner + 3)]).toEqual([0, 255, 0]);
    // the hole's solid half shows the built-in fill's colour at the crop's middle-left of the hole (scaled)
    const sx = Math.round((26 - place.x) * place.sw / place.w), sy = Math.round((30 - place.y) * place.sh / place.h);
    const j = (sy * place.sw + sx) * 4;
    expect(Math.abs(crop.data[j] - 200)).toBeLessThan(30);
  });

  it("grows and softens the mask: white in the hole, fading out past its edge", () => {
    const { mask, place } = aiInputs(picture, box, start, hole);
    const at = (x: number, y: number) => mask.data[(Math.round((y - place.y) * place.sh / place.h) * place.sw + Math.round((x - place.x) * place.sw / place.w)) * 4];
    expect(at(30, 32)).toBeGreaterThan(240);            // the hole's middle
    expect(at(22, 32)).toBeGreaterThan(80);             // 2 px out: grown
    expect(at(9, 9)).toBeLessThan(10);                  // far out
  });
});

describe("aiPlace", () => {
  it("takes the see-through from the AI's picture: its green keyed out, only inside the hole", () => {
    // (not the built-in fill's alpha, which kept a blurry blob wherever the built-in fill was solid)
    const { place } = aiInputs(picture, box, start, hole);
    const data = new Uint8ClampedArray(place.sw * place.sh * 4);
    for (let i = 0; i < place.sw * place.sh; i++) data.set((i % place.sw) < place.sw / 2 ? [0, 255, 0, 255] : [150, 150, 150, 255], 4 * i);
    const out = aiPlace({ width: place.sw, height: place.sh, data }, place, hole);
    expect(out.length).toBe(bw * bh * 4);
    let drawn = 0;
    for (let y = 0; y < bh; y++) for (let x = 0; x < bw; x++) {
      const i = (y * bw + x) * 4, px = [...out.subarray(i, i + 4)];
      if (!hole[i + 3]) expect(px).toEqual([0, 0, 0, 0]);
      else if (px[3]) { drawn++; expect(px).toEqual([150, 150, 150, 255]); }
    }
    expect(drawn).toBeGreaterThan(0);
    expect(drawn).toBeLessThan(12 * 16);                          // the green half keyed out
  });

  it("a half-green edge goes half see-through, its colour kept with the green taken out, never pushed to magenta", () => {
    const { place } = aiInputs(picture, box, start, hole);
    const data = new Uint8ClampedArray(place.sw * place.sh * 4);
    for (let i = 0; i < place.sw * place.sh; i++) data.set([60, 200, 90, 255], 4 * i);
    const out = aiPlace({ width: place.sw, height: place.sh, data }, place, hole);
    const i = (6 * bw + 6) * 4;
    // greenness 110: a = 1 - (110 - 40) / 80 = 0.125 (32); the colour its own, green clamped to its blue: 60, 90, 90
    expect([...out.subarray(i, i + 4)]).toEqual([60, 90, 90, 32]);
  });

  it("takes the green tint out of what it keeps (a dark green shade of the background is no green line)", () => {
    const { place } = aiInputs(picture, box, start, hole);
    const data = new Uint8ClampedArray(place.sw * place.sh * 4);
    for (let i = 0; i < place.sw * place.sh; i++) data.set([20, 50, 25, 255], 4 * i);     // greenness 25: kept, solid
    const out = aiPlace({ width: place.sw, height: place.sh, data }, place, hole);
    const i = (6 * bw + 6) * 4;
    expect([...out.subarray(i, i + 4)]).toEqual([20, 25, 25, 255]);                      // green no more than red or blue
  });
});

describe("aiFillJob (the final review: a fill keeps the bone and rig it started on)", () => {
  it("writes for the bone and folder it started with, though the panel moved on while ComfyUI drew", async () => {
    const { aiFillJob } = await import("./aifill");
    const now = { bone: "bone3", folder: "C:/rigs/a", picture: "images/x/hero_0.png" };
    let answer!: (v: unknown) => void;
    const writes: unknown[] = [];
    const W = 64, H = 64;
    const paint = new Uint8Array(16 * 16);
    for (let y = 5; y < 10; y++) for (let x = 5; x < 10; x++) paint[y * 16 + x] = 255;
    const { toBase64 } = await import("./paint");
    const model = { size: [W, H], bones: [], skin: [{ bone: "root", x: 0, y: 0, r: 1, s: null }, { bone: "bone3", x: 30, y: 30, r: 5, s: null }],
                    root_floor: null, pin: {}, locked: null, paint: { bone3: toBase64(paint) } } as never;
    const job = aiFillJob(
      { get bone() { return now.bone; }, get folder() { return now.folder; }, get model() { return model; }, get url() { return "u"; },
        get picture() { return now.picture; },
        address: "http://x", checkpoint: "c", words: "", seed: 5 },
      {
        pixelsOf: async () => ({ width: W, height: H, data: new Uint8ClampedArray(W * H * 4).fill(255) }),
        pngB64: async () => "AAAA",
        pixelsOfBytes: async () => ({ width: 8, height: 8, data: new Uint8ClampedArray(8 * 8 * 4).fill(100) }),
        rigAiFill: () => new Promise((r) => (answer = r)) as never,
        rigFillWrite: async (...a: unknown[]) => { writes.push(a); return { ok: true, value: null } as never; },
      });
    await new Promise((r) => setTimeout(r, 0));
    now.bone = "bone9";                                 // another bone picked, another rig opened, meanwhile
    now.folder = "C:/rigs/b";
    now.picture = "images/x/legs_1.png";
    answer({ ok: true, value: { png_b64: "AAAA", seed: 5 } });
    const out = await job;
    expect(out).toMatchObject({ ok: true, folder: "C:/rigs/a", picture: "images/x/hero_0.png", bone: "bone3",
                                entry: { fill: "fill/hero_0/bone3.png" } });
    expect((writes[0] as unknown[]).slice(0, 2)).toEqual(["C:/rigs/a", "hero_0/bone3.png"]);
  });
});
