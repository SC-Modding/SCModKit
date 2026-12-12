// Stage 2: what the preview draws for a cut rig, as the game does: the picture with each cut part's hole filled (the
// base, drawn with the cut bones left out of the skin) and each part. (1.4.5 part 2) The rig's pieces in drawing order,
// each cut by its art on this picture, else its shape, else its bone's painting, and bending as the kit bends it: a
// bound piece by the whole skin ("whole"), its weights read at its spread points where it has art here or a shape
// ("spread"), a bone-less piece as the base ("base"). Made from the model being shown: its paintings, its pieces and
// the fills, art and shapes read from the rig folder.
import { artMask, cutBox, cutPictures, type Art, type Box, type CutIn, type Shape } from "./cuts";
import { fromBase64, paintSize } from "./paint";
import { piecesOf, type RigModel } from "./rig";

/** Pixels as ImageData holds them (RGBA, straight alpha), without needing the browser's class. */
export interface Pixels { data: Uint8ClampedArray; width: number; height: number }

export type How = "whole" | "spread" | "base";

export interface CutView {
  base: Pixels;
  /** the parts in drawing order: the piece, its picture, how it bends, its bone (null for a bone-less piece), its box
   *  (where it isn't see-through) and, bending "spread", its bone's painting the spread points are read on */
  parts: { name: string; picture: Pixels; how: How; bone: string | null; box: Box;
           spread: { paint: Uint8Array; pw: number; ph: number } | null }[];
  /** the bones the base leaves out of its skin: every bound piece's, in the skin's order */
  leaveOut: string[];
}

/** The base and parts for the model's pieces on the picture named `name`, or null when nothing is cut: no pieces, the
 *  picture left uncut ("skip"), not the rig's size, or nothing in any piece's shape. `fills`: each piece's prepared
 *  fill on this picture (null: its file not there, the built-in fill then); `arts`: each piece's art on this picture
 *  (null: not there, that piece left out here, as the kit leaves it); `shapes`: each piece's shape file. A piece the kit
 *  would leave out (a bone the skin doesn't have or its first, no painting, a shape not there or of another size, art
 *  past the picture) is left out here too. */
export function cutView(m: RigModel, picture: Pixels, fills: Record<string, Pixels | null>, arts: Record<string, Pixels | null>,
                        name: string, shapes: Record<string, Pixels | null> = {}): CutView | null {
  const [W, H] = m.size;
  if (!m.cuts || (m.cuts.skip ?? []).includes(name) || picture.width !== W || picture.height !== H) return null;
  const [pw, ph] = paintSize(W, H);
  const order = m.skin.map((c) => c.bone);
  const painting = (b: string) => {
    const s = m.paint?.[b];
    const p = s ? fromBase64(s) : null;
    return p && p.length === pw * ph ? p : null;
  };
  // the pieces the kit keeps at load, each with its own shape
  const kept: { name: string; bone: string | null; shape: Shape; own: boolean; at?: [number, number] }[] = [];
  const seen = new Set<string>();
  for (const p of piecesOf(m)) {
    if (seen.has(p.name)) continue;
    seen.add(p.name);
    const bone = p.bone ?? null;
    if (bone !== null && (!order.includes(bone) || bone === order[0])) continue;
    const paint = bone !== null ? painting(bone) : null;
    if (bone !== null && !paint) continue;
    if (bone === null && !p.shape) continue;
    let shape: Shape;
    if (p.shape) {
      const px = shapes[p.name];
      if (!px || px.width !== W || px.height !== H) continue;
      const data = new Uint8Array(W * H);
      for (let i = 0; i < W * H; i++) data[i] = px.data[4 * i + 3];
      if (!data.some((v) => v)) continue;
      shape = { kind: "mask", data, w: W, h: H };
    } else {
      if (!Object.keys(p.art ?? {}).length && !cutBox(paint!, pw, ph, W, H)) continue;   // nothing painted over half
      shape = { kind: "paint", data: paint!, w: pw, h: ph };
    }
    kept.push({ name: p.name, bone, shape, own: !!p.shape, at: p.art?.[name]?.at });
  }
  const leaveOut = order.filter((b) => kept.some((k) => k.bone === b));
  // each piece's art on this picture: its alpha placed is its shape here
  const ins: (CutIn & { how: How; bone: string | null })[] = [];
  for (const k of kept) {
    let art: Art | null = null;
    if (k.at) {
      const px = arts[k.name];
      if (!px) continue;
      const x = Math.floor(k.at[0] + 0.5), y = Math.floor(k.at[1] + 0.5);
      if (x < 0 || y < 0 || x + px.width > W || y + px.height > H) continue;
      art = { rgba: px.data, w: px.width, h: px.height, x, y };
    }
    const entry = m.cuts.fills?.[name]?.[k.name] ?? {};
    const f = entry.fill && entry.at ? fills[k.name] : null;
    ins.push({ name: k.name, shape: art ? artMask(art, W, H) : k.shape, art,
               fill: f ? { rgba: f.data, w: f.width, h: f.height, x: Math.round(entry.at![0]), y: Math.round(entry.at![1]) } : null,
               how: k.bone === null ? "base" : (art || k.own ? "spread" : "whole"), bone: k.bone });
  }
  if (!ins.length) return null;
  const out = cutPictures(picture.data, W, H, ins);
  // a part with nothing in it (the picture see-through under the cut) isn't drawn, as the kit's
  const parts = out.parts.filter((p) => p.rgba.some((v, i) => i % 4 === 3 && v > 0));
  if (!parts.length) return null;
  const by = new Map(ins.map((c) => [c.name, c]));
  return {
    base: { data: out.base, width: W, height: H },
    parts: parts.map((p) => {
      const c = by.get(p.name)!;
      const paint = c.how === "spread" && c.bone ? painting(c.bone) : null;
      return { name: p.name, picture: { data: p.rgba, width: W, height: H }, how: c.how, bone: c.bone, box: p.box,
               spread: paint ? { paint, pw, ph } : null };
    }),
    leaveOut,
  };
}
