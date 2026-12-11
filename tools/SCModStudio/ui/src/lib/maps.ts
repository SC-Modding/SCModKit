// The exact painting at High and up (1.3 D). On save the Studio samples each painted bone's painting at every point
// of the High, Ultra and Extreme grids (maps.json, beside the skin): the kit loads those bytes and draws the bone by
// them instead of its dabs. Point j * cols + i sits at (i * w / (cols - 1), j * h / (rows - 1)) on the picture, as the
// kit's mesh and gridMesh have it; its pull is byte / 255 * 20. The preview and What moves use the same numbers.
import { FULL, fromBase64, paintSize, SCALE, toBase64 } from "./paint";
import type { RigModel } from "./rig";

/** The grids the kit draws maps on: its tier table's High, Ultra and Extreme `grid`. */
export const MAP_GRIDS: [number, number][] = [[65, 37], [97, 55], [129, 73]];
const MAP_BONES = 16;                    // the kit's SCMK_RIG_MAP_BONES

export interface Maps {
  size: [number, number];
  grids: Record<string, Record<string, Uint8Array>>;
}

// a painting's value (0 to 255) at a picture point: straight between its four pixels around it
function at(alpha: Uint8Array, pw: number, ph: number, x: number, y: number): number {
  const fx = Math.min(Math.max(x / SCALE - 0.5, 0), pw - 1), fy = Math.min(Math.max(y / SCALE - 0.5, 0), ph - 1);
  const i = Math.min(Math.floor(fx), pw - 2 < 0 ? 0 : pw - 2), j = Math.min(Math.floor(fy), ph - 2 < 0 ? 0 : ph - 2);
  const u = Math.min(fx - i, 1), v = Math.min(fy - j, 1);
  const i1 = Math.min(i + 1, pw - 1), j1 = Math.min(j + 1, ph - 1);
  const a = alpha[j * pw + i], b = alpha[j * pw + i1], c = alpha[j1 * pw + i], d = alpha[j1 * pw + i1];
  return (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v;
}

/** A painting's value (0 to 255) at a picture point, straight between its four pixels around it (the mesh step's
 *  points read it so, as the grids do). */
export function paintValue(alpha: Uint8Array, pw: number, ph: number, x: number, y: number): number {
  return at(alpha, pw, ph, x, y);
}

/** A painting sampled at a cols x rows grid over a w x h picture: one byte a point, rows down then across. */
export function sampleMap(alpha: Uint8Array, pw: number, ph: number, w: number, h: number, cols: number,
                          rows: number): Uint8Array {
  const out = new Uint8Array(cols * rows);
  for (let j = 0; j < rows; j++) {
    for (let i = 0; i < cols; i++) out[j * cols + i] = Math.round(at(alpha, pw, ph, (i * w) / (cols - 1), (j * h) / (rows - 1)));
  }
  return out;
}

/** A painting's pull at any picture spot (What moves at High): 20 where it's full. */
export function paintPull(alpha: Uint8Array, pw: number, ph: number, x: number, y: number): number {
  return (at(alpha, pw, ph, x, y) / 255) * FULL;
}

// the paintings decoded lately, by their text (a model change keeps the unchanged ones' text: no decoding again)
const DECODED = new Map<string, Uint8Array>();
const KEEP = 32;

/** A painting's bytes from its text (base64), decoded once while it's among the last 32 asked for. Read only. */
export function decodedPaint(text: string): Uint8Array {
  let a = DECODED.get(text);
  if (a) {
    DECODED.delete(text);                // most recent last
  } else {
    a = fromBase64(text);
    if (DECODED.size >= KEEP) DECODED.delete(DECODED.keys().next().value!);
  }
  DECODED.set(text, a);
  return a;
}

/** The bones drawn by their painting: those with one, in skin order, the first 16. */
export function mappedBones(m: RigModel): string[] {
  return m.skin.map((c) => c.bone).filter((b) => m.paint?.[b]).slice(0, MAP_BONES);
}

/** The model's maps (what maps.json holds), or null when no bone has a painting. */
export function mapsOf(m: RigModel): Maps | null {
  const bones = mappedBones(m);
  if (!bones.length) return null;
  const [pw, ph] = paintSize(m.size[0], m.size[1]);
  const grids: Maps["grids"] = {};
  const alphas = Object.fromEntries(bones.map((b) => [b, decodedPaint(m.paint![b])]));
  for (const [cols, rows] of MAP_GRIDS) {
    grids[`${cols}x${rows}`] = Object.fromEntries(bones.map((b) => [b, sampleMap(alphas[b], pw, ph, m.size[0], m.size[1], cols, rows)]));
  }
  return { size: [m.size[0], m.size[1]], grids };
}

/** maps.json's text. */
export function mapsJson(maps: Maps): string {
  const grids = Object.fromEntries(Object.entries(maps.grids).map(([k, by]) =>
    [k, Object.fromEntries(Object.entries(by).map(([b, v]) => [b, toBase64(v)]))]));
  return JSON.stringify({ format: 1, size: maps.size, grids }, null, 1) + "\n";
}

/** maps.json's text (or its JSON) back to bytes. */
export function parseMaps(text: string | { size: [number, number]; grids: Record<string, Record<string, string>> }): Maps {
  const d = typeof text === "string" ? JSON.parse(text) : text;
  const grids: Maps["grids"] = {};
  for (const [k, by] of Object.entries(d.grids as Record<string, Record<string, string>>)) {
    grids[k] = Object.fromEntries(Object.entries(by).map(([b, v]) => [b, fromBase64(v)]));
  }
  return { size: [d.size[0], d.size[1]], grids };
}

/** The save's notes: painted bones (with dabs) that have no painting here to make their map from. */
export function mapsNotes(m: RigModel): string[] {
  return Object.keys(m.dabs ?? {}).filter((b) => (m.dabs![b] ?? []).length && !m.paint?.[b])
    .map((b) => `${b} has no painting here: at High it uses its dabs until it's painted again.`);
}

/** The preview's attribute buffers for a grid: a_m0 to a_m3, bone q of `mapped` at a_m(q / 4), component q % 4,
 *  its value / 255 (the shader multiplies by 20). */
export function mapAttributes(maps: Maps, grid: string, mapped: string[]): Float32Array[] {
  const by = maps.grids[grid] ?? {};
  const n = Object.values(by)[0]?.length ?? 0;
  const out = Array.from({ length: Math.ceil(mapped.length / 4) }, () => new Float32Array(n * 4));
  mapped.forEach((bone, q) => {
    const v = by[bone];
    if (!v) return;
    const buf = out[q >> 2], c = q & 3;
    for (let k = 0; k < n; k++) buf[k * 4 + c] = v[k] / 255;
  });
  return out;
}
