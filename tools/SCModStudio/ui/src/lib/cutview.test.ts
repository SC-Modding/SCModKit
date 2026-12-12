// What the preview draws for a cut rig (stage 2): the base and parts from the model's paintings and fills, with the
// kit's fallbacks.
import { describe, expect, it } from "vitest";

import { cutPictures } from "./cuts";
import { cutView } from "./cutview";
import { toBase64 } from "./paint";
import type { RigModel } from "./rig";

function painting(x0: number, y0: number, x1: number, y1: number): Uint8Array {
  const p = new Uint8Array(100);
  for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) p[y * 10 + x] = 255;
  return p;
}

const picture = { width: 40, height: 40, data: new Uint8ClampedArray(40 * 40 * 4).map((_, i) => (i % 4 === 3 ? 255 : (i * 7) % 256)) };

function model(): RigModel {
  return {
    size: [40, 40],
    bones: [{ name: "root", parent: null, px: 20, py: 20, used: [] }, { name: "arm", parent: "root", px: 30, py: 20, used: [] },
            { name: "leg", parent: "root", px: 10, py: 30, used: [] }],
    skin: [{ bone: "root", x: 20, y: 20, r: 10, s: null }, { bone: "arm", x: 30, y: 20, r: 5, s: null },
           { bone: "leg", x: 10, y: 30, r: 5, s: null }],
    root_floor: null, pin: {}, locked: null,
    paint: { arm: toBase64(painting(6, 4, 9, 7)), root: toBase64(painting(1, 1, 3, 3)) },
    cuts: { bones: { arm: {}, root: {}, leg: {} } },
  };
}

describe("cutView", () => {
  it("leaves out the cut bones and keeps the skin's order", () => {
    const v = cutView(model(), picture, {}, "pic.png")!;
    expect(v.leaveOut).toEqual(["arm"]);                         // root holds the rest; leg has no painting
    expect(v.parts.map((p) => p.bone)).toEqual(["arm"]);
    const want = cutPictures(picture.data, 40, 40, [{ bone: "arm", paint: painting(6, 4, 9, 7), pw: 10, ph: 10, fill: null }]);
    expect(Buffer.from(v.base.data).equals(Buffer.from(want.base))).toBe(true);
    expect(Buffer.from(v.parts[0].picture.data).equals(Buffer.from(want.parts[0].rgba))).toBe(true);
    expect([v.base.width, v.base.height]).toEqual([40, 40]);
  });

  it("falls back like the kit", () => {
    expect(cutView({ ...model(), cuts: null }, picture, {}, "pic.png")).toBeNull();
    expect(cutView({ ...model(), cuts: { bones: { leg: {} } } }, picture, {}, "pic.png")).toBeNull();
    expect(cutView(model(), { ...picture, width: 20 }, {}, "pic.png")).toBeNull();             // not the rig's size
    expect(cutView({ ...model(), cuts: { ...model().cuts!, skip: ["pic.png"] } }, picture, {}, "pic.png")).toBeNull();   // left uncut (1.4.5)
    expect(cutView({ ...model(), paint: { arm: toBase64(new Uint8Array(100)) } }, picture, {}, "pic.png")).toBeNull();   // nothing painted
  });

  it("uses a prepared fill where given", () => {
    const m = { ...model(), cuts: { bones: { arm: {} }, fills: { "pic.png": { arm: { fill: "fill/pic/arm.png", at: [20, 12] as [number, number] } } } } };
    const fill = { width: 20, height: 20, data: new Uint8ClampedArray(20 * 20 * 4).fill(200) };
    const v = cutView(m, picture, { arm: fill }, "pic.png")!;
    // (1.4.5) another picture's fill isn't this one's: the built-in fill here
    const other = cutView(m, picture, { arm: fill }, "legs.png")!;
    expect(Buffer.from(other.base.data).equals(Buffer.from(cutView(model(), picture, {}, "legs.png")!.base.data))).toBe(true);
    const want = cutPictures(picture.data, 40, 40, [{ bone: "arm", paint: painting(6, 4, 9, 7), pw: 10, ph: 10,
                                                      fill: { rgba: fill.data, w: 20, h: 20, x: 20, y: 12 } }]);
    expect(Buffer.from(v.base.data).equals(Buffer.from(want.base))).toBe(true);
    const noFile = cutView(m, picture, { arm: null }, "pic.png")!;                    // the file not there: built-in
    expect(Buffer.from(noFile.base.data).equals(Buffer.from(cutView(model(), picture, {}, "pic.png")!.base.data))).toBe(true);
  });
});
