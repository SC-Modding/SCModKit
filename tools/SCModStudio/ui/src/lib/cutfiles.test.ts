// Export the hole (stage 2): the hole's shape and the box with the built-in fill, as the game would draw it, for a
// paint program; on the hard-painted sleeve of the mesh step's fixtures.
import { describe, expect, it } from "vitest";

import { cutAlpha, cutBox, cutPictures } from "./cuts";
import { fillStale, holeFiles, softPainting } from "./cutfiles";
import { fromBase64, paintSize } from "./paint";
import { sleeveHard } from "./fixtures/meshRigs";

describe("holeFiles", () => {
  const { model } = sleeveHard();
  const [W, H] = model.size;
  const [pw, ph] = paintSize(W, H);
  const paint = fromBase64(model.paint!.bone3);
  const picture = { width: W, height: H, data: new Uint8ClampedArray(W * H * 4).map((_, i) => (i % 4 === 3 ? 255 : (i >> 4) % 256)) };

  it("the box, the hole and the start picture", () => {
    const f = holeFiles(picture, { ...model, cuts: { bones: { bone3: {} } } }, "bone3")!;
    const box = cutBox(paint, pw, ph, W, H)!;
    expect(f.box).toEqual(box);
    const [bw, bh] = [box[2] - box[0], box[3] - box[1]];
    const alpha = cutAlpha(paint, pw, ph, box);
    expect(f.hole.length).toBe(bw * bh * 4);
    for (let i = 0; i < bw * bh; i++) {
      expect([f.hole[4 * i], f.hole[4 * i + 1], f.hole[4 * i + 2], f.hole[4 * i + 3]]).toEqual([255, 255, 255, alpha[i] ? 255 : 0]);
    }
    const base = cutPictures(picture.data, W, H, [{ name: "bone3", shape: { kind: "paint", data: paint, w: pw, h: ph }, fill: null }]).base;
    for (let y = 0; y < bh; y++) {
      const row = base.subarray(((box[1] + y) * W + box[0]) * 4, ((box[1] + y) * W + box[2]) * 4);
      expect(Buffer.from(f.start.subarray(y * bw * 4, (y + 1) * bw * 4)).equals(Buffer.from(row))).toBe(true);
    }
  });

  it("works for a bone not cut yet, and says null without a painting", () => {
    expect(holeFiles(picture, model, "bone3")!.box).toEqual(cutBox(paint, pw, ph, W, H));
    expect(holeFiles(picture, model, "root")).toBeNull();
  });

  it("says when a painting is soft", () => {
    expect(softPainting(paint)).toBe(false);                     // the sleeve is painted hard
    const soft = new Uint8Array(100).fill(120);
    expect(softPainting(soft)).toBe(true);
    expect(softPainting(new Uint8Array(100))).toBe(false);
  });
});

describe("fillStale", () => {
  it("says when a fill was made for a hole that has changed since", () => {
    expect(fillStale({ fill: "fill/a.png", at: [10, 20] }, [10, 20, 50, 60])).toBe(false);
    expect(fillStale({ fill: "fill/a.png", at: [10, 20] }, [12, 20, 50, 60])).toBe(true);   // repainted
    expect(fillStale({}, [12, 20, 50, 60])).toBe(false);                                    // built-in: always fits
    expect(fillStale({ fill: "fill/a.png", at: [10, 20] }, null)).toBe(false);             // nothing painted
  });
});
