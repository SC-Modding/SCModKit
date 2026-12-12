// Stage 2: Export the hole. For a paint program: fill/<bone>_hole.png, the hole's shape over the cut's box (white where
// the part's painting reaches, see-through elsewhere), and fill/<bone>_start.png, that box as the game would draw the
// base there (the built-in fill in the hole), to paint over and save as fill/<bone>.png (placed at the box's corner).
import { cutAlpha, cutBox, cutPictures, type Box, type CutIn } from "./cuts";
import type { Pixels } from "./cutview";
import { fromBase64, paintSize } from "./paint";
import type { RigModel } from "./rig";

/** The cut's box and its two working pictures (RGBA, the box's size), for `bone` (cut yet or not: the model's other
 *  cuts count as holes too, as the game fills them); null without a painting or with nothing painted. */
export function holeFiles(picture: Pixels, m: RigModel, bone: string): { box: Box; hole: Uint8ClampedArray; start: Uint8ClampedArray } | null {
  const [W, H] = m.size;
  const [pw, ph] = paintSize(W, H);
  const painting = (b: string) => {
    const s = m.paint?.[b];
    const p = s ? fromBase64(s) : null;
    return p && p.length === pw * ph ? p : null;
  };
  const paint = painting(bone);
  if (!paint || picture.width !== W || picture.height !== H) return null;
  const box = cutBox(paint, pw, ph, W, H);
  if (!box) return null;
  const bones = m.skin.map((c) => c.bone).filter((b) => b === bone || Object.hasOwn(m.cuts?.bones ?? {}, b));
  const cuts: CutIn[] = bones.flatMap((b) => {
    const p = painting(b);
    return p ? [{ name: b, shape: { kind: "paint" as const, data: p, w: pw, h: ph }, fill: null }] : [];
  });
  const base = cutPictures(picture.data, W, H, cuts).base;
  const [bw, bh] = [box[2] - box[0], box[3] - box[1]];
  const alpha = cutAlpha(paint, pw, ph, box);
  const hole = new Uint8ClampedArray(bw * bh * 4);
  for (let i = 0; i < bw * bh; i++) hole.set([255, 255, 255, alpha[i] ? 255 : 0], 4 * i);
  const start = new Uint8ClampedArray(bw * bh * 4);
  for (let y = 0; y < bh; y++) start.set(base.subarray(((box[1] + y) * W + box[0]) * 4, ((box[1] + y) * W + box[2]) * 4), y * bw * 4);
  return { box, hole, start };
}

/** A prepared fill made for a hole that has changed since (its bone repainted): its corner isn't the cut's box's any
 *  more, so it no longer fits (the game draws the built-in fill where it doesn't reach). */
export function fillStale(entry: { fill?: string; at?: [number, number] }, box: Box | null): boolean {
  return !!entry.fill && !!entry.at && !!box && (Math.round(entry.at[0]) !== box[0] || Math.round(entry.at[1]) !== box[1]);
}

/** A painting most of whose painted pixels are under 200: its cut's edge comes out soft (a harder brush is cleaner). */
export function softPainting(paint: Uint8Array): boolean {
  let painted = 0, soft = 0;
  for (const v of paint) {
    if (!v) continue;
    painted++;
    if (v < 200) soft++;
  }
  return painted > 0 && soft * 2 > painted;
}
