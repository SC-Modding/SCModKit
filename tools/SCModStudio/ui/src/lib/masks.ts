// A rig's masks as the window works them out: only an alpha (one byte a pixel, rows down, the rig's size), never a
// picture's colours. The core's writer (rig_mask_write) turns it into a PNG of one colour. A polygon is supersampled
// (4 x 4 a pixel) and feathered; a picture's alpha is kept where it's at least the threshold, inside a box.

export type Point = [number, number];
export type Box = [number, number, number, number];     // x0, y0, x1, y1 (x1, y1 not included)
export type MaskRecipe =
  | { from: "polygon"; points: Point[]; feather: number; colour: [number, number, number] }
  | { from: "alpha"; picture: { game: string } | { file: string }; threshold: number; box: Box | null; feather: number;
      colour: [number, number, number] };

/** What the Mask tool draws on the canvas: a polygon's points (click adds one, drag moves one, right-click removes
 *  one), or a box dragged out. */
export interface MaskDraw { mode: "polygon" | "box"; points: Point[]; box: Box | null }

const NAME = /^[a-z0-9_]+\.png$/;
const SUB = 4;

/** "" when a mask may have this file name, else why not. */
export function maskName(name: string): string {
  return NAME.test(name) ? "" : `"${name}" can't be a mask's name: a to z, 0 to 9 and _, ending .png.`;
}

/** Whether a mask's name clashes with a file in the rig folder (names compared ignoring case, as Windows does):
 *  refused when it's the rig's own picture (the modder's art), asked when a file made outside the Studio is there. */
export function maskClash(name: string, files: string[], picture: { game: string } | { file: string } | null,
                          recipes: Record<string, MaskRecipe>): { refuse: string; ask: string } {
  const low = name.toLowerCase();
  if (picture && "file" in picture && picture.file.toLowerCase() === low) {
    return { refuse: `${name} is the rig's picture: give the mask another name.`, ask: "" };
  }
  const there = files.find((f) => f.toLowerCase() === low && !(f in recipes));
  return { refuse: "", ask: there ? `${there} was made outside the Studio. Write over it?` : "" };
}

/** "" when a mask has something in it, else why it's empty (a polygon off the picture, a box of nothing, a threshold
 *  above the picture's alpha). */
export function maskProblem(alpha: Uint8Array): string {
  return alpha.some((v) => v > 0) ? "" : "The mask is empty: none of it is on the picture (or above the threshold).";
}

/** A box blur of `r` pixels, across then down (a feather); r 0 leaves it as it is. */
function feathered(a: Float32Array, w: number, h: number, r: number): Float32Array {
  if (r <= 0) return a;
  const pass = (src: Float32Array, step: number, len: number, lines: number, next: number) => {
    const out = new Float32Array(src.length);
    for (let l = 0; l < lines; l++) {
      const base = l * next;
      for (let i = 0; i < len; i++) {
        let sum = 0;
        for (let k = -r; k <= r; k++) {
          const j = Math.min(len - 1, Math.max(0, i + k));
          sum += src[base + j * step];
        }
        out[base + i * step] = sum / (2 * r + 1);
      }
    }
    return out;
  };
  return pass(pass(a, 1, w, h, w), w, h, w, 1);
}

function bytes(a: Float32Array): Uint8Array {
  const out = new Uint8Array(a.length);
  for (let i = 0; i < a.length; i++) out[i] = Math.round(Math.min(1, Math.max(0, a[i])) * 255);
  return out;
}

/** A polygon's alpha over w x h: the part of each pixel it covers (even-odd), feathered by `feather` pixels. */
export function polygonAlpha(points: Point[], w: number, h: number, feather: number): Uint8Array {
  const cover = new Float32Array(w * h);
  if (points.length >= 3) {
    for (let y = 0; y < h; y++) {
      for (let j = 0; j < SUB; j++) {
        const sy = y + (j + 0.5) / SUB;
        const xs: number[] = [];
        for (let i = 0; i < points.length; i++) {
          const [ax, ay] = points[i], [bx, by] = points[(i + 1) % points.length];
          if ((ay <= sy && sy < by) || (by <= sy && sy < ay)) xs.push(ax + ((sy - ay) / (by - ay)) * (bx - ax));
        }
        xs.sort((p, q) => p - q);
        for (let k = 0; k + 1 < xs.length; k += 2) {
          const x0 = Math.max(0, Math.floor(xs[k])), x1 = Math.min(w - 1, Math.ceil(xs[k + 1]));
          for (let x = x0; x <= x1; x++) {
            let n = 0;
            for (let i = 0; i < SUB; i++) {
              const sx = x + (i + 0.5) / SUB;
              if (sx >= xs[k] && sx < xs[k + 1]) n++;
            }
            cover[y * w + x] += n / (SUB * SUB);
          }
        }
      }
    }
  }
  return bytes(feathered(cover, w, h, Math.round(feather)));
}

/** A picture's alpha (its RGBA, w x h) kept where it's at least `threshold` (0 to 1) and inside `box`, feathered. */
export function alphaFrom(rgba: Uint8ClampedArray | Uint8Array, w: number, h: number, threshold: number,
                          box: Box | null, feather: number): Uint8Array {
  const a = new Float32Array(w * h);
  const real = box && box[2] > box[0] && box[3] > box[1] ? box : null;     // a click without a drag is no box
  const [x0, y0, x1, y1] = real ?? [0, 0, w, h];
  for (let y = Math.max(0, y0); y < Math.min(h, y1); y++) {
    for (let x = Math.max(0, x0); x < Math.min(w, x1); x++) {
      const v = rgba[(y * w + x) * 4 + 3];
      if (v > 0 && v >= threshold * 255) a[y * w + x] = v / 255;
    }
  }
  return bytes(feathered(a, w, h, Math.round(feather)));
}

/** Bytes as base64, in chunks (a picture's alpha is millions of bytes). */
export function toBase64(a: Uint8Array): string {
  let s = "";
  for (let i = 0; i < a.length; i += 0x8000) s += String.fromCharCode(...a.subarray(i, i + 0x8000));
  return btoa(s);
}
