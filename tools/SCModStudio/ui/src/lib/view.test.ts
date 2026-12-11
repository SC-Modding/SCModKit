// The Rigs page's zoom (1.3.1): one view (a rectangle of the picture) for Edit, Motion and Preview, its sums here.
import { describe, expect, it } from "vitest";
import { fitTransform, viewTransform } from "./skingl";
import { fitView, panBy, zoomAt, zoomPercent, type View } from "./view";

const W = 1920, H = 1080;
// where a picture point lands in a box, by the clip-space matrix (column-major, float32: a thousandth of a pixel), in
// the box's pixels
function onBox(v: View, bw: number, bh: number, [x, y]: [number, number]): [number, number] {
  const m = viewTransform(v, bw, bh);
  const cx = m[0] * x + m[4] * y + m[12], cy = m[1] * x + m[5] * y + m[13];
  return [((cx + 1) / 2) * bw, ((1 - cy) / 2) * bh];
}

describe("the view", () => {
  it("is the whole picture at Fit, 100%", () => {
    expect(fitView(W, H)).toEqual({ x: 0, y: 0, w: W, h: H });
    expect(zoomPercent(fitView(W, H), W)).toBe(100);
  });

  it("zooms around the point under the pointer: it stays where it was in the box", () => {
    const v0 = fitView(W, H), at: [number, number] = [600, 300];
    const v = zoomAt(v0, W, H, at, 3);
    const [a, b] = [onBox(v0, 800, 450, at), onBox(v, 800, 450, at)];
    expect(b[0]).toBeCloseTo(a[0], 3);
    expect(b[1]).toBeCloseTo(a[1], 3);
    expect(zoomPercent(v, W)).toBe(Math.round(1.2 ** 3 * 100));
  });

  it("stops at 1600%, and never goes smaller than Fit", () => {
    expect(zoomPercent(zoomAt(fitView(W, H), W, H, [960, 540], 30), W)).toBe(1600);
    expect(zoomAt(fitView(W, H), W, H, [960, 540], -5)).toEqual(fitView(W, H));
  });

  it("keeps the picture in view: its centre never leaves the picture", () => {
    const v = zoomAt(fitView(W, H), W, H, [960, 540], 10);
    const far = panBy(v, W, H, -5000, -5000);
    expect(far.x + far.w / 2).toBeGreaterThanOrEqual(0);
    expect(far.y + far.h / 2).toBeGreaterThanOrEqual(0);
    const other = panBy(v, W, H, 5000, 5000);
    expect(other.x + other.w / 2).toBeLessThanOrEqual(W);
    expect(other.y + other.h / 2).toBeLessThanOrEqual(H);
    expect(other.w).toBe(v.w);
  });

  it("is today's fit at Fit", () => {
    expect(Array.from(viewTransform(fitView(W, H), 800, 450))).toEqual(Array.from(fitTransform(W, H, 800, 450)));
  });

  it("keeps the view's centre in the box's centre when the panel is resized", () => {
    const v = zoomAt(fitView(W, H), W, H, [700, 250], 6);
    const c: [number, number] = [v.x + v.w / 2, v.y + v.h / 2];
    for (const [bw, bh] of [[800, 450], [1000, 450], [640, 700]]) {
      const [x, y] = onBox(v, bw, bh, c);
      expect(x).toBeCloseTo(bw / 2, 3);
      expect(y).toBeCloseTo(bh / 2, 3);
    }
  });
});
