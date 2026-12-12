// Rigs 1.4.5 part 2: a bound piece's art past its bone's painting bends with that bone. Each mesh point of the piece
// reads its weights at its spread point, the nearest point of the bone's painting painted over half, as the kit's
// _scmk_rig_spread_point says (spread.test.ts against fixtures/cuts.json, from the kit's own maths); the mapped bones'
// values are read there too, as the kit reads its mesh and maps.
import type { Box } from "./cuts";
import type { TierMesh } from "./mesh";

/** Where a piece's point (x, y) reads its weights: the painting's cell (x / 4, y / 4) (clamped) painted 128 or more,
 *  (x, y) itself; else the centre of the nearest cell painted 128 or more (squared distance in cells; a tie: the lowest
 *  row, then the lowest column); none painted, (x, y). */
export function spreadPoint(paint: Uint8Array, pw: number, ph: number, x: number, y: number): [number, number] {
  const i = Math.min(Math.max(Math.floor(x / 4), 0), pw - 1);
  const j = Math.min(Math.max(Math.floor(y / 4), 0), ph - 1);
  if (paint[j * pw + i] >= 128) return [x, y];
  let best: [number, number, number] | null = null;
  const better = (c: [number, number, number]) =>
    !best || c[0] < best[0] || (c[0] === best[0] && (c[1] < best[1] || (c[1] === best[1] && c[2] < best[2])));
  for (let r = 1; r <= Math.max(pw, ph); r++) {
    if (best && r * r > best[0]) break;
    for (let jj = Math.max(j - r, 0); jj <= Math.min(j + r, ph - 1); jj++) {
      const edge = jj === j - r || jj === j + r;
      const cols = edge ? null : [i - r, i + r].filter((c) => c >= 0 && c < pw);
      const from = edge ? Math.max(i - r, 0) : 0, to = edge ? Math.min(i + r, pw - 1) : -1;
      const visit = (ii: number) => {
        if (paint[jj * pw + ii] < 128) return;
        const c: [number, number, number] = [(ii - i) * (ii - i) + (jj - j) * (jj - j), jj, ii];
        if (better(c)) best = c;
      };
      if (cols) cols.forEach(visit);
      else for (let ii = from; ii <= to; ii++) visit(ii);
    }
  }
  if (!best) return [x, y];
  const b: [number, number, number] = best;
  return [4 * b[2] + 1.5, 4 * b[1] + 1.5];
}

/** The points of the triangles over box (a part's box: elsewhere the part is see-through, nothing of it to bend). */
export function spreadNeed(pos: ArrayLike<number>, index: ArrayLike<number>, box: Box): Set<number> {
  const need = new Set<number>();
  const [x0, y0, x1, y1] = box;
  for (let t = 0; t + 2 < index.length; t += 3) {
    const a = index[t], b = index[t + 1], c = index[t + 2];
    const xs = [pos[2 * a], pos[2 * b], pos[2 * c]], ys = [pos[2 * a + 1], pos[2 * b + 1], pos[2 * c + 1]];
    if (Math.min(...xs) <= x1 && Math.max(...xs) >= x0 && Math.min(...ys) <= y1 && Math.max(...ys) >= y0) {
      need.add(a);
      need.add(b);
      need.add(c);
    }
  }
  return need;
}

/** Each point's spread point (x y a point) for the points in need, the rest the point itself: the a_wpos buffer. */
export function spreadPositions(paint: Uint8Array, pw: number, ph: number, pos: ArrayLike<number>, need: Set<number>): Float32Array {
  const out = new Float32Array(pos.length);
  for (let n = 0; n < pos.length / 2; n++) {
    const [x, y] = need.has(n) ? spreadPoint(paint, pw, ph, pos[2 * n], pos[2 * n + 1]) : [pos[2 * n], pos[2 * n + 1]];
    out[2 * n] = x;
    out[2 * n + 1] = y;
  }
  return out;
}

/** A painted bone's value (0 to 255) at (x, y) on a tier's mesh: straight between its triangle's three points (the
 *  first triangle holding the point, else the nearest to holding it), as the kit's mesh_value. */
export function meshValueAt(m: TierMesh, bone: string, x: number, y: number): number {
  const v = m.values[bone];
  if (!v) return 0;
  const p = m.points, tris = m.triangles;
  let best: [number, number] | null = null;
  for (let t = 0; t < tris.length; t += 3) {
    const a = tris[t], b = tris[t + 1], c = tris[t + 2];
    const ax = p[2 * a], ay = p[2 * a + 1], bx = p[2 * b], by = p[2 * b + 1], cx = p[2 * c], cy = p[2 * c + 1];
    const den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy);
    if (den === 0) continue;
    const la = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / den;
    const lb = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / den;
    const lc = 1 - la - lb;
    const worst = Math.min(la, lb, lc);
    if (!best || worst > best[0]) best = [worst, la * v[a] + lb * v[b] + lc * v[c]];
    if (worst >= -1e-9) break;
  }
  return best ? best[1] : 0;
}

/** A map's value (0 to 255) at (x, y): straight between the grid's points around it, as the kit's _map_value. */
export function mapValueAt(values: Uint8Array, cols: number, rows: number, w: number, h: number, x: number, y: number): number {
  const fx = Math.min(Math.max(x / w * (cols - 1), 0), cols - 1);
  const fy = Math.min(Math.max(y / h * (rows - 1), 0), rows - 1);
  const i = Math.min(Math.floor(fx), cols - 2), j = Math.min(Math.floor(fy), rows - 2);
  const u = fx - i, t = fy - j;
  const a = values[j * cols + i], b = values[j * cols + i + 1], c = values[(j + 1) * cols + i], d = values[(j + 1) * cols + i + 1];
  return (a * (1 - u) + b * u) * (1 - t) + (c * (1 - u) + d * u) * t;
}

/** The mapped bones' values (vec4 buffers, as mapAttributes and meshAttributes give them) read at each point's spread
 *  point where it isn't the point itself; valueAt(bone, x, y) gives 0 to 255. */
export function spreadValues(bufs: Float32Array[], mapped: string[], pos: ArrayLike<number>, wpos: Float32Array,
                             need: Set<number>, valueAt: (bone: string, x: number, y: number) => number): Float32Array[] {
  const out = bufs.map((b) => new Float32Array(b));
  mapped.forEach((bone, q) => {
    const buf = out[q >> 2], c = q & 3;
    if (!buf) return;
    for (const n of need) {
      const qx = wpos[2 * n], qy = wpos[2 * n + 1];
      if (qx === Math.fround(pos[2 * n]) && qy === Math.fround(pos[2 * n + 1])) continue;
      buf[n * 4 + c] = valueAt(bone, qx, qy) / 255;
    }
  });
  return out;
}
