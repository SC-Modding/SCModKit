// The PSD reader against files saved by the real Krita and GIMP (fixtures/psd, made by
// tools\SCModKit\check_1_4_5\make_psd_fixtures.py from original pictures; expected.json from the OpenRaster
// layers they were saved from), a Photoshop-layout file built here, and its own writer.
import { createHash } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

import { PsdError, readPsd, writePsd, type Psd } from "./psd";

const fixture = (name: string) => new Uint8Array(readFileSync(new URL(`./fixtures/psd/${name}`, import.meta.url)));
// the .psd fixtures aren't in the public copy (it ships no .psd): their tests skip themselves there
const HAVE = existsSync(new URL("./fixtures/psd/krita_basic.psd", import.meta.url));
const withFiles = it.skipIf(!HAVE);
const expected = HAVE ? JSON.parse(readFileSync(new URL("./fixtures/psd/expected.json", import.meta.url), "utf-8")) : null;

// The RGBA's sha256, a fully clear pixel's colour taken as 0 (programs keep or drop it as they like).
function hashOf(rgba: Uint8ClampedArray): string {
  const d = new Uint8Array(rgba);
  for (let i = 0; i < d.length; i += 4) if (d[i + 3] === 0) d[i] = d[i + 1] = d[i + 2] = 0;
  return createHash("sha256").update(d).digest("hex");
}

function sameAsExpected(psd: Psd, exp: any) {
  expect([psd.width, psd.height]).toEqual([exp.width, exp.height]);
  expect(psd.layers.map((l) => l.name)).toEqual(exp.layers.map((l: any) => l.name));
  expect(psd.layers.map((l) => l.hidden)).toEqual(exp.layers.map((l: any) => l.hidden));
  expect(psd.layers.map((l) => l.box)).toEqual(exp.layers.map((l: any) => l.box));
  psd.layers.forEach((l, i) => {
    const [x0, y0, x1, y1] = l.box;
    expect(l.rgba.length).toBe((x1 - x0) * (y1 - y0) * 4);
    expect(hashOf(l.rgba), l.name).toBe(exp.layers[i].sha256);
    expect(l.kind).toBe("pixels");
  });
}

describe("readPsd", () => {
  withFiles("reads Krita's layers bottom to top", () => {
    sameAsExpected(readPsd(fixture("krita_basic.psd")), expected.basic);
  });

  withFiles("reads GIMP's", () => {
    sameAsExpected(readPsd(fixture("gimp_basic.psd")), expected.basic);
  });

  withFiles("flattens a group", () => {
    const psd = readPsd(fixture("krita_group.psd"));
    sameAsExpected(psd, expected.group);
  });

  withFiles("applies layer opacity to alpha", () => {
    const psd = readPsd(fixture("krita_basic.psd"));
    const torso = psd.layers.find((l) => l.name === "torso shape")!;
    const alphas = new Set<number>();
    for (let i = 3; i < torso.rgba.length; i += 4) alphas.add(torso.rgba[i]);
    expect(Math.max(...alphas)).toBe(128);                          // 255 at 128 of 255
    expect(torso.notes).toEqual([]);
  });

  withFiles("notes a blend mode and draws it as normal", () => {
    const psd = readPsd(fixture("krita_multiply.psd"));
    sameAsExpected(psd, expected.multiply);
    expect(psd.layers[1].notes).toContain("blend mode multiply drawn as normal");
    expect(psd.layers[0].notes).toEqual([]);
  });

  withFiles("refuses 16 bits", () => {
    expect(() => readPsd(fixture("krita_16bit.psd"))).toThrow(PsdError);
    expect(() => readPsd(fixture("krita_16bit.psd"))).toThrow(/16 bits/);
  });

  withFiles("refuses a cut-short file", () => {
    const whole = fixture("krita_basic.psd");
    for (const n of [whole.length >> 1, 30, 100, 2000]) {
      let err: unknown = null;
      try { readPsd(whole.slice(0, n)); } catch (e) { err = e; }
      expect(err, `cut at ${n}`).toBeInstanceOf(PsdError);
    }
  });

  withFiles("refuses what isn't a PSD, and a PSB", () => {
    expect(() => readPsd(new TextEncoder().encode("not a picture at all, just words"))).toThrow(PsdError);
    const psb = fixture("krita_basic.psd").slice();
    psb[5] = 2;
    expect(() => readPsd(psb)).toThrow(/PSB/);
  });

  it("reads what writePsd writes", () => {
    const solid = (w: number, h: number, c: number[]) => {
      const a = new Uint8ClampedArray(w * h * 4);
      for (let i = 0; i < a.length; i += 4) a.set(c, i);
      return a;
    };
    const ramp = new Uint8ClampedArray(10 * 6 * 4);
    for (let i = 0; i < ramp.length; i++) ramp[i] = (i * 7) & 255;
    const layers = [
      { name: "game picture (put it here)", box: [0, 0, 0, 0] as [number, number, number, number], rgba: new Uint8ClampedArray(0) },
      { name: "Ärm", box: [3, 4, 13, 10] as [number, number, number, number], rgba: ramp },
      { name: "torso", box: [0, 0, 32, 24] as [number, number, number, number], rgba: solid(32, 24, [255, 255, 255, 255]) },
    ];
    const psd = readPsd(writePsd(32, 24, layers));
    expect([psd.width, psd.height]).toEqual([32, 24]);
    expect(psd.layers.map((l) => [l.name, l.box, l.hidden, l.kind])).toEqual(
      layers.map((l) => [l.name, l.box, false, "pixels"]));
    psd.layers.forEach((l, i) => expect(Buffer.from(l.rgba).equals(Buffer.from(layers[i].rgba))).toBe(true));
  });

  it("reads a Photoshop-layout file", () => {
    const psd = readPsd(photoshopLayout());
    expect(psd.layers.map((l) => [l.name, l.box, l.hidden])).toEqual([
      ["Background", [0, 0, 4, 3], false],
      ["sleeve", [0, 2, 4, 3], true],                          // its group is hidden
      ["arm", [1, 1, 3, 2], false],
    ]);
    expect(Array.from(psd.layers[2].rgba)).toEqual([10, 20, 30, 255, 40, 50, 60, 128]);
    expect(Array.from(psd.layers[0].rgba.slice(0, 4))).toEqual([1, 2, 3, 255]);
    expect(psd.layers[1].notes).toContain("clipped");
    expect(psd.layers[2].notes).toEqual([]);
  });

  it("applies a group's opacity and a layer's fill opacity to its alpha", () => {
    // the minors before the release (M15): a layer in a group at 128 of 255 drawn at half its alpha (as a lone
    // layer in it is drawn), noted; Photoshop's fill opacity (iOpa) multiplies the alpha exactly as it draws a plain
    // layer, no note needed
    const psd = readPsd(photoshopLayout({ groupOpacity: 128, groupFlags: 0, armFill: 128 }));
    const alpha = (i: number) => Array.from(psd.layers[i].rgba.filter((_, k) => k % 4 === 3));
    expect(psd.layers[1].hidden).toBe(false);
    expect(alpha(1)).toEqual([128, 128, 128, 128]);                     // 255 in a group at 128
    expect(psd.layers[1].notes).toContain("in a group at 50% opacity: its alpha taken down to match");
    expect(alpha(2)).toEqual([128, 64]);                                // 255 and 128, at a fill of 128
    expect(psd.layers[2].notes).toEqual([]);
  });
});

// A file laid out as Photoshop writes it: an image resources block, a negative layer count, 40-byte blending
// ranges, Pascal names padded to 4, luni names, a group as an lsct pair (the "</Layer group>" marker below, the
// folder above with blend "pass"), raw and RLE channels, and the merged image after.
function photoshopLayout(o: { groupOpacity?: number; groupFlags?: number; armFill?: number } = {}): Uint8Array {
  const out: number[] = [];
  const u8 = (v: number) => out.push(v & 255);
  const u16 = (v: number) => { u8(v >> 8); u8(v); };
  const u32 = (v: number) => { u16(v >>> 16); u16(v & 0xffff); };
  const str = (s: string) => { for (const c of s) u8(c.charCodeAt(0)); };
  const into = (arr: number[], f: () => void) => { const before = out.length; f(); return out.splice(before); };

  const W = 4, H = 3;
  str("8BPS"); u16(1); for (let i = 0; i < 6; i++) u8(0); u16(3); u32(H); u32(W); u16(8); u16(3);
  u32(0);                                                        // colour mode data
  const res = into([], () => { str("8BIM"); u16(0x0400); u16(0); u32(2); u16(0); });   // layer state
  u32(res.length); out.push(...res);

  type L = { name: string; box: number[]; ch: [number, number[]][]; flags: number; clip: number; blend: string;
    section?: number; rle?: boolean; opacity?: number; fill?: number };
  const plane = (w: number, h: number, v: number) => Array(w * h).fill(v);
  const layers: L[] = [
    { name: "Background", box: [0, 0, 4, 3], flags: 0, clip: 0, blend: "norm",
      ch: [[0, plane(4, 3, 1)], [1, plane(4, 3, 2)], [2, plane(4, 3, 3)]] },             // no alpha: solid
    { name: "</Layer group>", box: [0, 0, 0, 0], flags: 2, clip: 0, blend: "norm", section: 3,
      ch: [[-1, []], [0, []], [1, []], [2, []]] },
    { name: "sleeve", box: [0, 2, 4, 3], flags: 0, clip: 1, blend: "norm", rle: true,
      ch: [[-1, plane(4, 1, 255)], [0, plane(4, 1, 9)], [1, plane(4, 1, 9)], [2, plane(4, 1, 9)]] },
    { name: "grp", box: [0, 0, 0, 0], flags: o.groupFlags ?? 2, clip: 0, blend: "pass", section: 1, opacity: o.groupOpacity,
      ch: [[-1, []], [0, []], [1, []], [2, []]] },
    { name: "arm", box: [1, 1, 3, 2], flags: 0, clip: 0, blend: "norm", rle: true, fill: o.armFill,
      ch: [[-1, [255, 128]], [0, [10, 40]], [1, [20, 50]], [2, [30, 60]]] },
  ];
  // the group's two markers must enclose the sleeve: Photoshop lists bottom to top, so the marker, the sleeve,
  // then the folder; "arm" sits above the group
  const rle = (row: number[]) => {                               // literal runs only: valid PackBits
    const o: number[] = [];
    for (let i = 0; i < row.length; i += 128) { const part = row.slice(i, i + 128); o.push(part.length - 1, ...part); }
    return o;
  };
  const chData = layers.map((l) => l.ch.map(([, px]) => {
    const w = l.box[2] - l.box[0], h = l.box[3] - l.box[1];
    if (!l.rle || px.length === 0) return [0, 0, ...px];
    const rows: number[][] = [];
    for (let y = 0; y < h; y++) rows.push(rle(px.slice(y * w, y * w + w)));
    return [0, 1, ...rows.flatMap((r) => [r.length >> 8, r.length & 255]), ...rows.flat()];
  }));
  const info = into([], () => {
    u16(0x10000 - layers.length);                                // a negative count
    layers.forEach((l, li) => {
      u32(l.box[1]); u32(l.box[0]); u32(l.box[3]); u32(l.box[2]);
      u16(l.ch.length);
      l.ch.forEach(([id], ci) => { u16(id & 0xffff); u32(chData[li][ci].length); });
      str("8BIM"); str(l.blend); u8(l.opacity ?? 255); u8(l.clip); u8(l.flags); u8(0);
      const extra = into([], () => {
        u32(0);                                                  // no mask
        u32(40); for (let i = 0; i < 40; i++) u8(i < 8 ? 0 : 255); // blending ranges
        const pas = into([], () => { u8(l.name.length); str(l.name); });
        while (pas.length % 4) pas.push(0);
        out.push(...pas);
        str("8BIM"); str("luni"); u32(4 + l.name.length * 2); u32(l.name.length);
        for (const c of l.name) u16(c.charCodeAt(0));
        if (l.section !== undefined) { str("8BIM"); str("lsct"); u32(12); u32(l.section); str("8BIM"); str(l.blend); }
        if (l.fill !== undefined) { str("8BIM"); str("iOpa"); u32(4); u8(l.fill); u8(0); u8(0); u8(0); }   // fill opacity
      });
      u32(extra.length); out.push(...extra);
    });
    chData.flat().forEach((d) => out.push(...d));
  });
  if (info.length % 2) info.push(0);
  const lm = into([], () => { u32(info.length); out.push(...info); u32(0); });
  u32(lm.length); out.push(...lm);
  u16(0);                                                        // the merged image, raw
  for (let c = 0; c < 3; c++) for (let i = 0; i < W * H; i++) u8(c + 1);
  return new Uint8Array(out);
}
