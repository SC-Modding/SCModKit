// The cut maths (rigs stage 2) in TypeScript against the kit's own, byte for byte (fixtures/cuts.json, written by
// sidecar/cuts_fixture.py from scrig_core.kitmath): the cut's box and alpha, the push-pull fill, the base and parts.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

import { artMask, cutAlpha, cutBox, cutPictures, fillHole, shapeBox, type CutIn } from "./cuts";

const fx = JSON.parse(readFileSync(new URL("./fixtures/cuts.json", import.meta.url), "utf-8"));
const bytes = (s: string) => new Uint8Array(Buffer.from(s, "base64"));
const rgbaOf = (s: string) => new Uint8ClampedArray(Buffer.from(s, "base64"));
const same = (a: ArrayLike<number>, b: ArrayLike<number>) => expect(Buffer.from(a as Uint8Array).equals(Buffer.from(b as Uint8Array))).toBe(true);

describe("the cut maths matches the kit's", () => {
  for (const c of fx.cases) {
    const cuts = c.cuts.map((x: any) => ({
      bone: x.bone, paint: bytes(x.paint), pw: c.pw, ph: c.ph,
      fill: x.fill && { rgba: rgbaOf(x.fill.rgba), w: x.fill.w, h: x.fill.h, x: x.fill.x, y: x.fill.y },
    }));
    const ins: CutIn[] = cuts.map((x: any) => ({ name: x.bone, shape: { kind: "paint", data: x.paint, w: x.pw, h: x.ph }, fill: x.fill }));
    it(`${c.name}: the cut's box, with and without a margin`, () => {
      cuts.forEach((cut: any, i: number) => {
        expect(cutBox(cut.paint, c.pw, c.ph, c.w, c.h)).toEqual(c.boxes[i]);
        expect(cutBox(cut.paint, c.pw, c.ph, c.w, c.h, 5)).toEqual(c.boxes_m5[i]);
      });
    });
    it(`${c.name}: the cut's alpha`, () => {
      cuts.forEach((cut: any, i: number) => same(cutAlpha(cut.paint, c.pw, c.ph, c.boxes[i]), bytes(c.alphas[i])));
    });
    it(`${c.name}: the base and the parts`, () => {
      const out = cutPictures(rgbaOf(c.rgba), c.w, c.h, ins);
      same(out.base, bytes(c.base));
      expect(out.parts.map((p) => [p.name, p.box])).toEqual(c.parts.map((p: any) => [p.bone, p.box]));
      out.parts.forEach((p, i) => same(p.rgba, bytes(c.parts[i].rgba)));
    });
  }

  it("the fill of an odd-sized box", () => {
    const f = fx.fill;
    same(fillHole(rgbaOf(f.rgba), f.w, f.h, bytes(f.hole)), bytes(f.out));
  });

  it("the fill of a hole in a half-clear shadow", () => {
    const f = fx.fill_soft;
    same(fillHole(rgbaOf(f.rgba), f.w, f.h, bytes(f.hole)), bytes(f.out));
  });

  // 1.4.5 part 2: pieces with a mask for a shape, or art of their own on the picture
  for (const c of fx.pieces) {
    it(`pieces cut byte for byte as the kit: ${c.name}`, () => {
      const ins: CutIn[] = c.cuts.map((x: any) => ({
        name: x.name,
        shape: { kind: x.shape.kind, data: bytes(x.shape.data), w: x.shape.w, h: x.shape.h },
        fill: x.fill && { rgba: rgbaOf(x.fill.rgba), w: x.fill.w, h: x.fill.h, x: x.fill.x, y: x.fill.y },
        art: x.art && { rgba: rgbaOf(x.art.rgba), w: x.art.w, h: x.art.h, x: x.art.x, y: x.art.y },
      }));
      ins.forEach((x, i) => {
        expect(shapeBox(x.shape, c.w, c.h)).toEqual(c.boxes[i]);
        if (x.art) same(artMask(x.art, c.w, c.h).data, x.shape.data);    // the art's shape is its mask, placed
      });
      const out = cutPictures(rgbaOf(c.rgba), c.w, c.h, ins);
      same(out.base, bytes(c.base));
      expect(out.parts.map((p) => [p.name, p.box])).toEqual(c.parts.map((p: any) => [p.name, p.box]));
      out.parts.forEach((p, i) => same(p.rgba, bytes(c.parts[i].rgba)));
    });
  }

  it("an empty painting has no box", () => {
    expect(cutBox(new Uint8Array(100), 10, 10, 40, 40)).toBeNull();
  });
});
