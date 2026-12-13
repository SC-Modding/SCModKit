// Painting what a bone moves (1.3 C). A bone's painting is an alpha (one byte a pixel) at a quarter of the picture's
// size, full paint (255) meaning the bone owns that spot: a pull of 20, against a plain circle's 1 at most. The game
// never reads it (part C): on each stroke's release it becomes at most 8 soft dabs, skin.json's "dabs", which the kit
// draws on every card and tier. The painting itself is kept in the rig folder (paint/<bone>.png) for later.
import { toBase64 } from "./masks";
import { setCircle, type Circle, type Dab, type RigModel } from "./rig";

export const SCALE = 4;                  // picture pixels a painting's pixel
export const FULL = 20;                  // full paint's pull
export const TOKEN = 0.001;              // a painted bone's circle: kept so "dabs" names a bone of "skin", pulls nothing
export const BONE_DABS = 8, MAX_DABS = 32;      // the kit's SCMK_RIG_BONE_DABS and SCMK_RIG_MAX_DABS
const RADII = [20, 30, 45, 70, 100, 150, 220, 300, 400];
const PAINT_NAME = /^[a-z][a-z0-9_]*$/;  // the core's rule for paint/<bone>.png

/** A painting's size for a picture: a quarter, rounded up. */
export function paintSize(w: number, h: number): [number, number] {
  return [Math.ceil(w / SCALE), Math.ceil(h / SCALE)];
}

const smooth = (t: number) => (t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t));

/** A stroke of the round brush (its diameter `size` picture pixels, 10 to 300) through `points` (picture pixels):
 *  paint toward full, or erase toward nothing. `hardness` (0 to 100, mesh step): the brush is full out to that share
 *  of its radius, then fades to its rim (at 100 over its last 8 px, half the radius for a tiny brush); 0 is the soft
 *  brush, fading from its middle. Erasing takes everything at least in the brush's middle half. */
export function stroke(alpha: Uint8Array, pw: number, ph: number, points: [number, number][], size: number,
                       erase: boolean, hardness = 0): void {
  const R = Math.min(300, Math.max(10, size)) / 2;
  const h = Math.min(100, Math.max(0, hardness)) / 100;
  const fade = h > 0 ? Math.max(R * (1 - h), Math.min(8, R / 2)) : R;     // the soft rim's width
  const full = R - fade;                                                   // full strength out to here
  const erased = Math.max(R / 2, full);                                    // erased entirely out to here
  const dabAt = (x: number, y: number) => {
    const i0 = Math.max(0, Math.floor((x - R) / SCALE)), i1 = Math.min(pw - 1, Math.ceil((x + R) / SCALE));
    const j0 = Math.max(0, Math.floor((y - R) / SCALE)), j1 = Math.min(ph - 1, Math.ceil((y + R) / SCALE));
    for (let j = j0; j <= j1; j++) {
      for (let i = i0; i <= i1; i++) {
        const d = Math.hypot(i * SCALE + SCALE / 2 - x, j * SCALE + SCALE / 2 - y);
        if (d >= R) continue;
        const k = j * pw + i;
        // painting goes toward full by the brush's falloff past its full part; erasing takes away everything inside
        // its erased part, whatever was there (a faint pull too), then less and less to the edge (1.3.1: it used to cap
        // at the falloff, which left a bone's usual pull everywhere but the brush's very middle)
        if (erase) alpha[k] = Math.round(alpha[k] * smooth((d - erased) / (R - erased)));
        else alpha[k] = Math.max(alpha[k], Math.round((1 - smooth((d - full) / (R - full))) * 255));
      }
    }
  };
  points.forEach(([x, y], n) => {
    if (n === 0) return dabAt(x, y);
    const [px, py] = points[n - 1];
    const steps = Math.max(1, Math.ceil(Math.hypot(x - px, y - py) / (R / 2)));
    for (let s = 1; s <= steps; s++) dabAt(px + ((x - px) * s) / steps, py + ((y - py) * s) / steps);
  });
}

/** A reach circle as paint: its soft shape, its strength as a share of full (capped at full). */
export function circleToPaint(c: Circle, pw: number, ph: number): Uint8Array {
  const a = new Uint8Array(pw * ph);
  const peak = Math.min(c.s ?? 1, FULL) / FULL * 255;
  for (let j = 0; j < ph; j++) {
    for (let i = 0; i < pw; i++) {
      const dx = i * SCALE + SCALE / 2 - c.x, dy = j * SCALE + SCALE / 2 - c.y;
      a[j * pw + i] = Math.round(Math.exp(-(dx * dx + dy * dy) / (c.r * c.r)) * peak);
    }
  }
  return a;
}

/** A painting as at most 8 soft dabs, kept inside what was painted. Each dab goes where the leftover is high and
 *  deep inside the painting (the leftover times the square root of the distance to the nearest unpainted spot: a
 *  filled region's middle, not its first corner); its radius is the one of RADII that takes the most off (within
 *  three radii) but no more than half of (its depth + 30 px), so its pull is under 1 from about 40 px past the
 *  painted edge; its strength is the leftover there. Until the largest leftover is under 5% of the painting's own
 *  most (and of a plain circle's pull, 0.05). Picture pixels, strength to a hundredth. */
export function fitDabs(alpha: Uint8Array, pw: number, ph: number): Dab[] {
  const L = new Float32Array(pw * ph);
  let peak = 0;
  for (let k = 0; k < L.length; k++) {
    L[k] = (alpha[k] / 255) * FULL;
    if (L[k] > peak) peak = L[k];
  }
  const depth = inside(alpha, pw, ph);
  const stop = Math.max(0.05, 0.05 * peak);
  const out: Dab[] = [];
  while (out.length < BONE_DABS) {
    let most = 0, best = 0, at = -1;
    for (let k = 0; k < L.length; k++) {
      if (L[k] > most) most = L[k];
      const score = L[k] * Math.sqrt(depth[k]);
      if (L[k] > 0 && score > best) { best = score; at = k; }
    }
    if (at < 0 || most < stop) break;
    const ci = at % pw, cj = (at - ci) / pw, s = L[at];
    const most_r = Math.max(RADII[0], (depth[at] * SCALE + 30) / 2);
    let bestR = RADII[0], bestDrop = -Infinity;
    for (const r of RADII) {
      if (r > most_r) break;
      let drop = 0;
      each(ci, cj, r, pw, ph, (k, g) => { drop += 2 * L[k] * s * g - s * s * g * g; });
      if (drop > bestDrop) { bestDrop = drop; bestR = r; }
    }
    each(ci, cj, bestR, pw, ph, (k, g) => { L[k] -= s * g; });
    const st = Math.round(s * 100) / 100;
    if (st > 0) out.push([ci * SCALE + SCALE / 2, cj * SCALE + SCALE / 2, bestR, st]);
    else break;
  }
  return out;
}

// each painting pixel's distance (in its own pixels) to the nearest unpainted one (two passes, 1 and 1.414 steps;
// past the picture's edge counts as painted, so a part running off the picture isn't held small there)
function inside(alpha: Uint8Array, pw: number, ph: number): Float32Array {
  const far = pw + ph, D = new Float32Array(pw * ph);
  for (let k = 0; k < D.length; k++) D[k] = alpha[k] > 0 ? far : 0;
  const R2 = Math.SQRT2;
  for (let j = 0; j < ph; j++) {
    for (let i = 0; i < pw; i++) {
      const k = j * pw + i;
      if (!D[k]) continue;
      let d = D[k];
      if (i > 0) d = Math.min(d, D[k - 1] + 1);
      if (j > 0) {
        d = Math.min(d, D[k - pw] + 1);
        if (i > 0) d = Math.min(d, D[k - pw - 1] + R2);
        if (i < pw - 1) d = Math.min(d, D[k - pw + 1] + R2);
      }
      D[k] = d;
    }
  }
  for (let j = ph - 1; j >= 0; j--) {
    for (let i = pw - 1; i >= 0; i--) {
      const k = j * pw + i;
      if (!D[k]) continue;
      let d = D[k];
      if (i < pw - 1) d = Math.min(d, D[k + 1] + 1);
      if (j < ph - 1) {
        d = Math.min(d, D[k + pw] + 1);
        if (i < pw - 1) d = Math.min(d, D[k + pw + 1] + R2);
        if (i > 0) d = Math.min(d, D[k + pw - 1] + R2);
      }
      D[k] = d;
    }
  }
  return D;
}

// each painting pixel within three radii of (ci, cj), with the dab's shape there
function each(ci: number, cj: number, r: number, pw: number, ph: number, f: (k: number, g: number) => void): void {
  const rr = r / SCALE, w = Math.ceil(3 * rr);
  for (let j = Math.max(0, cj - w); j <= Math.min(ph - 1, cj + w); j++) {
    for (let i = Math.max(0, ci - w); i <= Math.min(pw - 1, ci + w); i++) {
      const d2 = (i - ci) ** 2 + (j - cj) ** 2;
      if (d2 <= w * w) f(j * pw + i, Math.exp(-d2 / (rr * rr)));
    }
  }
}

/** At most 32 dabs in the skin: over that, the weakest (lowest strength) go first; the bones that lost some. */
export function capDabs(dabs: Record<string, Dab[]>): { dabs: Record<string, Dab[]>; cut: string[] } {
  const all = Object.entries(dabs).flatMap(([b, ds]) => ds.map((d, i) => ({ b, i, s: d[3] })));
  if (all.length <= MAX_DABS) return { dabs, cut: [] };
  const gone = new Set(all.sort((x, y) => x.s - y.s).slice(0, all.length - MAX_DABS).map((x) => `${x.b}\u0000${x.i}`));
  const kept: Record<string, Dab[]> = {}, cut: string[] = [];
  for (const [b, ds] of Object.entries(dabs)) {
    const left = ds.filter((_, i) => !gone.has(`${b}\u0000${i}`));
    if (left.length < ds.length) cut.push(b);
    if (left.length) kept[b] = left;
  }
  return { dabs: kept, cut };
}

/** Where a bone's next stroke starts: its painting, else its dabs as paint (an exported rig, a painting that
 *  couldn't be read), else its circle as paint, else nothing. */
export function startPaint(m: RigModel, bone: string): Uint8Array {
  const [pw, ph] = paintSize(m.size[0], m.size[1]);
  const saved = m.paint?.[bone];
  if (saved) return fromBase64(saved);
  const dabs = m.dabs?.[bone] ?? [];
  if (dabs.length) {
    const a = new Uint8Array(pw * ph);
    for (let j = 0; j < ph; j++) {
      for (let i = 0; i < pw; i++) {
        const x = i * SCALE + SCALE / 2, y = j * SCALE + SCALE / 2;
        const pull = dabs.reduce((t, [dx, dy, r, st]) => t + Math.exp(-((x - dx) ** 2 + (y - dy) ** 2) / (r * r)) * st, 0);
        a[j * pw + i] = Math.min(255, Math.round((pull / FULL) * 255));
      }
    }
    return a;
  }
  const c = m.skin.find((x) => x.bone === bone);
  return c ? circleToPaint(c, pw, ph) : new Uint8Array(pw * ph);
}

/** One stroke, released: the bone's painting, its dabs (the skin's 32 kept) and, on its first stroke, its circle
 *  made a token one (a bone with none gets one at its pivot, radius 20): one model, so one undo step. Everything
 *  erased: no painting, no dabs, the token circle kept. A note when the cap left dabs out. */
export function paintStroke(m: RigModel, bone: string, alpha: Uint8Array): { model: RigModel; note: string } {
  if (!PAINT_NAME.test(bone)) {
    throw new Error(`"${bone}" can't be painted: its painting is named for it, and a file's name takes a to z, 0 to 9 ` +
                    "and _, starting with a letter. Rename the bone first.");
  }
  let next = m;
  if (!m.paint?.[bone]) {
    const c = m.skin.find((x) => x.bone === bone);
    const b = m.bones.find((x) => x.name === bone);
    if (!b) throw new Error(`There is no bone "${bone}".`);
    next = setCircle(m, bone, c ? { x: c.x, y: c.y, r: c.r, s: TOKEN } : { x: b.px, y: b.py, r: 20, s: TOKEN });
  }
  const [pw, ph] = paintSize(m.size[0], m.size[1]);
  const paint = { ...(m.paint ?? {}) }, dabs = { ...(m.dabs ?? {}) };
  delete paint[bone];
  delete dabs[bone];
  let note = "";
  if (alpha.some((v) => v > 0)) {
    paint[bone] = toBase64(alpha);
    const fitted = fitDabs(alpha, pw, ph);
    if (fitted.length) dabs[bone] = fitted;
    const capped = capDabs(dabs);
    if (capped.cut.length) {
      note = `Too many dabs: the weakest of ${capped.cut.join(", ")} were left out (${MAX_DABS} at most in a rig).`;
    }
    return { model: { ...next, paint, dabs: capped.dabs }, note };
  }
  return { model: { ...next, paint, dabs }, note };
}

/** The model as the sidecar takes it: the paintings left out (the kit reads only the dabs; they're big). */
export function withoutPaint(m: RigModel): RigModel {
  const { paint: _, ...rest } = m;
  return rest;
}

/** How strong a painting shows over the picture: its square root, so a plain circle's faint paint (13 of 255) can be
 *  seen, full paint as full. */
export function shownPaint(a: number): number {
  return Math.round(255 * Math.sqrt(a / 255));
}

/** What saving writes (new or changed paintings) and removes (gone ones, the window's and those on disk: the
 *  sidecar's list of paint/<bone>.png, which outlives the window's memory of what it wrote), by bone. */
export function paintChanges(saved: Record<string, string>, now: Record<string, string>, onDisk: string[] = []):
    { write: string[]; remove: string[] } {
  const there = [...new Set([...Object.keys(saved), ...onDisk])];
  return { write: Object.keys(now).filter((b) => saved[b] !== now[b]), remove: there.filter((b) => !(b in now)) };
}

/** The model after a save's reopen: its paintings kept (the sidecar doesn't read them), and the text the window
 *  compares for unsaved changes holding only the paintings written: one that couldn't be keeps the rig unsaved.
 *  meanwhile: the window's model when it changed while the save ran (a stroke released then): it stays as it is,
 *  its dabs with it, and the rig stays unsaved. */
export function savedAfter(reopened: RigModel, kept: Record<string, string> | undefined, written: Record<string, string>,
                           meanwhile: RigModel | null = null): { model: RigModel; saved: string } {
  if (!kept) return { model: reopened, saved: JSON.stringify(reopened) };
  return { model: meanwhile ?? { ...reopened, paint: kept }, saved: JSON.stringify({ ...reopened, paint: written }) };
}

export { toBase64 };

/** base64 back to bytes. */
export function fromBase64(s: string): Uint8Array {
  const t = atob(s);
  const a = new Uint8Array(t.length);
  for (let i = 0; i < t.length; i++) a[i] = t.charCodeAt(i);
  return a;
}
