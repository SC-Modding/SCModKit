// The picture's see-through parts at the painting's size (1.3.1): 1 where a player sees the picture, 0 where it's
// see-through, read at each painting cell's centre. The faint-reach check (rigcheck.ts) only looks where it's 1.
import { paintSize, SCALE } from "./paint";

export function opacityMask(rgba: Uint8ClampedArray, w: number, h: number): Uint8Array {
  const [pw, ph] = paintSize(w, h);
  const out = new Uint8Array(pw * ph);
  for (let j = 0; j < ph; j++) {
    const y = Math.min(h - 1, j * SCALE + SCALE / 2);
    for (let i = 0; i < pw; i++) {
      const x = Math.min(w - 1, i * SCALE + SCALE / 2);
      out[j * pw + i] = rgba[(y * w + x) * 4 + 3] >= 128 ? 1 : 0;
    }
  }
  return out;
}
