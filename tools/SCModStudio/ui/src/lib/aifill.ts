// Stage 2, AI fill: what the window sends the person's own ComfyUI, and how its picture comes back into the hole. After
// the 1.1.5 add-on's recipe: the picture around the hole (the cut's box grown by half its larger side) over green, the
// hole pre-filled the built-in way, drawn larger (at least 1024 px on its short side, a multiple of 8, as SDXL wants);
// the mask the hole grown 8 px and softened (sigma 6). Back: scaled to the crop, only inside the hole, see-through where
// the AI drew the green background (keyed out, the green tint taken out of what's kept), so what it draws stays sharp
// and where it leaves background the hole shows through (tried on the hero sleeve: tools\SCModKit\check_cuts\ai_trials.py;
// the built-in fill's alpha kept a blurry blob, a white key left white blobs).
import type { Api } from "./api";
import { holeFiles } from "./cutfiles";
import type { Box } from "./cuts";
import type { Pixels } from "./cutview";
import { fromBase64, toBase64 } from "./paint";
import { fillPath, type CutEntry, type RigModel } from "./rig";

/** Where the crop sits on the picture (x, y, w, h) and the size it was sent at (sw, sh), and the cut's box. */
export interface AiPlace { x: number; y: number; w: number; h: number; sw: number; sh: number; box: Box }

// the crop drawn at least 1.25 times larger, and at least SHORT px on its short side: SDXL checkpoints draw at about
// 1024 px, and much smaller they draw garish garbage (tried on the hero sleeve: a 448 px crop came back in cyan and
// magenta streaks; 1024 px, the art carried on)
const GROW = 8, SIGMA = 6, SCALE = 1.25, SHORT = 1024;
// the key colour, and how green a pixel must be to be background: see-through from 120 over its red and blue, solid
// under 40 (green clothes in the hole would go too: rare, and a picture of your own does it then)
const KEY = [0, 255, 0], KEY_SOLID = 40, KEY_SPAN = 80;

/** Bilinear resize of RGBA floats or bytes (pixel centres), w x h to ow x oh. */
function resize(src: ArrayLike<number>, w: number, h: number, ow: number, oh: number): Float64Array {
  const out = new Float64Array(ow * oh * 4);
  for (let y = 0; y < oh; y++) {
    const v = Math.min(Math.max((y + 0.5) * h / oh - 0.5, 0), h - 1);
    const j = Math.min(Math.floor(v), h - 2 < 0 ? 0 : h - 2), fy = h > 1 ? v - j : 0, j1 = Math.min(j + 1, h - 1);
    for (let x = 0; x < ow; x++) {
      const u = Math.min(Math.max((x + 0.5) * w / ow - 0.5, 0), w - 1);
      const i = Math.min(Math.floor(u), w - 2 < 0 ? 0 : w - 2), fx = w > 1 ? u - i : 0, i1 = Math.min(i + 1, w - 1);
      for (let c = 0; c < 4; c++) {
        const a = src[(j * w + i) * 4 + c], b = src[(j * w + i1) * 4 + c];
        const d = src[(j1 * w + i) * 4 + c], e = src[(j1 * w + i1) * 4 + c];
        out[(y * ow + x) * 4 + c] = (a * (1 - fx) + b * fx) * (1 - fy) + (d * (1 - fx) + e * fx) * fy;
      }
    }
  }
  return out;
}

/** One channel's separable pass: the max over +-r (grow), or a gaussian of sigma s. */
function across(v: Float64Array, w: number, h: number, horizontal: boolean, f: (get: (k: number) => number) => number): Float64Array {
  const out = new Float64Array(v.length);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    out[y * w + x] = f((k) => {
      const xx = horizontal ? Math.min(Math.max(x + k, 0), w - 1) : x, yy = horizontal ? y : Math.min(Math.max(y + k, 0), h - 1);
      return v[yy * w + xx];
    });
  }
  return out;
}

function grownSoft(m: Float64Array, w: number, h: number): Float64Array {
  const max = (get: (k: number) => number) => {
    let best = 0;
    for (let k = -GROW; k <= GROW; k++) best = Math.max(best, get(k));
    return best;
  };
  const r = Math.ceil(3 * SIGMA);
  const kernel = Array.from({ length: 2 * r + 1 }, (_, k) => Math.exp(-((k - r) ** 2) / (2 * SIGMA * SIGMA)));
  const sum = kernel.reduce((a, b) => a + b, 0);
  const blur = (get: (k: number) => number) => {
    let s = 0;
    for (let k = -r; k <= r; k++) s += kernel[k + r] * get(k);
    return s / sum;
  };
  let v = across(across(m, w, h, true, max), w, h, false, max);
  v = across(across(v, w, h, true, blur), w, h, false, blur);
  return v;
}

/** The crop and mask to send (opaque RGBA, the mask grey: its red is what ComfyUI reads) and where they go. `start` and
 *  `hole` are Export the hole's pictures over the cut's box (holeFiles). */
export function aiInputs(picture: Pixels, box: Box, start: Uint8ClampedArray, hole: Uint8ClampedArray): { crop: Pixels; mask: Pixels; place: AiPlace } {
  const W = picture.width, H = picture.height;
  const [bw, bh] = [box[2] - box[0], box[3] - box[1]];
  const g = Math.floor(Math.max(bw, bh) / 2);
  const x0 = Math.max(box[0] - g, 0), y0 = Math.max(box[1] - g, 0), x1 = Math.min(box[2] + g, W), y1 = Math.min(box[3] + g, H);
  const w = x1 - x0, h = y1 - y0;
  const scale = Math.max(SCALE, SHORT / Math.min(w, h));
  const sw = Math.max(8, Math.round(w * scale / 8) * 8), sh = Math.max(8, Math.round(h * scale / 8) * 8);
  const over = new Float64Array(w * h * 4), m = new Float64Array(w * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const px = x0 + x, py = y0 + y;
    const inBox = px >= box[0] && px < box[2] && py >= box[1] && py < box[3];
    const k = inBox ? ((py - box[1]) * bw + (px - box[0])) * 4 : -1;
    const filled = inBox && hole[k + 3] > 0;
    const src = filled ? start : picture.data, at = filled ? k : (py * W + px) * 4;
    const a = src[at + 3] / 255;
    for (let c = 0; c < 3; c++) over[(y * w + x) * 4 + c] = src[at + c] * a + KEY[c] * (1 - a);
    over[(y * w + x) * 4 + 3] = 255;
    m[y * w + x] = filled ? 255 : 0;
  }
  const soft = grownSoft(m, w, h);
  const grey = new Float64Array(w * h * 4);
  for (let i = 0; i < w * h; i++) grey.set([soft[i], soft[i], soft[i], 255], 4 * i);
  const bytes = (f: Float64Array) => Uint8ClampedArray.from(f, (v) => Math.round(v));
  return {
    crop: { data: bytes(resize(over, w, h, sw, sh)), width: sw, height: sh },
    mask: { data: bytes(resize(grey, w, h, sw, sh)), width: sw, height: sh },
    place: { x: x0, y: y0, w, h, sw, sh, box },
  };
}

/** ComfyUI's picture (sw x sh) placed into the cut's box: the box's RGBA, filled only in the hole, see-through where it
 *  drew the green background, the green tint taken out of what's kept. */
export function aiPlace(result: Pixels, place: AiPlace, hole: Uint8ClampedArray): Uint8ClampedArray {
  const back = resize(result.data, result.width, result.height, place.w, place.h);
  const box = place.box;
  const [bw, bh] = [box[2] - box[0], box[3] - box[1]];
  const out = new Uint8ClampedArray(bw * bh * 4);
  for (let y = 0; y < bh; y++) for (let x = 0; x < bw; x++) {
    const i = (y * bw + x) * 4;
    if (!hole[i + 3]) continue;
    const j = ((box[1] + y - place.y) * place.w + (box[0] + x - place.x)) * 4;
    const green = back[j + 1] - Math.max(back[j], back[j + 2]);
    const t = Math.min(Math.max(1 - (green - KEY_SOLID) / KEY_SPAN, 0), 1);
    const a = Math.round(t * 255);
    if (!a) continue;
    // the colour as drawn, the key's green tint taken out (never divided by a small alpha: that pushed a half-green
    // edge to magenta)
    for (let c = 0; c < 3; c++) out[i + c] = Math.round(Math.min(Math.max(back[j + c], 0), 255));
    out[i + 1] = Math.min(out[i + 1], Math.max(out[i], out[i + 2]));
    out[i + 3] = a;
  }
  return out;
}

/** What a fill starts from: read once, when it starts (the panel's bone, rig and model may change while ComfyUI draws). */
export interface AiJobProps { bone: string; folder: string; model: RigModel; url: string | null; address: string; checkpoint: string; words: string; seed: number;
                              /** 1.4.5: the picture's name as the scene names it (the fill is that picture's) */
                              picture: string }
/** What a fill needs from the window and the core (the window's own, in the panel; stand-ins in the tests). */
export interface AiJobDeps {
  pixelsOf: (src: string) => Promise<Pixels>;
  pngB64: (p: Pixels) => Promise<string>;
  pixelsOfBytes: (b: Uint8Array) => Promise<Pixels | null>;
  rigAiFill: Api["rigAiFill"];
  rigFillWrite: Api["rigFillWrite"];
}

/** One AI fill, start to end: the crop and mask made, ComfyUI's picture brought back into the hole and written as
 *  fill/<picture>/<bone>.png in the rig folder it started in. Says which rig, picture and bone it filled (the caller
 *  sets that fill there, if that rig is still open), or why not. */
export async function aiFillJob(props: AiJobProps, deps: AiJobDeps):
  Promise<{ ok: true; folder: string; picture: string; bone: string; entry: CutEntry; seed: number } | { ok: false; error: string }> {
  const { bone, folder, model, url, address, checkpoint, words, seed, picture: name } = props;     // read once, now
  if (!url) return { ok: false, error: "The rig has no picture to cut: choose one first." };
  const picture = await deps.pixelsOf(url);
  const f = holeFiles(picture, model, bone);
  if (!f) return { ok: false, error: `${bone} has nothing painted to cut out.` };
  const { crop, mask, place } = aiInputs(picture, f.box, f.start, f.hole);
  const r = await deps.rigAiFill(address, checkpoint, words, seed, await deps.pngB64(crop), await deps.pngB64(mask));
  if (!r.ok) return { ok: false, error: r.error };
  const back = await deps.pixelsOfBytes(fromBase64(r.value.png_b64));
  if (!back) return { ok: false, error: "ComfyUI's picture couldn't be read." };
  const px = aiPlace(back, place, f.hole);
  const [w, h] = [f.box[2] - f.box[0], f.box[3] - f.box[1]];
  const path = fillPath(model, name, bone);           // never over a file another fill names
  const wrote = await deps.rigFillWrite(folder, path.slice("fill/".length), w, h, toBase64(new Uint8Array(px.buffer, px.byteOffset, px.byteLength)));
  if (!wrote.ok) return { ok: false, error: wrote.error };
  return { ok: true, folder, picture: name, bone, entry: { fill: path, at: [f.box[0], f.box[1]] }, seed: r.value.seed };
}
