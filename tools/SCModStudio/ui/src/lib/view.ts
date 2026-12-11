// The Rigs page's zoom (1.3.1): one view, a rectangle of the picture (picture pixels), shared by Edit, Motion and
// Preview. Fit is the whole picture; zoomed in, the view is smaller, never under a sixteenth of the picture's width;
// its centre never leaves the picture, so at least a quarter of the panel shows it. Not saved, not an undo step.
export type View = { x: number; y: number; w: number; h: number };

const STEP = 1.2;                // a wheel notch
const MOST = 16;                 // 1600% of Fit

export function fitView(W: number, H: number): View {
  return { x: 0, y: 0, w: W, h: H };
}

function kept(v: View, W: number, H: number): View {
  const cx = Math.min(Math.max(v.x + v.w / 2, 0), W), cy = Math.min(Math.max(v.y + v.h / 2, 0), H);
  return { x: cx - v.w / 2, y: cy - v.h / 2, w: v.w, h: v.h };
}

/** `notches` wheel notches (positive: in) around the picture point `at`, which keeps its place in the panel. */
export function zoomAt(v: View, W: number, H: number, at: [number, number], notches: number): View {
  const w = Math.min(W, Math.max(W / MOST, v.w / STEP ** notches));
  if (w >= W) return fitView(W, H);
  const k = w / v.w;
  return kept({ x: at[0] - (at[0] - v.x) * k, y: at[1] - (at[1] - v.y) * k, w, h: v.h * k }, W, H);
}

/** The view moved by (dx, dy) picture pixels. */
export function panBy(v: View, W: number, H: number, dx: number, dy: number): View {
  return kept({ ...v, x: v.x + dx, y: v.y + dy }, W, H);
}

/** The zoom as a percentage of Fit. */
export function zoomPercent(v: View, W: number): number {
  return Math.round((W / v.w) * 100);
}
