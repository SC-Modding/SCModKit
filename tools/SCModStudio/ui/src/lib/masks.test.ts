// A mask's alpha as the window works it out: a polygon (supersampled, then feathered), or a picture's alpha (kept
// where it's at least the threshold, inside a box); the names a mask may have; base64 for the core's writer.
import { describe, expect, it } from "vitest";

import { alphaFrom, maskName, polygonAlpha, toBase64 } from "./masks";

const at = (a: Uint8Array, w: number, x: number, y: number) => a[y * w + x];

describe("masks", () => {
  it("polygon_square", () => {
    const a = polygonAlpha([[5, 5], [15, 5], [15, 15], [5, 15]], 20, 20, 0);
    expect(a.length).toBe(400);
    expect(at(a, 20, 10, 10)).toBe(255);
    expect(at(a, 20, 5, 5)).toBe(255);                                        // the corner pixel is inside
    expect(at(a, 20, 4, 10)).toBe(0);
    expect(at(a, 20, 15, 10)).toBe(0);                                       // [15, 16) is outside
    const half = polygonAlpha([[5.5, 5], [15, 5], [15, 15], [5.5, 15]], 20, 20, 0);
    expect(at(half, 20, 5, 10)).toBe(128);                                   // half the pixel
    const tri = polygonAlpha([[0, 0], [20, 0], [0, 20]], 20, 20, 0);
    expect(at(tri, 20, 19, 19)).toBe(0);
    expect(at(tri, 20, 1, 1)).toBe(255);
  });

  it("feather_softens", () => {
    const a = polygonAlpha([[5, 5], [15, 5], [15, 15], [5, 15]], 20, 20, 2);
    expect(at(a, 20, 10, 10)).toBe(255);
    expect(at(a, 20, 5, 10)).toBeGreaterThan(0);
    expect(at(a, 20, 5, 10)).toBeLessThan(255);
    expect(at(a, 20, 4, 10)).toBeGreaterThan(0);                             // the feather reaches outside
    expect(at(a, 20, 0, 10)).toBe(0);
  });

  it("alpha_threshold_and_box", () => {
    const rgba = new Uint8ClampedArray([9, 9, 9, 0, 9, 9, 9, 100, 9, 9, 9, 200, 9, 9, 9, 255]);
    expect([...alphaFrom(rgba, 4, 1, 0.5, null, 0)]).toEqual([0, 0, 200, 255]);
    expect([...alphaFrom(rgba, 4, 1, 0.5, [2, 0, 3, 1], 0)]).toEqual([0, 0, 200, 0]);
    expect([...alphaFrom(rgba, 4, 1, 0, null, 0)]).toEqual([0, 100, 200, 255]);
  });

  it("names", () => {
    expect(maskName("fold_mask.png")).toBe("");
    for (const n of ["Fold.png", "a.webp", "../x.png", "", "two words.png", ".png"]) {
      expect(maskName(n)).toBe(`"${n}" can't be a mask's name: a to z, 0 to 9 and _, ending .png.`);
    }
  });

  it("base64", () => {
    expect(toBase64(new Uint8Array([0, 255, 128]))).toBe("AP+A");
    expect(toBase64(new Uint8Array([1, 2]))).toBe("AQI=");
    expect(toBase64(new Uint8Array(100000).fill(7)).length).toBe(133336);   // a big alpha in chunks
  });
});

describe("masks review fixes", () => {
  it("a_name_clash", async () => {
    const { maskClash } = await import("./masks");
    const files = ["fold_mask.png", "Clip.PNG"];
    expect(maskClash("new.png", files, { file: "body.png" }, {})).toEqual({ refuse: "", ask: "" });
    expect(maskClash("body.png", files, { file: "Body.PNG" }, {}).refuse)
      .toBe("body.png is the rig's picture: give the mask another name.");
    expect(maskClash("clip.png", files, null, {}).ask).toBe("Clip.PNG was made outside the Studio. Write over it?");
    expect(maskClash("fold_mask.png", files, null, { "fold_mask.png": {} as never })).toEqual({ refuse: "", ask: "" });
  });

  it("empty_masks", async () => {
    const { alphaFrom: from, maskProblem } = await import("./masks");
    const rgba = new Uint8ClampedArray([9, 9, 9, 200, 9, 9, 9, 255]);
    expect([...from(rgba, 2, 1, 0.5, [1, 0, 1, 1], 0)]).toEqual([200, 255]);    // a box of no size is no box
    expect(maskProblem(new Uint8Array([0, 0, 0]))).toBe("The mask is empty: none of it is on the picture (or above the threshold).");
    expect(maskProblem(new Uint8Array([0, 3, 0]))).toBe("");
  });
});
