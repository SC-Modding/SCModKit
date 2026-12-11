// The picture's see-through parts at the painting's size (1.3.1): the faint-reach check looks only where a player
// sees something.
import { describe, expect, it } from "vitest";
import { opacityMask } from "./opacity";

function picture(w: number, h: number, opaque: (x: number, y: number) => boolean): Uint8ClampedArray {
  const d = new Uint8ClampedArray(w * h * 4);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) d[(y * w + x) * 4 + 3] = opaque(x, y) ? 255 : 0;
  return d;
}

describe("opacityMask", () => {
  it("marks a cell by the picture's pixel at its centre (the last row and column clamped)", () => {
    const m = opacityMask(picture(9, 5, (x, y) => x < 4 && y < 4), 9, 5);
    expect(Array.from(m)).toEqual([1, 0, 0, 0, 0, 0]);
  });

  it("is all ones for a picture with nothing see-through", () => {
    const m = opacityMask(picture(16, 8, () => true), 16, 8);
    expect(m.length).toBe(8);
    expect(Array.from(m).every((v) => v === 1)).toBe(true);
  });
});
