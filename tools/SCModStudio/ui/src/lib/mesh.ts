// The mesh that follows the painting (the mesh step, after 1.3.1): for each quality tier, the tier's own grid whose
// squares split into four wherever a painted bone's value changes across them, down to the tier's smallest square,
// so a painted edge (a sleeve's, a lock of hair's) bends where it was painted. Balanced (neighbouring squares differ
// by one split at most) and triangulated without T-junctions (a square takes its split neighbour's side midpoint), so
// it has no crack. Each point carries each painted bone's value, read from its painting as the grids read it. Over a
// tier's cap, the deepest splits go first (the edge a little softer), never a crack. Saved as mesh.json beside the
// skin; the kit draws each tier on it.
import { toBase64 } from "./masks";
import { decodedPaint, mappedBones, paintValue } from "./maps";
import { fromBase64, paintSize } from "./paint";
import type { RigModel } from "./rig";

export type TierName = "light" | "medium" | "high" | "ultra" | "extreme";
export const TIER_NAMES: TierName[] = ["light", "medium", "high", "ultra", "extreme"];

/** Each tier's grid (the kit's SCMK_TIER_KNOBS), its smallest square (px) and its cap on points (set by the frame cost
 *  measured in the game). */
export const MESH_TIERS: Record<TierName, { grid: [number, number]; smallest: number; cap: number }> = {
  light: { grid: [17, 10], smallest: 4, cap: 65 * 37 },          // today's High grid: what a weak card already draws there
  medium: { grid: [33, 19], smallest: 4, cap: 97 * 55 },         // today's Ultra grid
  high: { grid: [65, 37], smallest: 4, cap: 3 * 65 * 37 },
  ultra: { grid: [97, 55], smallest: 4, cap: 2 * 97 * 55 },
  extreme: { grid: [129, 73], smallest: 4, cap: 2 * 129 * 73 },
};

const SPLIT = 8;                 // a square splits when a painting strays from straight blending across it by more than
                                 // this (of 255): a soft fade blends almost straight and stays big, a hard edge splits

export interface TierMesh {
  points: Float32Array;          // x, y pairs, picture px
  triangles: Uint32Array;        // three point indices a triangle, one winding (positive area, y down)
  bones: string[];               // the painted bones, in skin order
  values: Record<string, Uint8Array>;   // each bone's value (0 to 255) at each point
}

export interface MeshFile {
  size: [number, number];
  tiers: Record<TierName, TierMesh>;
}

// a square of the quadtree: its base cell (bi, bj), its depth and place inside it (u, v at that depth)
interface Node { bi: number; bj: number; depth: number; u: number; v: number; kids: Node[] | null }

/** A tier's mesh over a W x H picture from the painted bones' paintings (a quarter of the picture each). `cap`: the
 *  most points (the tier's own when not given; never under its grid). */
export function buildTierMesh(paintings: Record<string, Uint8Array>, bones: string[], W: number, H: number,
                              tier: TierName, cap?: number): TierMesh {
  const { grid, smallest } = MESH_TIERS[tier];
  const [cols, rows] = grid;
  const cw = W / (cols - 1), ch = H / (rows - 1);
  let deepest = 0;
  while (Math.max(cw, ch) / 2 ** deepest > smallest) deepest++;
  const most = Math.max(cap ?? MESH_TIERS[tier].cap, cols * rows);
  const [pw, ph] = paintSize(W, H);
  const alphas = bones.map((b) => paintings[b]).filter((a): a is Uint8Array => !!a);
  // over the cap, the smoothest parts give way first (the tolerance rises), hard edges last; only then whole depths
  for (const split of [SPLIT, 16, 32, 64, 96, 128]) {
    const m = build(alphas, bones, paintings, pw, ph, W, H, cols, rows, cw, ch, deepest, split);
    if (m.points.length / 2 <= most) return m;
  }
  for (let depth = deepest - 1; ; depth--) {
    const m = build(alphas, bones, paintings, pw, ph, W, H, cols, rows, cw, ch, depth, 128);
    if (m.points.length / 2 <= most || depth <= 0) return m;
  }
}

function build(alphas: Uint8Array[], bones: string[], paintings: Record<string, Uint8Array>, pw: number, ph: number,
               W: number, H: number, cols: number, rows: number, cw: number, ch: number, deepest: number,
               split_at: number): TierMesh {
  const roots: Node[] = [];
  for (let bj = 0; bj < rows - 1; bj++) for (let bi = 0; bi < cols - 1; bi++) roots.push({ bi, bj, depth: 0, u: 0, v: 0, kids: null });
  const rect = (n: Node): [number, number, number, number] => {
    const s = 2 ** n.depth;
    return [n.bi * cw + (n.u * cw) / s, n.bj * ch + (n.v * ch) / s, n.bi * cw + ((n.u + 1) * cw) / s, n.bj * ch + ((n.v + 1) * ch) / s];
  };
  const split = (n: Node) => {
    n.kids = [0, 1, 2, 3].map((q) => ({ bi: n.bi, bj: n.bj, depth: n.depth + 1, u: 2 * n.u + (q & 1), v: 2 * n.v + (q >> 1), kids: null }));
  };
  // a square splits while a painting inside it strays from straight blending between its corners (what the graphics
  // card draws across it) by more than the tolerance: a hard edge does, a soft fade hardly
  const changes = (n: Node): boolean => {
    const [x0, y0, x1, y1] = rect(n);
    const i0 = Math.max(0, Math.ceil(x0 / 4 - 0.5)), i1 = Math.min(pw - 1, Math.floor(x1 / 4 - 0.5));
    const j0 = Math.max(0, Math.ceil(y0 / 4 - 0.5)), j1 = Math.min(ph - 1, Math.floor(y1 / 4 - 0.5));
    const sw = x1 - x0, sh = y1 - y0;
    for (const a of alphas) {
      const c00 = paintValue(a, pw, ph, x0, y0), c10 = paintValue(a, pw, ph, x1, y0);
      const c01 = paintValue(a, pw, ph, x0, y1), c11 = paintValue(a, pw, ph, x1, y1);
      for (let j = j0; j <= j1; j++) {
        const v = (j * 4 + 2 - y0) / sh;
        for (let i = i0; i <= i1; i++) {
          const u = (i * 4 + 2 - x0) / sw;
          const straight = (c00 * (1 - u) + c10 * u) * (1 - v) + (c01 * (1 - u) + c11 * u) * v;
          if (Math.abs(a[j * pw + i] - straight) > split_at) return true;
        }
      }
    }
    return false;
  };
  const grow = (n: Node) => {
    if (n.depth >= deepest || !changes(n)) return;
    split(n);
    n.kids!.forEach(grow);
  };
  roots.forEach(grow);
  // the leaf holding a spot (in base-cell units, so float edges never miss), or null outside the picture
  const leafAt = (gx: number, gy: number): Node | null => {
    if (gx < 0 || gy < 0 || gx >= cols - 1 || gy >= rows - 1) return null;
    let n = roots[Math.floor(gy) * (cols - 1) + Math.floor(gx)];
    while (n.kids) {
      const s = 2 ** (n.depth + 1);
      const u = Math.floor((gx - n.bi) * s), v = Math.floor((gy - n.bj) * s);
      n = n.kids[(v & 1) * 2 + (u & 1)];
    }
    return n;
  };
  // a leaf's place in base-cell units: x0, y0 and its side
  const unit = (n: Node): [number, number, number] => {
    const s = 1 / 2 ** n.depth;
    return [n.bi + n.u * s, n.bj + n.v * s, s];
  };
  // the leaves beside a leaf's side, sampled along it at the finest depth there can be
  const besideSide = (n: Node, side: number): Node[] => {
    const [x, y, s] = unit(n);
    const e = 1e-9, step = s / 4, out: Node[] = [];
    for (let k = 0; k < 4; k++) {
      const t = (k + 0.5) * step;
      const p = side === 0 ? [x + t, y - e] : side === 1 ? [x + s + e, y + t] : side === 2 ? [x + t, y + s + e] : [x - e, y + t];
      const l = leafAt(p[0], p[1]);
      if (l && !out.includes(l)) out.push(l);
    }
    return out;
  };
  // balance: a leaf with a neighbour two splits deeper splits too, until none has
  for (let changed = true; changed;) {
    changed = false;
    const leaves: Node[] = [];
    const walk = (n: Node) => (n.kids ? n.kids.forEach(walk) : leaves.push(n));
    roots.forEach(walk);
    for (const n of leaves) {
      if ([0, 1, 2, 3].some((side) => besideSide(n, side).some((l) => l.depth > n.depth + 1))) {
        split(n);
        changed = true;
      }
    }
  }
  // points, shared by place (exact: at the deepest depth's integer units)
  const D = 2 ** Math.max(deepest, 1) * 2;          // units a base cell (centres and midpoints are whole units)
  const index = new Map<number, number>();
  const xs: number[] = [];
  const key = (gx: number, gy: number) => Math.round(gx * D) * 1048576 + Math.round(gy * D);
  const point = (gx: number, gy: number): number => {
    const k = key(gx, gy);
    let i = index.get(k);
    if (i === undefined) {
      i = xs.length / 2;
      index.set(k, i);
      // on eighths of a pixel, as mesh.json keeps them: the Studio and the game bend the very same points
      xs.push(Math.round(Math.min(W, gx * cw) * 8) / 8, Math.round(Math.min(H, gy * ch) * 8) / 8);
    }
    return i;
  };
  const tris: number[] = [];
  const leaves: Node[] = [];
  const walk = (n: Node) => (n.kids ? n.kids.forEach(walk) : leaves.push(n));
  roots.forEach(walk);
  for (const n of leaves) {
    const [x, y, s] = unit(n);
    // the square's outline clockwise on screen (y down): corners and, on a side whose neighbour is split, its midpoint
    const ring: number[] = [];
    const sides: [number, number, number, number][] = [[x, y, x + s, y], [x + s, y, x + s, y + s], [x + s, y + s, x, y + s], [x, y + s, x, y]];
    sides.forEach(([ax, ay, bx, by], side) => {
      ring.push(point(ax, ay));
      if (besideSide(n, side).some((l) => l.depth > n.depth)) ring.push(point((ax + bx) / 2, (ay + by) / 2));
    });
    if (ring.length === 4) tris.push(ring[0], ring[1], ring[2], ring[0], ring[2], ring[3]);
    else {
      const c = point(x + s / 2, y + s / 2);
      for (let k = 0; k < ring.length; k++) tris.push(c, ring[k], ring[(k + 1) % ring.length]);
    }
  }
  const points = new Float32Array(xs);
  const values: Record<string, Uint8Array> = {};
  for (const b of bones) {
    const a = paintings[b];
    if (!a) continue;
    const v = new Uint8Array(points.length / 2);
    for (let i = 0; i < v.length; i++) v[i] = Math.round(paintValue(a, pw, ph, points[2 * i], points[2 * i + 1]));
    values[b] = v;
  }
  return { points, triangles: new Uint32Array(tris), bones: bones.filter((b) => paintings[b]), values };
}

/** The rig's mesh (what mesh.json holds), or null when no bone is painted: the painted bones (the first 16 in skin
 *  order, as maps), a mesh each tier. */
export function meshOf(m: RigModel): MeshFile | null {
  const bones = mappedBones(m);
  if (!bones.length) return null;
  const [W, H] = m.size;
  const paintings = Object.fromEntries(bones.map((b) => [b, decodedPaint(m.paint![b])]));
  const tiers = Object.fromEntries(TIER_NAMES.map((t) => [t, buildTierMesh(paintings, bones, W, H, t)])) as Record<TierName, TierMesh>;
  return { size: [W, H], tiers };
}

const bytes = (a: Uint16Array | Uint32Array) => new Uint8Array(a.buffer, a.byteOffset, a.byteLength);

/** mesh.json's text: {"format": 1, "size": [w, h], "tiers": {tier: {"points", "triangles", "index", "bones",
 *  "values"}}}: points as base64 of little-endian uint16 pairs in eighths of a pixel, triangles as uint16 point indices
 *  ("index": 16; uint32 and 32 past 65536 points), each value one byte a point. */
export function meshJson(f: MeshFile): string {
  const tiers = Object.fromEntries(TIER_NAMES.map((t) => {
    const m = f.tiers[t];
    const n = m.points.length / 2;
    const tri = n <= 65536 ? Uint16Array.from(m.triangles) : Uint32Array.from(m.triangles);
    return [t, { points: toBase64(bytes(Uint16Array.from(m.points, (v) => Math.round(v * 8)))), triangles: toBase64(bytes(tri)),
                 index: n <= 65536 ? 16 : 32, bones: m.bones,
                 values: Object.fromEntries(m.bones.map((b) => [b, toBase64(m.values[b])])) }];
  }));
  return JSON.stringify({ format: 1, size: f.size, tiers }) + "\n";
}

/** A mesh.json read back, or an error saying what's wrong with it. */
export function parseMesh(text: string): MeshFile {
  let d: { format?: unknown; size?: unknown; tiers?: Record<string, { points: string; triangles: string; index?: number; bones: string[]; values: Record<string, string> }> };
  try {
    d = JSON.parse(text);
  } catch {
    throw new Error("mesh.json isn't JSON.");
  }
  if (d?.format !== 1) throw new Error('mesh.json isn\'t {"format": 1, ...}.');
  if (!Array.isArray(d.size) || d.size.length !== 2) throw new Error("mesh.json has no size.");
  const tiers = {} as Record<TierName, TierMesh>;
  for (const t of TIER_NAMES) {
    const r = d.tiers?.[t];
    if (!r) throw new Error(`mesh.json has no ${t} mesh.`);
    const pb = fromBase64(r.points), tb = fromBase64(r.triangles), wide = r.index === 32;
    if (!pb.length || pb.length % 4 || !tb.length || tb.length % (wide ? 12 : 6)) throw new Error(`mesh.json's ${t} mesh is cut short.`);
    const points = Float32Array.from(new Uint16Array(pb.buffer.slice(pb.byteOffset, pb.byteOffset + pb.length)), (v) => v / 8);
    const tb2 = tb.buffer.slice(tb.byteOffset, tb.byteOffset + tb.length);
    const triangles = Uint32Array.from(wide ? new Uint32Array(tb2) : new Uint16Array(tb2));
    const n = points.length / 2;
    if (triangles.some((i) => i >= n)) throw new Error(`mesh.json's ${t} mesh names a point it doesn't have.`);
    if (!Array.isArray(r.bones) || r.bones.length > 16 || new Set(r.bones).size !== r.bones.length) {
      throw new Error(`mesh.json's ${t} mesh has a wrong list of bones.`);
    }
    const values: Record<string, Uint8Array> = {};
    for (const b of r.bones) {
      const v = fromBase64(r.values?.[b] ?? "");
      if (v.length !== n) throw new Error(`mesh.json's ${t} values for ${b} aren't one a point.`);
      values[b] = v;
    }
    tiers[t] = { points, triangles, bones: r.bones, values };
  }
  return { size: [Number(d.size[0]), Number(d.size[1])], tiers };
}

/** A tier's mesh as WebGL buffers: positions (picture px), texture places (0 to 1) and triangle indices (16-bit, as
 *  the Studio's WebGL 1 draws them, while the points allow; 32-bit above). */
export function meshBuffers(m: TierMesh, w: number, h: number): { pos: Float32Array; uv: Float32Array; index: Uint16Array | Uint32Array } {
  const pos = Float32Array.from(m.points);
  const uv = new Float32Array(pos.length);
  for (let i = 0; i < pos.length; i += 2) {
    uv[i] = pos[i] / w;
    uv[i + 1] = pos[i + 1] / h;
  }
  const index = pos.length / 2 <= 65536 ? Uint16Array.from(m.triangles) : Uint32Array.from(m.triangles);
  return { pos, uv, index };
}

/** The mapped bones' values on a tier's mesh, as the shader's a_m{k} take them: a vec4 buffer each four bones, a
 *  point each, value / 255 (as maps.ts's mapAttributes for a grid). */
export function meshAttributes(m: TierMesh, mapped: string[]): Float32Array[] {
  const n = m.points.length / 2;
  const out = Array.from({ length: Math.ceil(mapped.length / 4) }, () => new Float32Array(n * 4));
  mapped.forEach((bone, q) => {
    const v = m.values[bone];
    if (!v) return;
    const buf = out[q >> 2], c = q & 3;
    for (let k = 0; k < n; k++) buf[k * 4 + c] = v[k] / 255;
  });
  return out;
}

// the meshes made for the preview, by the model's paintings (the same object while they don't change), a tier each
const previewMade = new WeakMap<object, Partial<Record<TierName, TierMesh | null>>>();
let builds = 0;

/** How many tier meshes the preview has built (for the tests: one a tier shown, not five). */
export function meshBuildCount(): number {
  return builds;
}

/** The tier's mesh for the Studio's preview: built from the model's paintings as they are now (not the saved file),
 *  that tier only, kept while the paintings don't change; null when nothing is painted. */
export function previewMesh(m: RigModel, tier: TierName): TierMesh | null {
  if (!m.paint) return null;
  let byTier = previewMade.get(m.paint);
  if (!byTier) previewMade.set(m.paint, (byTier = {}));
  if (byTier[tier] === undefined) {
    const bones = mappedBones(m);
    if (!bones.length) byTier[tier] = null;
    else {
      builds++;
      const paintings = Object.fromEntries(bones.map((b) => [b, decodedPaint(m.paint![b])]));
      byTier[tier] = buildTierMesh(paintings, bones, m.size[0], m.size[1], tier);
    }
  }
  return byTier[tier] ?? null;
}

/** The Mesh view: each edge of the mesh once, as SVG path data in picture px ("M x y L x y" pairs). */
export function meshPath(m: TierMesh): string {
  const seen = new Set<number>(), parts: string[] = [];
  const n = m.points.length / 2;
  for (let t = 0; t < m.triangles.length; t += 3) {
    for (const [a, b] of [[m.triangles[t], m.triangles[t + 1]], [m.triangles[t + 1], m.triangles[t + 2]], [m.triangles[t + 2], m.triangles[t]]]) {
      const k = Math.min(a, b) * n + Math.max(a, b);
      if (seen.has(k)) continue;
      seen.add(k);
      const p = Math.min(a, b), q = Math.max(a, b);
      parts.push(`M${+m.points[2 * p].toFixed(2)} ${+m.points[2 * p + 1].toFixed(2)}L${+m.points[2 * q].toFixed(2)} ${+m.points[2 * q + 1].toFixed(2)}`);
    }
  }
  return parts.join("");
}

/** The Mesh view's words: "High: 3,120 points of 3,600". */
export function meshNote(tier: TierName, m: TierMesh, cap: number): string {
  const name = tier[0].toUpperCase() + tier.slice(1);
  return `${name}: ${(m.points.length / 2).toLocaleString("en-US")} points of ${cap.toLocaleString("en-US")}`;
}

/** A rig painted before the mesh step (1.3.1 or older): bones painted, but no mesh saved beside it yet. The game draws
 *  it as before until it's saved again; the window says so and counts it unsaved. */
export function needsMesh(m: RigModel): boolean {
  return mappedBones(m).length > 0 && !m.meshed;
}

/** The painted bones' paintings, as the game draws them now (from the mesh, at every tier): what What moves reads.
 *  null when nothing is painted. */
export function paintingsDrawn(m: RigModel): Record<string, Uint8Array> | null {
  const bones = mappedBones(m);
  return bones.length ? Object.fromEntries(bones.map((b) => [b, decodedPaint(m.paint![b])])) : null;
}
