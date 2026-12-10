// What each bone moves, as the kit draws it (1.3): the kit's weights over the Studio's rig model, the bones a quality
// tier draws (the kit's drawn_skin), and which bones an animation moves. The What moves view, the rig's checks and the
// Add bone drag read these; kitrig.ts does the same maths for the preview, from the rig's files.
import { paintPull } from "./maps";
import { paintSize } from "./paint";
import type { RigModel } from "./rig";

export type Tier = "light" | "medium" | "high";

/** The kit's tier table (SCModKit/scmk_66_motion.rpy), the two knobs that pick the drawn bones. */
export const KNOBS: Record<Tier, { max_bones: number; detail_bones: boolean }> = {
  light: { max_bones: 6, detail_bones: false },
  medium: { max_bones: 9, detail_bones: true },
  high: { max_bones: 24, detail_bones: true },
};

/** The skin's bones drawn at a tier, in the kit's order (its drawn_skin): the detail bones left out where the tier
 *  says so, then, over its bone count, the detail bones first and the last ones next; the first always stays. */
export function drawnSkin(m: RigModel, tier: Tier): string[] {
  const knob = KNOBS[tier];
  const detail = m.bones.filter((b) => b.used.includes("detail")).map((b) => b.name);
  let skin = m.skin.map((c) => c.bone).filter((b, i) => i === 0 || knob.detail_bones || !detail.includes(b));
  const extra = skin.length - knob.max_bones;
  if (extra > 0) {
    const rest = skin.slice(1);
    const drop = detail.filter((d) => rest.includes(d)).slice(0, extra);
    drop.push(...rest.filter((b) => !drop.includes(b)).reverse().slice(0, extra - drop.length));
    skin = skin.filter((b) => !drop.includes(b));
  }
  return skin;
}

/** Each drawn bone's share of the picture's point (x, y), summing to 1: exp(-d^2 / r^2) times its strength, the
 *  first bone at least the floor (0.02 when the rig has none). */
export function shares(m: RigModel, drawn: string[], x: number, y: number,
                       painted: Record<string, Uint8Array> | null = null): Record<string, number> {
  const floor = m.root_floor ?? 0.02;
  const at = Object.fromEntries(m.skin.map((c) => [c.bone, c]));
  const [pw, ph] = paintSize(m.size[0], m.size[1]);
  const raw: [string, number][] = drawn.map((bone, i) => {
    const c = at[bone];
    const own = painted?.[bone];                        // 1.3 D: at High a painted bone's pull is its painting's
    let w = own ? paintPull(own, pw, ph, x, y) : c ? Math.exp(-((x - c.x) ** 2 + (y - c.y) ** 2) / (c.r * c.r)) * (c.s ?? 1) : 0;
    if (!own) for (const [dx, dy, dr, ds] of m.dabs?.[bone] ?? []) w += Math.exp(-((x - dx) ** 2 + (y - dy) ** 2) / (dr * dr)) * ds;
    if (i === 0) w = Math.max(w, floor);
    return [bone, w];
  });
  const total = raw.reduce((t, [, w]) => t + w, 0) || 1;
  return Object.fromEntries(raw.map(([b, w]) => [b, w / total]));
}

/** The bones some animation moves: keys with a move or a turn that isn't 0, or generators on x, y or turn. */
export function movedBones(m: RigModel): Set<string> {
  const out = new Set<string>();
  for (const a of m.motion?.animations ?? []) {
    if (a.made === "generators") {
      for (const [bone, chans] of Object.entries(a.generators ?? {})) {
        if (Object.values(chans ?? {}).some((terms) => (terms ?? []).length)) out.add(bone);
      }
    } else {
      for (const [bone, tr] of Object.entries(a.keys ?? {})) {
        if ((tr.translate ?? []).some((k) => k.x || k.y) || (tr.rotate ?? []).some((k) => k.turn)) out.add(bone);
      }
    }
  }
  return out;
}

// ---- the What moves view (1.3) ----------------------------------------------------------------------------------
const PALETTE = ["#e8486f", "#3fb6a8", "#f2a541", "#6c8cff", "#b65ad6", "#7cc35a", "#ff7f50", "#4cc3e8", "#d6c23a",
                 "#a0522d", "#ff9ad5", "#5a7d6b"];

/** Bone i's colour: its dot, its row and its tint (twelve, then again). */
export function boneColour(i: number): string {
  return PALETTE[((i % PALETTE.length) + PALETTE.length) % PALETTE.length];
}

export function rgb(hex: string): [number, number, number] {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

const TINT_ALPHA = 150;     // of 255: the picture shows through

/** A spot's tint: the bones' colours mixed by their shares there, at the tint's alpha. */
export function tintAt(sh: Record<string, number>, colours: Record<string, [number, number, number]>):
    [number, number, number, number] {
  let r = 0, g = 0, b = 0;
  for (const [bone, w] of Object.entries(sh)) {
    const c = colours[bone];
    if (!c) continue;
    r += c[0] * w;
    g += c[1] * w;
    b += c[2] * w;
  }
  return [r, g, b, TINT_ALPHA];
}

/** What a spot of the picture follows, in words: "Here: bone2 62%, root 38%" (shares of 1% or more, biggest first). */
export function pointText(m: RigModel, drawn: string[], x: number, y: number,
                          painted: Record<string, Uint8Array> | null = null): string {
  const parts = Object.entries(shares(m, drawn, x, y, painted)).filter(([, w]) => w >= 0.01).sort((a, b) => b[1] - a[1])
    .map(([bone, w]) => `${bone} ${Math.round(w * 100)}%`);
  return "Here: " + parts.join(", ");
}

/** The What moves pixels (RGBA) at `scale` of the picture's size: what shares and tintAt give for each spot, in one
 *  loop over plain arrays (no object per spot: a picture has 129,600 of them at a quarter size). */
export function tintPixels(m: RigModel, drawn: string[], scale = 0.25,
                           painted: Record<string, Uint8Array> | null = null): Uint8ClampedArray {
  const [pw, ph] = paintSize(m.size[0], m.size[1]);
  const w = Math.max(1, Math.round(m.size[0] * scale)), h = Math.max(1, Math.round(m.size[1] * scale));
  const at = Object.fromEntries(m.skin.map((c) => [c.bone, c]));
  const index = Object.fromEntries(m.bones.map((b, i) => [b.name, i]));
  const list = drawn.filter((b) => at[b]);
  const n = list.length;
  const cx = new Float64Array(n), cy = new Float64Array(n), k = new Float64Array(n), s = new Float64Array(n);
  const cr = new Float64Array(n), cg = new Float64Array(n), cb = new Float64Array(n);
  list.forEach((bone, i) => {
    const c = at[bone];
    cx[i] = c.x;
    cy[i] = c.y;
    k[i] = 1 / (c.r * c.r);
    s[i] = c.s ?? 1;
    const col = rgb(boneColour(index[bone] ?? i));
    cr[i] = col[0];
    cg[i] = col[1];
    cb[i] = col[2];
  });
  // each bone's dabs (1.3 C), flattened: bone i's are dx[d0[i]] up to before d0[i + 1]
  const d0 = new Int32Array(n + 1);
  const dabs = list.map((bone) => (painted?.[bone] ? [] : m.dabs?.[bone] ?? []));
  const pnt = list.map((bone) => painted?.[bone] ?? null);
  dabs.forEach((ds, i) => (d0[i + 1] = d0[i] + ds.length));
  const dx = new Float64Array(d0[n]), dy = new Float64Array(d0[n]), dk = new Float64Array(d0[n]), dsn = new Float64Array(d0[n]);
  dabs.forEach((ds, i) => ds.forEach(([x, y, r, st], j) => {
    dx[d0[i] + j] = x;
    dy[d0[i] + j] = y;
    dk[d0[i] + j] = 1 / (r * r);
    dsn[d0[i] + j] = st;
  }));
  const first = drawn.length && list[0] === drawn[0];         // the floor is the first drawn bone's
  const floor = m.root_floor ?? 0.02;
  const out = new Uint8ClampedArray(w * h * 4);
  const ws = new Float64Array(n);
  for (let y = 0; y < h; y++) {
    const py = (y + 0.5) / scale;
    for (let x = 0; x < w; x++) {
      const px = (x + 0.5) / scale;
      let total = 0;
      for (let i = 0; i < n; i++) {
        const own = pnt[i];
        let v = own ? paintPull(own, pw, ph, px, py) : Math.exp(-((px - cx[i]) ** 2 + (py - cy[i]) ** 2) * k[i]) * s[i];
        for (let j = d0[i]; j < d0[i + 1]; j++) v += Math.exp(-((px - dx[j]) ** 2 + (py - dy[j]) ** 2) * dk[j]) * dsn[j];
        if (i === 0 && first && v < floor) v = floor;
        ws[i] = v;
        total += v;
      }
      let r = 0, g = 0, b = 0;
      if (total > 0) {
        for (let i = 0; i < n; i++) {
          const f = ws[i] / total;
          r += cr[i] * f;
          g += cg[i] * f;
          b += cb[i] * f;
        }
      }
      const o = (y * w + x) * 4;
      out[o] = r;
      out[o + 1] = g;
      out[o + 2] = b;
      out[o + 3] = TINT_ALPHA;
    }
  }
  return out;
}

/** The What moves picture as an object URL (revoke it when it's replaced): it needs a window, a canvas element. */
export async function tintPicture(m: RigModel, drawn: string[], scale = 0.25,
                                  painted: Record<string, Uint8Array> | null = null): Promise<string | null> {
  const w = Math.max(1, Math.round(m.size[0] * scale)), h = Math.max(1, Math.round(m.size[1] * scale));
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d")!;
  ctx.putImageData(new ImageData(tintPixels(m, drawn, scale, painted) as Uint8ClampedArray<ArrayBuffer>, w, h), 0, 0);
  const blob = await new Promise<Blob | null>((r) => canvas.toBlob(r));
  return blob ? URL.createObjectURL(blob) : null;
}
