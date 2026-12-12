// Stage 2: what the preview draws for a cut rig, as the game does: the picture with each cut part's hole filled (the
// base, drawn with the cut bones left out of the skin) and each part (the picture seen through its painting, drawn by
// the whole skin). Made from the model being shown: its paintings, its cuts and the fills read from the rig folder.
import { cutPictures, type CutIn } from "./cuts";
import { fromBase64, paintSize } from "./paint";
import { cutsToSave, type RigModel } from "./rig";

/** Pixels as ImageData holds them (RGBA, straight alpha), without needing the browser's class. */
export interface Pixels { data: Uint8ClampedArray; width: number; height: number }

export interface CutView {
  base: Pixels;
  parts: { bone: string; picture: Pixels }[];
  /** the bones the base leaves out of its skin: the parts', in the skin's order */
  leaveOut: string[];
}

/** The base and parts for the model's cuts on the picture named `name` (a prepared fill from `fills` where that
 *  picture's fill names one, else the built-in fill), or null when nothing is cut: no cut kept at save (cutsToSave),
 *  the picture left uncut ("skip"), not the rig's size, or nothing painted. A cut bone whose painting isn't read is
 *  left uncut, as the kit leaves one it can't read. */
export function cutView(m: RigModel, picture: Pixels, fills: Record<string, Pixels | null>, name: string): CutView | null {
  const cuts = cutsToSave(m);
  const [W, H] = m.size;
  if (!cuts || (cuts.skip ?? []).includes(name) || picture.width !== W || picture.height !== H) return null;
  const [pw, ph] = paintSize(W, H);
  const ins: CutIn[] = [];
  for (const bone of Object.keys(cuts.bones)) {
    const entry = cuts.fills?.[name]?.[bone] ?? {};
    const b64 = m.paint?.[bone];
    if (!b64) continue;
    const paint = fromBase64(b64);
    if (paint.length !== pw * ph) continue;
    const f = entry.fill && entry.at ? fills[bone] : null;
    ins.push({ bone, paint, pw, ph,
               fill: f ? { rgba: f.data, w: f.width, h: f.height, x: Math.round(entry.at![0]), y: Math.round(entry.at![1]) } : null });
  }
  if (!ins.length) return null;
  const out = cutPictures(picture.data, W, H, ins);
  if (!out.parts.length) return null;
  return {
    base: { data: out.base, width: W, height: H },
    parts: out.parts.map((p) => ({ bone: p.bone, picture: { data: p.rgba, width: W, height: H } })),
    leaveOut: out.parts.map((p) => p.bone),
  };
}
