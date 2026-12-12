// Bring in a PSD (rigs 1.4.5 part 2): a modder paints their own layers over the game's picture in Krita, Photoshop or
// GIMP; each layer becomes what its name says, changeable before anything is written: a piece with its own art (the
// default), a piece's shape only (" shape" at the end), a piece's fill (" fill"), or left out (the bottom layer, the
// game's picture painted over, and hidden ones). The PSD's order, bottom to top, is the order of the pieces it names.
// Write a starting PSD: the picture's size, no art at all. Pure: the files to write are given back, never written here.
import { cutAlpha } from "./cuts";
import { writePsd, type Box, type Psd, type PsdLayer } from "./psd";
import { artPath, fillPath, piecesOf, setPiece, shapePath, type Piece, type RigModel } from "./rig";
import type { Pixels } from "./cutview";
import { paintSize } from "./paint";

export type Role = "art" | "shape" | "fill" | "out";

/** One layer of the PSD as it will come in: its index (bottom 0), its name in the PSD, what it becomes, the piece it
 *  names (made safe), the bone guessed for it (a bone of the same name), and what was noted reading it. */
export interface ImportRow { layer: number; layerName: string; role: Role; piece: string; bone: string | null; notes: string[] }

/** A file to write in the rig folder: its name there and its pixels. */
export interface ImportFile { name: string; w: number; h: number; rgba: Uint8ClampedArray }

export const GAME_LAYER = "game picture (put it here)";

/** A layer's name as a piece's: small letters, digits and _, a letter first (accents dropped, the rest _). */
export function safeName(name: string): string {
  const plain = name.normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase();
  const t = plain.replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
  if (!t) return "piece";
  return /^[a-z]/.test(t) ? t : `piece_${t}`;
}

/** The PSD's layers as they will come in for `picture`, or why it can't: a PSD not the rig's size. */
export function importRows(psd: Psd, m: RigModel, picture: string): ImportRow[] | { refused: string } {
  const [W, H] = m.size;
  if (psd.width !== W || psd.height !== H) {
    return { refused: `This PSD is ${psd.width} x ${psd.height}; ${picture.split("/").pop()} is ${W} x ${H}. Save the PSD ` +
                      `at the picture's size (no cropping or scaling), then bring it in again.` };
  }
  const bones = new Set(m.skin.slice(1).map((c) => c.bone));
  const painted = (b: string) => (m.paint ? !!m.paint[b] : (m.painted ?? []).includes(b));
  const existing = piecesOf(m);
  const taken: Record<Role, Set<string>> = { art: new Set(), shape: new Set(), fill: new Set(), out: new Set() };
  return psd.layers.map((l, i) => {
    const notes = [...l.notes];
    let role: Role = "art", name = l.name;
    if (/ shape$/i.test(name)) {
      role = "shape";
      name = name.replace(/ shape$/i, "");
    } else if (/ fill$/i.test(name)) {
      role = "fill";
      name = name.replace(/ fill$/i, "");
    }
    if (l.kind === "adjust") {
      role = "out";
      notes.push("an adjustment layer: left out");
    } else if (l.kind === "text") {
      notes.push("a text layer: its pixels as they are");
    }
    if (i === 0 || l.hidden) role = "out";
    // a layer reaching every edge of the picture is the game's picture painted over (pasted above "Background"), or
    // one like it: not a piece unless picked as one
    const cover = role === "art" ? coverage(l) : null;
    if (cover && cover[0] === 0 && cover[1] === 0 && cover[2] === W && cover[3] === H) {
      role = "out";
      notes.push("it covers the whole picture (the game's picture?): left out; pick what it is to bring it in");
    }
    let piece = safeName(name);
    if (role === "art" || role === "shape" || role === "fill") {
      const base = piece;
      for (let k = 2; taken[role].has(piece); k++) piece = `${base}_${k}`;
      taken[role].add(piece);
    }
    // a piece the rig has keeps its bone; a new one takes a painted bone of its name (the kit leaves out a piece whose
    // bone isn't painted)
    let bone: string | null = null;
    if (role === "art" || role === "shape") {
      const had = existing.find((p) => p.name === piece);
      if (had) bone = had.bone ?? null;
      else if (bones.has(piece) && painted(piece)) bone = piece;
      else if (bones.has(piece)) notes.push(`the bone ${piece} isn't painted: it comes in without a bone (paint ${piece}, then pick it in the Pieces list)`);
    }
    return { layer: i, layerName: l.name, role, piece, bone, notes };
  });
}

// where a layer isn't see-through, in the canvas's pixels (null: nowhere)
function coverage(l: PsdLayer): Box | null {
  const [x0, y0, x1] = l.box, w = x1 - x0;
  let bx0 = Infinity, by0 = Infinity, bx1 = -1, by1 = -1;
  for (let i = 3; i < l.rgba.length; i += 4) {
    if (!l.rgba[i]) continue;
    const p = (i - 3) / 4, x = x0 + (p % w), y = y0 + Math.floor(p / w);
    bx0 = Math.min(bx0, x); by0 = Math.min(by0, y); bx1 = Math.max(bx1, x + 1); by1 = Math.max(by1, y + 1);
  }
  return bx1 < 0 ? null : [bx0, by0, bx1, by1];
}

// a layer's pixels over box (canvas pixels)
function crop(l: PsdLayer, box: Box): Uint8ClampedArray {
  const lw = l.box[2] - l.box[0], bw = box[2] - box[0], out = new Uint8ClampedArray(bw * (box[3] - box[1]) * 4);
  for (let y = box[1]; y < box[3]; y++) {
    const from = ((y - l.box[1]) * lw + (box[0] - l.box[0])) * 4;
    out.set(l.rgba.subarray(from, from + bw * 4), (y - box[1]) * bw * 4);
  }
  return out;
}

// a layer as a shape file: the picture's size, white, its alpha the layer's
function mask(l: PsdLayer, W: number, H: number): Uint8ClampedArray {
  const out = new Uint8ClampedArray(W * H * 4);
  for (let i = 0; i < W * H; i++) out.set([255, 255, 255, 0], i * 4);
  const lw = l.box[2] - l.box[0];
  for (let y = l.box[1]; y < l.box[3]; y++)
    for (let x = l.box[0]; x < l.box[2]; x++) out[(y * W + x) * 4 + 3] = l.rgba[((y - l.box[1]) * lw + (x - l.box[0])) * 4 + 3];
  return out;
}

/** Why the rows can't be brought in as they are (null: they can): a piece's name not one a piece may have, two rows of
 *  one role for one piece (the last would win), or a fill for a piece that neither the rig has nor the rows bring. */
export function checkRows(rows: ImportRow[], m: RigModel): string | null {
  const live = rows.filter((r) => r.role !== "out");
  const bad = live.find((r) => !/^[a-z][a-z0-9_]*$/.test(r.piece));
  if (bad) return `"${bad.piece}" can't be a piece's name: small letters, digits and _, a letter first.`;
  const words: Record<string, string> = { art: "art", shape: "shape", fill: "fill" };
  for (const role of ["art", "shape", "fill"] as const) {
    const seen = new Map<string, ImportRow>();
    for (const r of live.filter((x) => x.role === role)) {
      const had = seen.get(r.piece);
      if (had) return `The layers "${had.layerName}" and "${r.layerName}" are both the ${words[role]} of ${r.piece}: ` +
                      `rename one piece, or leave one layer out.`;
      seen.set(r.piece, r);
    }
  }
  const pieces = new Set([...piecesOf(m).map((p) => p.name), ...live.filter((r) => r.role !== "fill").map((r) => r.piece)]);
  const lost = live.find((r) => r.role === "fill" && !pieces.has(r.piece));
  if (lost) return `The fill "${lost.layerName}" is for ${lost.piece}, which isn't a piece: give it a piece's name, or leave it out.`;
  return null;
}

/** The rows brought in on `picture`: the model with the pieces the PSD names set (art at its box's corner, shapes the
 *  picture's size, fills at their box's corner; a piece with neither bone nor shape gets its art's coverage as its
 *  shape), in the PSD's order, the pieces it doesn't name keeping their places among them; and the files to write.
 *  An empty layer brings nothing. */
export function applyImport(m: RigModel, picture: string, rows: ImportRow[], psd: Psd): { model: RigModel; files: ImportFile[] } {
  const [W, H] = m.size;
  const files: ImportFile[] = [];
  const before = piecesOf(m);
  let out = m;
  const named: string[] = [];
  const piece = (name: string): Piece => piecesOf(out).find((p) => p.name === name) ?? { name };
  const fills: [string, { fill: string; at: [number, number] }][] = [];
  for (const r of rows) {
    if (r.role === "out") continue;
    const l = psd.layers[r.layer];
    const box = l && coverage(l);
    if (!l || !box) continue;
    if (r.role === "fill") {
      const file = fillPath(out, picture, r.piece);
      files.push({ name: file, w: box[2] - box[0], h: box[3] - box[1], rgba: crop(l, box) });
      fills.push([r.piece, { fill: file, at: [box[0], box[1]] }]);
      continue;
    }
    const p = { ...piece(r.piece) };
    if (!named.includes(r.piece)) named.push(r.piece);
    if (r.role === "art") {
      const file = artPath(out, picture, r.piece);
      files.push({ name: file, w: box[2] - box[0], h: box[3] - box[1], rgba: crop(l, box) });
      p.art = { ...(p.art ?? {}), [picture]: { file, at: [box[0], box[1]] } };
      if (r.bone) p.bone = r.bone;
      else delete p.bone;
    } else {
      const file = shapePath(r.piece);
      files.push({ name: file, w: W, h: H, rgba: mask(l, W, H) });
      p.shape = file;
      if (r.bone) p.bone = r.bone;
      else delete p.bone;
    }
    out = setPiece(out, p);
  }
  // a piece with neither a bone nor a shape of its own: its art's coverage is its shape, made again from the art
  // this PSD brings (unless it brings the piece's shape layer too)
  for (const name of named) {
    const p = piece(name);
    if (p.bone || rows.some((x) => x.piece === name && x.role === "shape" && psd.layers[x.layer] && coverage(psd.layers[x.layer]))) continue;
    const r = rows.find((x) => x.piece === name && x.role === "art" && psd.layers[x.layer] && coverage(psd.layers[x.layer]));
    if (!r) continue;
    const file = shapePath(name);
    files.push({ name: file, w: W, h: H, rgba: mask(psd.layers[r.layer], W, H) });
    out = setPiece(out, { ...p, shape: file });
  }
  // the order: the PSD's for the pieces it names; each other piece after the named one before it (or first)
  if (named.length) {
    const after: Record<string, string[]> = { "": [] };
    let anchor = "";
    for (const p of before) {
      if (named.includes(p.name)) anchor = p.name;
      else (after[anchor] ??= []).push(p.name);
    }
    const order = [...after[""], ...named.flatMap((n) => [n, ...(after[n] ?? [])])];
    const all = piecesOf(out);
    out = { ...out, cuts: { ...out.cuts, pieces: order.map((n) => all.find((p) => p.name === n)!).filter(Boolean) } };
  }
  if (fills.length) {
    const f = { ...(out.cuts?.fills ?? {}) };
    f[picture] = { ...(f[picture] ?? {}), ...Object.fromEntries(fills) };
    out = { ...out, cuts: { ...(out.cuts ?? { pieces: [] }), fills: f } };
  }
  return { model: out, files };
}

/** A PSD to paint in, `picture`'s size, with none of the game's pixels: the bottom layer empty, named for the game's
 *  picture (the modder puts it there), then for each piece in order its painting or shape as a hidden white layer
 *  ("<piece> shape": a guide, left out when brought back in unless shown) and an empty layer for its art.
 *  paintings: the bones' paintings (a quarter of the picture, one byte a pixel); shapes: the pieces' shape files. */
export function startingPsd(m: RigModel, picture: string, paintings: Record<string, Uint8Array>,
                            shapes: Record<string, Pixels> = {}): Uint8Array {
  void picture;
  const [W, H] = m.size;
  const [pw, ph] = paintSize(W, H);
  const empty = { box: [0, 0, 0, 0] as Box, rgba: new Uint8ClampedArray(0) };
  const layers: { name: string; box: Box; rgba: Uint8ClampedArray; hidden?: boolean }[] = [{ name: GAME_LAYER, ...empty }];
  for (const p of piecesOf(m)) {
    let alpha: Uint8Array | null = null;
    const s = shapes[p.name];
    if (p.shape && s && s.width === W && s.height === H) {
      alpha = new Uint8Array(W * H);
      for (let i = 0; i < W * H; i++) alpha[i] = s.data[i * 4 + 3];
    } else if (p.bone && paintings[p.bone]?.length === pw * ph) {
      alpha = cutAlpha(paintings[p.bone], pw, ph, [0, 0, W, H]);
    }
    if (alpha && alpha.some((v) => v)) {
      const rgba = new Uint8ClampedArray(W * H * 4);
      for (let i = 0; i < W * H; i++) rgba.set([255, 255, 255, alpha[i]], i * 4);
      layers.push({ name: `${p.name} shape`, box: [0, 0, W, H], rgba, hidden: true });
    }
    layers.push({ name: p.name, ...empty });
  }
  return writePsd(W, H, layers);
}
