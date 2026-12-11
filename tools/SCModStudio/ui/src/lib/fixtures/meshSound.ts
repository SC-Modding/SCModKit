// A mesh is sound (test-only): one winding, positive areas summing to the picture, every inner edge in exactly two
// triangles, every point inside, the corners points, no point inside another triangle's edge (no T-junction).
import { expect } from "vitest";
import type { TierMesh } from "../mesh";

export const pt = (m: TierMesh, i: number): [number, number] => [m.points[2 * i], m.points[2 * i + 1]];
const area = (a: [number, number], b: [number, number], c: [number, number]) =>
  ((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / 2;

// no crack: one winding, positive areas summing to the picture, every inner edge in exactly two triangles, every
// point inside, the corners points, and no point inside another triangle's edge (no T-junction)
export function expectSound(m: TierMesh, W: number, H: number) {
  const n = m.points.length / 2;
  let sum = 0;
  const edges = new Map<string, number>();
  for (let t = 0; t < m.triangles.length; t += 3) {
    const [a, b, c] = [m.triangles[t], m.triangles[t + 1], m.triangles[t + 2]];
    expect(Math.max(a, b, c)).toBeLessThan(n);
    const s = area(pt(m, a), pt(m, b), pt(m, c));
    expect(s).toBeGreaterThan(0);
    sum += s;
    for (const [p, q] of [[a, b], [b, c], [c, a]]) {
      const k = p < q ? `${p},${q}` : `${q},${p}`;
      edges.set(k, (edges.get(k) ?? 0) + 1);
    }
  }
  expect(Math.abs(sum - W * H)).toBeLessThan(1e-3 * W * H);
  const onBorder = (p: [number, number]) => p[0] < 1e-6 || p[1] < 1e-6 || Math.abs(p[0] - W) < 1e-6 || Math.abs(p[1] - H) < 1e-6;
  for (const [k, count] of edges) {
    const [p, q] = k.split(",").map(Number);
    const border = onBorder(pt(m, p)) && onBorder(pt(m, q)) && (Math.abs(pt(m, p)[0] - pt(m, q)[0]) < 1e-6 || Math.abs(pt(m, p)[1] - pt(m, q)[1]) < 1e-6);
    expect(count, k).toBe(border ? 1 : 2);
  }
  for (let i = 0; i < n; i++) {
    const [x, y] = pt(m, i);
    expect(x).toBeGreaterThanOrEqual(-1e-6);
    expect(y).toBeGreaterThanOrEqual(-1e-6);
    expect(x).toBeLessThanOrEqual(W + 1e-6);
    expect(y).toBeLessThanOrEqual(H + 1e-6);
  }
  for (const corner of [[0, 0], [W, 0], [0, H], [W, H]]) {
    expect([...Array(n).keys()].some((i) => Math.hypot(pt(m, i)[0] - corner[0], pt(m, i)[1] - corner[1]) < 1e-6)).toBe(true);
  }
  // T-junctions: a point strictly inside a triangle edge's span, on its line (points bucketed by 16 px squares)
  const B = 16, buckets = new Map<number, number[]>();
  for (let i = 0; i < n; i++) {
    const k = Math.floor(pt(m, i)[0] / B) * 100000 + Math.floor(pt(m, i)[1] / B);
    (buckets.get(k) ?? buckets.set(k, []).get(k)!).push(i);
  }
  for (const k of edges.keys()) {
    const [p, q] = k.split(",").map(Number);
    const [a, b] = [pt(m, p), pt(m, q)];
    const near: number[] = [];
    for (let bx = Math.floor(Math.min(a[0], b[0]) / B); bx <= Math.floor(Math.max(a[0], b[0]) / B); bx++) {
      for (let by = Math.floor(Math.min(a[1], b[1]) / B); by <= Math.floor(Math.max(a[1], b[1]) / B); by++) near.push(...(buckets.get(bx * 100000 + by) ?? []));
    }
    for (const i of near) {
      const c = pt(m, i);
      if (i === p || i === q) continue;
      const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
      const off = Math.abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / len;
      const along = ((c[0] - a[0]) * (b[0] - a[0]) + (c[1] - a[1]) * (b[1] - a[1])) / (len * len);
      expect(off < 1e-6 && along > 1e-6 && along < 1 - 1e-6, `point ${i} inside edge ${k}`).toBe(false);
    }
  }
}

