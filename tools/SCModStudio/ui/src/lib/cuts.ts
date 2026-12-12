// Rigs stage 2: a painted part cut out of the rig's picture, its hole filled. A port of the kit's pure cut maths
// (scmk_67_rig.rpy: _scmk_rig_cut_alpha, _scmk_rig_cut_box, _scmk_rig_fill, _scmk_rig_cut_pictures), kept byte for byte
// the same (cuts.test.ts against fixtures/cuts.json, from the kit's own maths): every sum in the same order, the same
// rounding. RGBA bytes are row-major with straight alpha; a box is [x0, y0, x1, y1] in the picture's pixels, x1 and y1
// left out; a painting is one byte a pixel at a quarter of the picture.

export type Box = [number, number, number, number];

/** 1.4.5 part 2: a piece's shape: a painting (a quarter of the picture) read as a cut bone's, or a mask (the picture's
 *  size, one byte a pixel: a shape file's alpha, or the piece's art placed on its picture, artMask) cut where it's
 *  above 0, its bytes the cut's alpha. */
export interface Shape { kind: "paint" | "mask"; data: Uint8Array; w: number; h: number }

/** 1.4.5 part 2: a piece's own drawing on one picture, its box's pixels placed at x, y (inside the picture). */
export interface Art { rgba: Uint8ClampedArray; w: number; h: number; x: number; y: number }

/** A cut for cutPictures: the piece's name, its shape, a prepared fill (its pixels placed at x, y) or null, and (part
 *  2) its art on this picture or null (then its shape is the art's mask). */
export interface CutIn {
  name: string;
  shape: Shape;
  fill: { rgba: Uint8ClampedArray; w: number; h: number; x: number; y: number } | null;
  art?: Art | null;
}

const clamp = (v: number, lo: number, hi: number) => Math.min(Math.max(v, lo), hi);

/** For each picture x of the box: the two painting columns it reads and their weights (bilinear at the pixel's
 *  centre, u = (x + 0.5) / 4 - 0.5, clamped at the edge). */
function cutCols(pw: number, box: Box): [number, number, number, number][] {
  const cols: [number, number, number, number][] = [];
  for (let x = box[0]; x < box[2]; x++) {
    const u = (x + 0.5) / 4 - 0.5;
    const i = Math.floor(u);
    const f = u - i;
    cols.push([clamp(i, 0, pw - 1), clamp(i + 1, 0, pw - 1), 1 - f, f]);
  }
  return cols;
}

/** The cut's alpha over box, one byte a pixel: the painting sampled bilinearly at each pixel's centre, rounded, then
 *  only where it's over half (128 to 255 painted -> 1 to 255 cut): a bone's soft reach isn't cut out with the part. */
export function cutAlpha(paint: Uint8Array, pw: number, ph: number, box: Box): Uint8Array {
  const cols = cutCols(pw, box);
  const across = new Map<number, number[]>();
  const row = (j: number) => {
    let r = across.get(j);
    if (!r) {
      const o = j * pw;
      r = cols.map(([a, b, wa, wb]) => wa * paint[o + a] + wb * paint[o + b]);
      across.set(j, r);
    }
    return r;
  };
  const bw = box[2] - box[0];
  const out = new Uint8Array(bw * Math.max(box[3] - box[1], 0));
  let n = 0;
  for (let y = box[1]; y < box[3]; y++) {
    const v = (y + 0.5) / 4 - 0.5;
    const j = Math.floor(v);
    const f = v - j;
    const r0 = row(clamp(j, 0, ph - 1)), r1 = row(clamp(j + 1, 0, ph - 1));
    const g = 1 - f;
    for (let x = 0; x < bw; x++) out[n++] = Math.max(0, 2 * Math.floor(g * r0[x] + f * r1[x] + 0.5) - 255);
  }
  return out;
}

function anyIn(a: ArrayLike<number>, from: number, to: number): boolean {
  for (let i = from; i < to; i++) if (a[i]) return true;
  return false;
}

function firstLast(a: ArrayLike<number>, from: number, to: number): [number, number] {
  let lo = from;
  while (lo < to && !a[lo]) lo++;
  let hi = to - 1;
  while (hi >= from && !a[hi]) hi--;
  return [lo - from, hi - from];
}

/** The smallest box holding every pixel whose cut alpha is above 0, grown by margin, clipped; null if none. */
export function cutBox(paint: Uint8Array, pw: number, ph: number, w: number, h: number, margin = 0): Box | null {
  const rows: number[] = [];
  for (let j = 0; j < ph; j++) if (anyIn(paint, j * pw, (j + 1) * pw)) rows.push(j);
  if (!rows.length) return null;
  let lo = pw, hi = -1;
  for (const j of rows) {
    const [a, b] = firstLast(paint, j * pw, (j + 1) * pw);
    lo = Math.min(lo, a);
    hi = Math.max(hi, b);
  }
  // a pixel reads the painting columns floor(u) and floor(u) + 1: these reach every one that can show
  const near: Box = [Math.max(4 * lo - 4, 0), Math.max(4 * rows[0] - 4, 0), Math.min(4 * hi + 8, w), Math.min(4 * rows[rows.length - 1] + 8, h)];
  const a = cutAlpha(paint, pw, ph, near);
  const bw = near[2] - near[0];
  const ys: number[] = [];
  for (let y = 0; y < near[3] - near[1]; y++) if (anyIn(a, y * bw, (y + 1) * bw)) ys.push(y);
  if (!ys.length) return null;
  let x0 = bw, x1 = 0;
  for (const y of ys) {
    const [f, l] = firstLast(a, y * bw, (y + 1) * bw);
    x0 = Math.min(x0, f);
    x1 = Math.max(x1, l + 1);
  }
  return [Math.max(near[0] + x0 - margin, 0), Math.max(near[1] + ys[0] - margin, 0),
    Math.min(near[0] + x1 + margin, w), Math.min(near[1] + ys[ys.length - 1] + 1 + margin, h)];
}

/** One level coarser: each cell the sum of its up to four children (whole numbers: exact in any order). */
function pull(c: number[], w: number, h: number): number[] {
  const w2 = (w + 1) >> 1, h2 = (h + 1) >> 1;
  const out = new Array<number>(w2 * h2);
  let n = 0;
  for (let y = 0; y < h2; y++) {
    const o0 = 2 * y * w, o1 = (2 * y + 1) * w, has1 = 2 * y + 1 < h;
    for (let x = 0; x < w2; x++) {
      const a = c[o0 + 2 * x], b = 2 * x + 1 < w ? c[o0 + 2 * x + 1] : 0;
      const d = has1 ? c[o1 + 2 * x] : 0, e = has1 && 2 * x + 1 < w ? c[o1 + 2 * x + 1] : 0;
      out[n++] = a + b + d + e;
    }
  }
  return out;
}

/** A coarser level spread to w x h, bilinear: 3/4 of the parent, 1/4 of the next one over, across then down. */
function up(F: number[], w2: number, h2: number, w: number, h: number): number[] {
  const pairs = (n: number, n2: number): [number, number, number, number][] => {
    const out: [number, number, number, number][] = [];
    for (let x = 0; x < n; x++) {
      const i = x >> 1;
      out.push(x % 2 ? [i, Math.min(i + 1, n2 - 1), 0.75, 0.25] : [Math.max(i - 1, 0), i, 0.25, 0.75]);
    }
    return out;
  };
  const across = pairs(w, w2), down = pairs(h, h2);
  const rows = new Map<number, number[]>();
  const row = (j: number) => {
    let r = rows.get(j);
    if (!r) {
      const o = j * w2;
      r = across.map(([a, b, wa, wb]) => wa * F[o + a] + wb * F[o + b]);
      rows.set(j, r);
    }
    return r;
  };
  const out = new Array<number>(w * h);
  let n = 0;
  for (const [a, b, wa, wb] of down) {
    const p = row(a), q = row(b);
    for (let x = 0; x < w; x++) out[n++] = wa * p[x] + wb * q[x];
  }
  return out;
}

/** A filled pixel's alpha (0 to 255) settled toward see-through or the surround's most (amax): smoothstep from 35% to
 *  65% of it, so where a hole meets both art and background there's a clear edge between them, never a half-clear
 *  haze (and a hole in a uniform half-clear shadow stays half-clear). */
function settle(fa: number, amax = 255): number {
  if (amax <= 0) return 0;
  const t = Math.min(Math.max((fa / amax - 0.35) / 0.3, 0), 1);
  return Math.floor(t * t * (3 - 2 * t) * amax + 0.5);
}

/** The hole filled from its edge, push-pull (premultiplied: see-through stays see-through); hole above 0 is unknown.
 *  The known pixels come back as they were. */
export function fillHole(rgba: Uint8ClampedArray, bw: number, bh: number, hole: Uint8Array): Uint8ClampedArray {
  const n = bw * bh;
  const known = new Array<number>(n), A = new Array<number>(n);
  const R = new Array<number>(n), G = new Array<number>(n), B = new Array<number>(n);
  for (let i = 0; i < n; i++) {
    known[i] = hole[i] ? 0 : 1;
    A[i] = rgba[4 * i + 3] * known[i];
    R[i] = rgba[4 * i] * A[i];
    G[i] = rgba[4 * i + 1] * A[i];
    B[i] = rgba[4 * i + 2] * A[i];
  }
  let chans = [R, G, B, A, known];
  const levels: [number, number, number[][]][] = [[bw, bh, chans]];
  let w = bw, h = bh;
  while (w > 1 || h > 1) {
    const ww = w, hh = h;
    chans = chans.map((c) => pull(c, ww, hh));
    w = (w + 1) >> 1;
    h = (h + 1) >> 1;
    levels.push([w, h, chans]);
  }
  let F: number[][] | null = null;
  let pw2 = 0, ph2 = 0;
  for (let l = levels.length - 1; l >= 0; l--) {
    const [lw, lh, cs] = levels[l];
    const K = cs[4];
    if (F === null) {
      F = cs.slice(0, 4).map((c) => c.map((p, i) => (K[i] ? p / K[i] : 0)));
    } else {
      const prev: number[][] = F;
      F = cs.slice(0, 4).map((c, ch) => {
        const u = up(prev[ch], pw2, ph2, lw, lh);
        return c.map((p, i) => (K[i] ? p / K[i] : u[i]));
      });
    }
    pw2 = lw;
    ph2 = lh;
  }
  const [Fr, Fg, Fb, Fa] = F!;
  const out = new Uint8ClampedArray(rgba);
  let amax = 0;
  for (let i = 0; i < n; i++) if (!hole[i]) amax = Math.max(amax, rgba[4 * i + 3]);
  for (let i = 0; i < n; i++) {
    if (!hole[i]) continue;
    const ao = settle(Fa[i], amax);
    out[4 * i + 3] = ao;
    out[4 * i] = ao ? Math.min(255, Math.floor(Fr[i] / Fa[i] + 0.5)) : 0;
    out[4 * i + 1] = ao ? Math.min(255, Math.floor(Fg[i] / Fa[i] + 0.5)) : 0;
    out[4 * i + 2] = ao ? Math.min(255, Math.floor(Fb[i] / Fa[i] + 0.5)) : 0;
  }
  return out;
}

/** 1.4.5 part 2: a shape's box on a w x h picture: a painting's as cutBox; a mask's the smallest box holding every
 *  byte above 0; null if none (the kit's _scmk_rig_shape_box). */
export function shapeBox(s: Shape, w: number, h: number): Box | null {
  if (s.kind === "paint") return cutBox(s.data, s.w, s.h, w, h);
  let x0 = w, y0 = -1, x1 = 0, y1 = -1;
  for (let y = 0; y < h; y++) {
    let lo = -1, hi = -1;
    for (let x = 0; x < w; x++) if (s.data[y * w + x]) { if (lo < 0) lo = x; hi = x; }
    if (lo < 0) continue;
    if (y0 < 0) y0 = y;
    y1 = y;
    x0 = Math.min(x0, lo);
    x1 = Math.max(x1, hi + 1);
  }
  return y0 < 0 ? null : [x0, y0, x1, y1 + 1];
}

/** 1.4.5 part 2: a shape's cut alpha over box: a painting's as cutAlpha; a mask's own bytes. */
export function shapeAlpha(s: Shape, w: number, box: Box): Uint8Array {
  if (s.kind === "paint") return cutAlpha(s.data, s.w, s.h, box);
  const bw = box[2] - box[0], out = new Uint8Array(bw * (box[3] - box[1]));
  for (let y = box[1]; y < box[3]; y++) out.set(s.data.subarray(y * w + box[0], y * w + box[2]), (y - box[1]) * bw);
  return out;
}

/** 1.4.5 part 2: a piece's art placed on a w x h picture: its alpha as a mask (the piece's shape on that picture). */
export function artMask(art: Art, w: number, h: number): Shape {
  const data = new Uint8Array(w * h);
  for (let y = 0; y < art.h; y++)
    for (let x = 0; x < art.w; x++) data[(art.y + y) * w + art.x + x] = art.rgba[(y * art.w + x) * 4 + 3];
  return { kind: "mask", data, w, h };
}

/** The picture cut: base (every cut's hole replaced by its fill: a prepared one where given, else the built-in fill
 *  over the box grown by 16 px, every cut's hole there unknown) and each part (the picture seen through its cut's
 *  alpha, see-through outside its box; part 2: a piece's art, placed), in the cuts' order. */
export function cutPictures(rgba: Uint8ClampedArray, w: number, h: number, cuts: CutIn[]):
  { base: Uint8ClampedArray; parts: { name: string; rgba: Uint8ClampedArray; box: Box }[] } {
  const made: (CutIn & { box: Box })[] = [];
  for (const c of cuts) {
    const box = shapeBox(c.shape, w, h);
    if (box) made.push({ ...c, box });
  }
  const base = new Uint8ClampedArray(rgba);
  const parts: { name: string; rgba: Uint8ClampedArray; box: Box }[] = [];
  for (const c of made) {
    const box = c.box;
    const bw = box[2] - box[0];
    const alpha = shapeAlpha(c.shape, w, box);
    const part = new Uint8ClampedArray(w * h * 4);
    const art = c.art ?? null;
    for (let y = box[1]; y < box[3]; y++) {
      if (art) {
        // the piece's own drawing, placed: its pixels, not the picture's
        const j0 = ((y - art.y) * art.w + box[0] - art.x) * 4;
        part.set(art.rgba.subarray(j0, j0 + bw * 4), (y * w + box[0]) * 4);
        continue;
      }
      for (let x = box[0]; x < box[2]; x++) {
        const i = (y * w + x) * 4, a = alpha[(y - box[1]) * bw + (x - box[0])];
        part[i] = rgba[i];
        part[i + 1] = rgba[i + 1];
        part[i + 2] = rgba[i + 2];
        part[i + 3] = Math.floor(rgba[i + 3] * a / 255 + 0.5);
      }
    }
    parts.push({ name: c.name, rgba: part, box });
    // (none needed when a prepared fill covers the whole box)
    const f0 = c.fill;
    const covered = !!f0 && f0.x <= box[0] && f0.y <= box[1] && f0.x + f0.w >= box[2] && f0.y + f0.h >= box[3];
    const g: Box = [Math.max(box[0] - 16, 0), Math.max(box[1] - 16, 0), Math.min(box[2] + 16, w), Math.min(box[3] + 16, h)];
    const gw = g[2] - g[0], gh = g[3] - g[1];
    const hole = new Uint8Array(gw * gh);
    for (const o of covered ? [] : made) {
      const ob = o.box;
      if (ob[0] < g[2] && ob[2] > g[0] && ob[1] < g[3] && ob[3] > g[1]) {
        const oa = shapeAlpha(o.shape, w, g);
        for (let i = 0; i < hole.length; i++) hole[i] = hole[i] || oa[i] ? 1 : 0;
      }
    }
    const region = new Uint8ClampedArray(gw * gh * 4);
    for (let y = g[1]; y < g[3]; y++) region.set(rgba.subarray((y * w + g[0]) * 4, (y * w + g[2]) * 4), (y - g[1]) * gw * 4);
    // (1.4.5) a see-through pixel under a cut had nothing in front of it: known (see-through), not filled
    for (let i = 0; i < hole.length; i++) hole[i] = hole[i] && region[i * 4 + 3] ? 1 : 0;
    const filled = covered ? region : fillHole(region, gw, gh, hole);
    const f = c.fill;
    for (let y = box[1]; y < box[3]; y++) {
      for (let x = box[0]; x < box[2]; x++) {
        if (!alpha[(y - box[1]) * bw + (x - box[0])]) continue;
        const i = (y * w + x) * 4;
        if (!rgba[i + 3]) continue;                       // see-through: it stays so (nothing was in front)
        if (f && f.x <= x && x < f.x + f.w && f.y <= y && y < f.y + f.h) {
          base.set(f.rgba.subarray(((y - f.y) * f.w + (x - f.x)) * 4, ((y - f.y) * f.w + (x - f.x)) * 4 + 4), i);
        } else {
          base.set(filled.subarray(((y - g[1]) * gw + (x - g[0])) * 4, ((y - g[1]) * gw + (x - g[0])) * 4 + 4), i);
        }
      }
    }
  }
  return { base, parts };
}
