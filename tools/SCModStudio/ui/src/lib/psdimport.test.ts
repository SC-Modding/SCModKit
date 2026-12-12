// Bring in a PSD (rigs 1.4.5 part 2): a modder's layers over the game's picture become pieces, their art and fills;
// a starting PSD holds no art. Pure: psd.ts's reader on one side, the rig model (rig.ts) on the other.
import { existsSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

import { readPsd, writePsd, type Box, type Psd, type PsdLayer } from "./psd";
import { applyImport, checkRows, importRows, startingPsd, type ImportRow } from "./psdimport";
import { piecesOf, type RigModel } from "./rig";

const PIC = "images/scenes/rite/body.png";

function model(over: Partial<RigModel> = {}): RigModel {
  return {
    size: [64, 48],
    bones: [{ name: "root", parent: null, px: 32, py: 24, used: [] }, { name: "arm", parent: "root", px: 20, py: 12, used: [] },
            { name: "hand", parent: "arm", px: 10, py: 10, used: [] }],
    skin: [{ bone: "root", x: 32, y: 24, r: 30, s: null }, { bone: "arm", x: 20, y: 12, r: 10, s: null },
           { bone: "hand", x: 10, y: 10, r: 5, s: null }],
    root_floor: null, pin: {}, locked: null,
    ...over,
  };
}

function layer(name: string, box: Box, px: (x: number, y: number) => number[], extra: Partial<PsdLayer> = {}): PsdLayer {
  const w = box[2] - box[0], h = box[3] - box[1];
  const rgba = new Uint8ClampedArray(w * h * 4);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) rgba.set(px(x + box[0], y + box[1]), (y * w + x) * 4);
  return { name, hidden: false, box, rgba, notes: [], kind: "pixels", ...extra };
}

const solid = (c: number[]) => () => c;
function psdOf(layers: PsdLayer[], w = 64, h = 48): Psd {
  return { width: w, height: h, layers: [layer("Background", [0, 0, w, h], solid([9, 9, 9, 255])), ...layers] };
}

describe("importRows", () => {
  it("guesses roles from names", () => {
    const psd = psdOf([
      layer("arm", [10, 8, 30, 20], solid([200, 0, 0, 255])),
      layer("torso shape", [20, 10, 40, 30], solid([0, 0, 0, 255])),
      layer("arm fill", [10, 8, 30, 20], solid([5, 6, 7, 255])),
      layer("hidden one", [0, 0, 4, 4], solid([1, 1, 1, 255]), { hidden: true }),
      layer("Shade", [0, 0, 8, 8], solid([1, 1, 1, 255]), { notes: ["blend mode multiply drawn as normal"] }),
      layer("Levels", [0, 0, 0, 0], solid([0, 0, 0, 0]), { kind: "adjust" }),
    ]);
    const rows = importRows(psd, model({ paint: { arm: "AAAA" } }), PIC) as ImportRow[];
    expect(rows.map((r) => [r.layer, r.layerName, r.role, r.piece, r.bone])).toEqual([
      [0, "Background", "out", "background", null],                 // the game's picture painted over: left out
      [1, "arm", "art", "arm", "arm"],                              // a bone of its name
      [2, "torso shape", "shape", "torso", null],
      [3, "arm fill", "fill", "arm", null],
      [4, "hidden one", "out", "hidden_one", null],
      [5, "Shade", "art", "shade", null],
      [6, "Levels", "out", "levels", null],
    ]);
    expect(rows[5].notes).toEqual(["blend mode multiply drawn as normal"]);
    expect(rows[6].notes).toContain("an adjustment layer: left out");
  });

  it("importRows names messy layers safely", () => {
    const psd = psdOf(["Layer 3", "Arm (copy)", "Ärm", "arm", "arm", "3D bits", "!!!", "arm shape"].map((n, i) =>
      layer(n, [i, 0, i + 2, 2], solid([1, 2, 3, 255]))));
    const rows = importRows(psd, model(), PIC) as ImportRow[];
    expect(rows.slice(1).map((r) => [r.layerName, r.piece])).toEqual([
      ["Layer 3", "layer_3"], ["Arm (copy)", "arm_copy"], ["Ärm", "arm"], ["arm", "arm_2"], ["arm", "arm_3"],
      ["3D bits", "piece_3d_bits"], ["!!!", "piece"], ["arm shape", "arm"]]);
    for (const r of rows) expect(r.piece).toMatch(/^[a-z][a-z0-9_]*$/);
  });

  it("refuses a PSD of another size", () => {
    const got = importRows(psdOf([], 80, 48), model(), PIC);
    expect(got).toEqual({ refused: expect.stringContaining("80 x 48") });
    expect((got as { refused: string }).refused).toContain("64 x 48");
  });
});

describe("applyImport", () => {
  const red = solid([200, 0, 0, 255]);

  it("art cropped with at", () => {
    // the arm drawn 20 x 12 at (10, 8), see-through round it in a layer the whole canvas's size
    const psd = psdOf([layer("arm", [0, 0, 64, 48], (x, y) => (x >= 10 && x < 30 && y >= 8 && y < 20 ? [200, 0, 0, 255] : [0, 0, 0, 0])),
                       layer("arm fill", [8, 6, 12, 10], solid([5, 6, 7, 255]))]);
    const m = model({ paint: { arm: "AAAA" } });
    const { model: out, files } = applyImport(m, PIC, importRows(psd, m, PIC) as ImportRow[], psd);
    const arm = piecesOf(out).find((p) => p.name === "arm")!;
    expect(arm).toEqual({ name: "arm", bone: "arm", art: { [PIC]: { file: "art/body/arm.png", at: [10, 8] } } });
    const art = files.find((f) => f.name === "art/body/arm.png")!;
    expect([art.w, art.h]).toEqual([20, 12]);
    expect(Array.from(art.rgba.subarray(0, 4))).toEqual([200, 0, 0, 255]);
    expect(out.cuts!.fills![PIC].arm).toEqual({ fill: "fill/body/arm.png", at: [8, 6] });
    expect(files.find((f) => f.name === "fill/body/arm.png")!.w).toBe(4);
    expect(files.some((f) => f.name.includes("background"))).toBe(false);
  });

  it("a bone-less art piece gets its coverage as its shape; a shape layer is the picture's size", () => {
    const psd = psdOf([layer("cape", [2, 2, 6, 6], red), layer("torso shape", [20, 10, 40, 30], solid([0, 0, 0, 255]))]);
    const m = model();
    const { model: out, files } = applyImport(m, PIC, importRows(psd, m, PIC) as ImportRow[], psd);
    expect(piecesOf(out)).toEqual([
      { name: "cape", shape: "piece/cape.png", art: { [PIC]: { file: "art/body/cape.png", at: [2, 2] } } },
      { name: "torso", shape: "piece/torso.png" }]);
    const torso = files.find((f) => f.name === "piece/torso.png")!;
    expect([torso.w, torso.h]).toEqual([64, 48]);
    expect(Array.from(torso.rgba.subarray((15 * 64 + 25) * 4, (15 * 64 + 25) * 4 + 4))).toEqual([255, 255, 255, 255]);
    expect(Array.from(torso.rgba.subarray(0, 4))).toEqual([255, 255, 255, 0]);
  });

  it("order follows the PSD", () => {
    const m = model({ paint: { arm: "AAAA", hand: "AAAA" },
                      cuts: { pieces: [{ name: "hand", bone: "hand" }, { name: "belt", shape: "piece/belt.png" }, { name: "arm", bone: "arm" }] } });
    const psd = psdOf([layer("arm", [0, 0, 4, 4], red), layer("hand", [0, 0, 4, 4], red), layer("glove", [0, 0, 4, 4], red)]);
    const { model: out } = applyImport(m, PIC, importRows(psd, m, PIC) as ImportRow[], psd);
    // the PSD's arm, hand, glove bottom to top; the belt it doesn't name keeps its place after the hand before it
    expect(piecesOf(out).map((p) => p.name)).toEqual(["arm", "hand", "belt", "glove"]);
  });

  it("re-import keeps pieces it doesn't name", () => {
    const m = model({ paint: { arm: "AAAA" } });
    const first = psdOf([layer("arm", [0, 0, 4, 4], red), layer("torso shape", [0, 0, 8, 8], red)]);
    const once = applyImport(m, PIC, importRows(first, m, PIC) as ImportRow[], first).model;
    // the arm layer renamed "sleeve" and the torso layer gone: the torso stays with its file, the sleeve comes in new
    const again = psdOf([layer("sleeve", [0, 0, 4, 4], red)]);
    const { model: out, files } = applyImport(once, PIC, importRows(again, once, PIC) as ImportRow[], again);
    expect(piecesOf(out).map((p) => [p.name, p.shape ?? null])).toEqual([["arm", null], ["torso", "piece/torso.png"], ["sleeve", "piece/sleeve.png"]]);
    expect(piecesOf(out)[0].art).toEqual(piecesOf(once)[0].art);
    expect(files.map((f) => f.name).sort()).toEqual(["art/body/sleeve.png", "piece/sleeve.png"]);
  });

  it("the rows as changed before bringing it in", () => {
    const m = model({ paint: { arm: "AAAA" } });
    const psd = psdOf([layer("bits", [0, 0, 4, 4], red), layer("arm", [0, 0, 4, 4], red)]);
    const rows = (importRows(psd, m, PIC) as ImportRow[]).map((r) => (r.layerName === "bits" ? { ...r, role: "out" as const } :
      r.layerName === "arm" ? { ...r, piece: "sleeve", bone: "arm" } : r));
    const { model: out } = applyImport(m, PIC, rows, psd);
    expect(piecesOf(out).map((p) => [p.name, p.bone])).toEqual([["sleeve", "arm"]]);
  });
});

describe("the final review's fixes", () => {
  const red = solid([200, 0, 0, 255]);

  it("re-import keeps the bone picked for a piece", () => {
    // I2: a piece given the bone arm in the Pieces list keeps it when a PSD naming it comes in again
    const m = model({ paint: { arm: "AAAA" }, cuts: { pieces: [{ name: "sleeve", bone: "arm" }] } });
    const psd = psdOf([layer("sleeve", [0, 0, 4, 4], red)]);
    const rows = importRows(psd, m, PIC) as ImportRow[];
    expect(rows[1].bone).toBe("arm");
    const { model: out, files } = applyImport(m, PIC, rows, psd);
    expect(piecesOf(out)).toEqual([{ name: "sleeve", bone: "arm", art: { [PIC]: { file: "art/body/sleeve.png", at: [0, 0] } } }]);
    expect(files.map((f) => f.name)).toEqual(["art/body/sleeve.png"]);
  });

  it("a shape row guesses its bone, and keeps it", () => {
    // I4: "arm shape" alone: the piece arm, shaped by its layer, bending with the bone arm
    const m = model({ paint: { arm: "AAAA" } });
    const psd = psdOf([layer("arm shape", [0, 0, 8, 8], red)]);
    const rows = importRows(psd, m, PIC) as ImportRow[];
    expect(rows.map((r) => [r.role, r.piece, r.bone])).toEqual([["out", "background", null], ["shape", "arm", "arm"]]);
    expect(piecesOf(applyImport(m, PIC, rows, psd).model)).toEqual([{ name: "arm", bone: "arm", shape: "piece/arm.png" }]);
  });

  it("guesses only a painted bone, and says so", () => {
    // I3: a rig of circles only: "arm" comes in without a bone (it would be left out of the save), with a note
    const m = model();
    const psd = psdOf([layer("arm", [0, 0, 4, 4], red)]);
    const rows = importRows(psd, m, PIC) as ImportRow[];
    expect(rows[1].bone).toBeNull();
    expect(rows[1].notes.join()).toContain("arm isn't painted");
  });
});

describe("startingPsd", () => {
  it("starting PSD has no picture pixels", () => {
    const paint = new Uint8Array(16 * 12);
    for (let y = 2; y < 5; y++) for (let x = 3; x < 6; x++) paint[y * 16 + x] = 255;
    const mask = { width: 64, height: 48, data: new Uint8ClampedArray(64 * 48 * 4).map((_, i) => (i % 4 === 3 && i < 4 * 64 * 10 ? 255 : 0)) };
    const m = model({ cuts: { pieces: [{ name: "torso", shape: "piece/torso.png" }, { name: "arm", bone: "arm" }] } });
    const psd = readPsd(startingPsd(m, PIC, { arm: paint }, { torso: mask }));
    expect([psd.width, psd.height]).toEqual([64, 48]);
    expect(psd.layers.map((l) => [l.name, l.hidden])).toEqual([
      ["game picture (put it here)", false], ["torso shape", true], ["torso", false], ["arm shape", true], ["arm", false]]);
    for (const l of psd.layers) {
      for (let i = 0; i < l.rgba.length; i += 4) {
        if (l.rgba[i + 3]) expect(Array.from(l.rgba.subarray(i, i + 3))).toEqual([255, 255, 255]);
      }
    }
    expect(psd.layers[3].rgba.some((v, i) => i % 4 === 3 && v > 0)).toBe(true);     // the arm's painting, as a shape
    expect(psd.layers[0].rgba.length).toBe(0);
    // it comes back in as nothing: every layer empty or hidden, the bottom one left out
    const rows = importRows(psd, m, PIC) as ImportRow[];
    expect(rows.filter((r) => r.role !== "out").map((r) => r.layerName)).toEqual(["torso", "arm"]);
    expect(applyImport(m, PIC, rows, psd).files).toEqual([]);
  });
});

// its .psd fixture isn't in the public copy (it ships no .psd): skipped there
describe.skipIf(!existsSync(new URL("./fixtures/psd/krita_basic.psd", import.meta.url)))("a PSD saved by Krita", () => {
  it("comes in as pieces", () => {
    const psd = readPsd(new Uint8Array(readFileSync(new URL("./fixtures/psd/krita_basic.psd", import.meta.url))));
    const m = model({ paint: { arm: "AAAA" } });
    const rows = importRows(psd, m, PIC) as ImportRow[];
    expect(rows.map((r) => [r.layerName, r.role, r.piece])).toEqual([
      ["background", "out", "background"], ["arm", "art", "arm"], ["torso shape", "shape", "torso"], ["hidden one", "out", "hidden_one"]]);
    const { files } = applyImport(m, PIC, rows, psd);
    expect(files.map((f) => [f.name, f.w, f.h])).toEqual([["art/body/arm.png", 20, 12], ["piece/torso.png", 64, 48]]);
    expect(writePsd).toBeTypeOf("function");
  });
});

describe("the minors before the release", () => {
  const red = solid([200, 0, 0, 255]);

  it("a layer over the whole picture is left out", () => {
    // M16: the game's picture pasted above "Background" (clear in places, but reaching every edge) isn't a piece
    const game = layer("Layer 2", [0, 0, 64, 48], (x, y) => (x > 50 && y < 10 ? [0, 0, 0, 0] : [9, 9, 9, 255]));
    const rows = importRows(psdOf([game, layer("arm", [10, 8, 30, 20], red)]), model({ paint: { arm: "AAAA" } }), PIC) as ImportRow[];
    expect(rows.map((r) => [r.layerName, r.role])).toEqual([["Background", "out"], ["Layer 2", "out"], ["arm", "art"]]);
    expect(rows[1].notes.join()).toContain("the whole picture");
  });

  it("re-import remakes a bone-less piece's shape from its new art", () => {
    // M10: the cape drawn again elsewhere: its shape (its art's coverage) follows
    const m = model();
    const first = psdOf([layer("cape", [2, 2, 6, 6], red)]);
    const once = applyImport(m, PIC, importRows(first, m, PIC) as ImportRow[], first).model;
    const again = psdOf([layer("cape", [10, 10, 20, 20], red)]);
    const { files } = applyImport(once, PIC, importRows(again, once, PIC) as ImportRow[], again);
    const shape = files.find((f) => f.name === "piece/cape.png")!;
    const a = (x: number, y: number) => shape.rgba[(y * 64 + x) * 4 + 3];
    expect([a(15, 15), a(3, 3)]).toEqual([255, 0]);
  });

  it("Bring it in checks the rows again", () => {
    // M9: two rows of one role for one piece, or a fill for no piece, are refused in plain words; fill rows come in
    // unique, as art and shape rows do
    const m = model({ paint: { arm: "AAAA" } });
    const psd = psdOf([layer("arm", [0, 0, 4, 4], red), layer("sleeve", [0, 0, 4, 4], red), layer("arm fill", [0, 0, 4, 4], red),
                       layer("arm fill", [4, 4, 8, 8], red)]);
    const rows = importRows(psd, m, PIC) as ImportRow[];
    expect(rows.filter((r) => r.role === "fill").map((r) => r.piece)).toEqual(["arm", "arm_2"]);
    expect(checkRows(rows.map((r) => (r.layer === 4 ? { ...r, role: "out" as const } : r)), m)).toBeNull();
    expect(checkRows(rows, m)).toContain("arm_2");                         // a fill for a piece nobody brings
    const twice = rows.map((r) => (r.layerName === "sleeve" ? { ...r, piece: "arm" } : r.layer === 4 ? { ...r, role: "out" as const } : r));
    const said = checkRows(twice, m)!;
    expect(said).toContain('"arm" and "sleeve"');
    expect(said).toContain("art");
    expect(checkRows(rows.map((r) => (r.layer >= 3 ? { ...r, role: "out" as const } : r)), m)).toBeNull();
  });
});
