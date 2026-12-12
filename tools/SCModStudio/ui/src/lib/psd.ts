// A small PSD reader and writer of SC Mod Studio's own (rigs 1.4.5 part 2: pieces from a modder's layers).
// It reads what Krita, Photoshop and GIMP save for this: 8 bits a channel, RGB, layers with their own bounds, raw or
// RLE (PackBits) channels, layer opacity (applied to alpha), hidden flags and groups (their layers taken in order,
// the group itself dropped). Anything else is said plainly: refused (16 or 32 bits, not RGB, PSB, ZIP channels) or
// noted on its layer (a blend mode, a layer mask, clipping, effects; text and adjustment layers are marked by kind).
// A broken or cut-short file is a PsdError, never anything else. Every read is bounds-checked.

export type Box = [number, number, number, number];          // x0, y0, x1, y1 (x1, y1 not included)

export class PsdError extends Error {
  constructor(message: string) { super(message); this.name = "PsdError"; }
}

export interface PsdLayer {
  name: string;
  hidden: boolean;
  box: Box;                                                   // inside the canvas
  rgba: Uint8ClampedArray;                                    // box-sized, opacity applied to alpha
  notes: string[];
  kind: "pixels" | "text" | "adjust";
}

export interface Psd { width: number; height: number; layers: PsdLayer[] }   // layers bottom to top

const BROKEN = "the file is cut short or broken";

class Reader {
  pos = 0;
  constructor(readonly b: Uint8Array, readonly end = b.length) {}
  need(n: number) { if (n < 0 || this.pos + n > this.end) throw new PsdError(BROKEN); }
  u8() { this.need(1); return this.b[this.pos++]; }
  u16() { this.need(2); const v = (this.b[this.pos] << 8) | this.b[this.pos + 1]; this.pos += 2; return v; }
  i16() { const v = this.u16(); return v >= 0x8000 ? v - 0x10000 : v; }
  u32() {
    this.need(4);
    const b = this.b, p = this.pos;
    this.pos += 4;
    return ((b[p] << 24) >>> 0) + (b[p + 1] << 16) + (b[p + 2] << 8) + b[p + 3];
  }
  i32() { const v = this.u32(); return v >= 0x80000000 ? v - 0x100000000 : v; }
  str(n: number) { this.need(n); let s = ""; for (let i = 0; i < n; i++) s += String.fromCharCode(this.b[this.pos + i]); this.pos += n; return s; }
  bytes(n: number) { this.need(n); const v = this.b.subarray(this.pos, this.pos + n); this.pos += n; return v; }
  skip(n: number) { this.need(n); this.pos += n; }
  sub(n: number) { this.need(n); const r = new Reader(this.b, this.pos + n); r.pos = this.pos; this.pos += n; return r; }
}

const BLENDS: Record<string, string> = {
  "pass": "pass through", "norm": "normal", "diss": "dissolve", "dark": "darken", "mul ": "multiply",
  "idiv": "color burn", "lbrn": "linear burn", "dkCl": "darker color", "lite": "lighten", "scrn": "screen",
  "div ": "color dodge", "lddg": "linear dodge", "lgCl": "lighter color", "over": "overlay", "sLit": "soft light",
  "hLit": "hard light", "vLit": "vivid light", "lLit": "linear light", "pLit": "pin light", "hMix": "hard mix",
  "diff": "difference", "smud": "exclusion", "fsub": "subtract", "fdiv": "divide", "hue ": "hue", "sat ": "saturation",
  "colr": "color", "lum ": "luminosity",
};
const TEXT = new Set(["TySh", "tySh"]);
const ADJUST = new Set(["levl", "curv", "brit", "blnc", "hue ", "hue2", "selc", "mixr", "grdm", "phfl", "expA",
  "vibA", "thrs", "nvrt", "post", "blwh", "clrL", "SoCo", "GdFl", "PtFl"]);
const EFFECTS = new Set(["lrFX", "lfx2", "lmfx"]);
const MODES: Record<number, string> = { 0: "bitmap", 1: "greyscale", 2: "indexed", 4: "CMYK", 7: "multichannel",
  8: "duotone", 9: "Lab" };

interface Rec {
  top: number; left: number; bottom: number; right: number;
  channels: { id: number; len: number }[];
  blend: string; opacity: number; clipping: number; flags: number;
  mask: boolean; name: string; section: number; keys: Set<string>;
  fill: number;                                               // Photoshop's fill opacity (iOpa), 255 when none
}

export function readPsd(bytes: Uint8Array): Psd {
  try {
    return read(bytes);
  } catch (e) {
    if (e instanceof PsdError) throw e;
    throw new PsdError(BROKEN);
  }
}

function read(bytes: Uint8Array): Psd {
  const r = new Reader(bytes);
  if (bytes.length < 26 || r.str(4) !== "8BPS") throw new PsdError("not a PSD file");
  const version = r.u16();
  if (version === 2) throw new PsdError("a PSB (large document) file: save it as a PSD");
  if (version !== 1) throw new PsdError("not a PSD file this reader knows (version " + version + ")");
  r.skip(6);
  const channels = r.u16();
  const height = r.u32(), width = r.u32();
  const depth = r.u16(), mode = r.u16();
  if (mode !== 3) throw new PsdError(`saved in ${MODES[mode] ?? "colour mode " + mode}: save it as RGB`);
  if (depth !== 8) throw new PsdError(`saved with ${depth} bits a channel: save it with 8 bits a channel`);
  if (width < 1 || height < 1 || width > 30000 || height > 30000) throw new PsdError(BROKEN);
  r.skip(r.u32());                                              // colour mode data
  r.skip(r.u32());                                              // image resources
  const lmLen = r.u32();
  const lm = r.sub(lmLen);
  let layers: PsdLayer[] = [];
  if (lmLen > 0) {
    const infoLen = lm.u32();
    if (infoLen > 0) layers = readLayerInfo(lm.sub(infoLen), width, height);
    else {
      // Photoshop may keep the layers in a "Layr" block after the global mask
      if (lm.pos + 4 <= lm.end) lm.skip(lm.u32());
      while (lm.pos + 12 <= lm.end) {
        const sig = lm.str(4), key = lm.str(4), len = lm.u32();
        if (sig !== "8BIM" && sig !== "8B64") break;
        const blk = lm.sub(len);
        if (key === "Layr" && len > 0) { layers = readLayerInfo(blk, width, height); break; }
        if (len % 2 && lm.pos < lm.end) lm.pos++;
      }
    }
  }
  if (layers.length === 0) layers = [mergedLayer(r, width, height, channels)];
  return { width, height, layers };
}

function readLayerInfo(r: Reader, width: number, height: number): PsdLayer[] {
  const count = Math.abs(r.i16());
  const recs: Rec[] = [];
  for (let i = 0; i < count; i++) recs.push(readRecord(r));
  // channel data, in record order
  const out: PsdLayer[] = [];
  const pixels: (Uint8ClampedArray | null)[] = [];
  for (const rec of recs) pixels.push(readChannels(r, rec));
  // groups: walk bottom to top; a "</Layer group>" marker opens a group (its folder record comes above its layers)
  const hiddenAbove: boolean[] = new Array(recs.length).fill(false);
  // the opacities of the groups round each layer (a group drawn at 50%: its layers each at half their alpha, as a
  // lone layer in it is drawn; where they overlap inside it the program draws the group first, so that's noted)
  const groupOps: number[][] = recs.map(() => []);
  {
    const stack: number[] = [];                                // indices of the markers still open
    for (let i = 0; i < recs.length; i++) {
      const s = recs[i].section;
      if (s === 3) stack.push(i);
      else if (s === 1 || s === 2) {
        const open = stack.pop();
        const folderHidden = (recs[i].flags & 2) !== 0;
        if (open !== undefined && folderHidden) for (let j = open + 1; j < i; j++) hiddenAbove[j] = true;
        if (open !== undefined && recs[i].opacity < 255) for (let j = open + 1; j < i; j++) groupOps[j].push(recs[i].opacity);
      }
    }
  }
  recs.forEach((rec, i) => {
    if (rec.section === 1 || rec.section === 2 || rec.section === 3) return;
    const notes: string[] = [];
    if (rec.blend !== "norm") notes.push(`blend mode ${BLENDS[rec.blend] ?? rec.blend.trim()} drawn as normal`);
    if (rec.mask) notes.push("layer mask left out");
    if (rec.clipping) notes.push("clipped");
    let kind: PsdLayer["kind"] = "pixels";
    for (const k of rec.keys) {
      if (TEXT.has(k)) kind = "text";
      else if (ADJUST.has(k) && kind === "pixels") kind = "adjust";
    }
    if ([...rec.keys].some((k) => EFFECTS.has(k))) notes.push("effects left out");
    // the layer's opacity, its fill opacity (exactly as a plain layer is drawn) and its groups' (noted), one rounding
    const px = pixels[i];
    if (px) {
      const ops = [rec.opacity, rec.fill, ...groupOps[i]];
      const num = ops.reduce((a, b) => a * b, 1), den = 255 ** ops.length;
      for (let k = 3; k < px.length; k += 4) px[k] = Math.round((px[k] * num) / den);
    }
    if (groupOps[i].length) {
      const g = groupOps[i].reduce((a, b) => a * b / 255, 255);
      notes.push(`in a group at ${Math.round((g / 255) * 100)}% opacity: its alpha taken down to match`);
    }
    const { box, rgba } = clip(rec, px, width, height);
    out.push({ name: rec.name, hidden: (rec.flags & 2) !== 0 || hiddenAbove[i], box, rgba, notes, kind });
  });
  return out;
}

function readRecord(r: Reader): Rec {
  const top = r.i32(), left = r.i32(), bottom = r.i32(), right = r.i32();
  if (bottom < top || right < left || bottom - top > 30000 || right - left > 30000) throw new PsdError(BROKEN);
  const n = r.u16();
  if (n > 56) throw new PsdError(BROKEN);
  const channels = [];
  for (let i = 0; i < n; i++) channels.push({ id: r.i16(), len: r.u32() });
  if (r.str(4) !== "8BIM") throw new PsdError(BROKEN);
  const blend = r.str(4);
  const opacity = r.u8(), clipping = r.u8(), flags = r.u8();
  r.skip(1);
  const extra = r.sub(r.u32());
  const maskLen = extra.u32();
  extra.skip(maskLen);
  extra.skip(extra.u32());                                      // blending ranges
  const plen = extra.u8();
  let name = extra.str(plen);                                   // Pascal names: one byte a letter
  extra.skip((4 - ((plen + 1) % 4)) % 4);
  let section = 0, fill = 255;
  const keys = new Set<string>();
  while (extra.pos + 12 <= extra.end) {
    const sig = extra.str(4);
    if (sig !== "8BIM" && sig !== "8B64") break;
    const key = extra.str(4);
    const len = extra.u32();
    const blk = extra.sub(len);
    keys.add(key);
    if (key === "luni" && len >= 4) {
      const chars = blk.u32();
      if (chars * 2 <= blk.end - blk.pos) {
        let s = "";
        for (let i = 0; i < chars; i++) s += String.fromCharCode(blk.u16());
        name = s.replace(/\u0000+$/, "");
      }
    } else if ((key === "lsct" || key === "lsdk") && len >= 4) {
      section = blk.u32();
    } else if (key === "iOpa" && len >= 1) {
      fill = blk.u8();
    }
    // lengths are meant to be even; some writers don't pad
    if (len % 2 && extra.pos < extra.end && extra.b[extra.pos] === 0 && !looksLikeSig(extra, extra.pos)) extra.pos++;
  }
  return { top, left, bottom, right, channels, blend, opacity, clipping, flags, mask: maskLen > 0, name, section, keys, fill };
}

function looksLikeSig(r: Reader, p: number) {
  if (p + 4 > r.end) return false;
  const s = String.fromCharCode(r.b[p], r.b[p + 1], r.b[p + 2], r.b[p + 3]);
  return s === "8BIM" || s === "8B64";
}

// A layer's channels as box-sized RGBA (no alpha channel: solid); null for an empty box.
function readChannels(r: Reader, rec: Rec): Uint8ClampedArray | null {
  const w = rec.right - rec.left, h = rec.bottom - rec.top;
  const out = w > 0 && h > 0 ? new Uint8ClampedArray(w * h * 4) : null;
  let hasAlpha = false;
  for (const ch of rec.channels) {
    const c = r.sub(ch.len);
    if (ch.len < 2) { if (ch.len !== 0) throw new PsdError(BROKEN); continue; }
    const comp = c.u16();
    const slot = ch.id === -1 ? 3 : ch.id >= 0 && ch.id <= 2 ? ch.id : -1;
    if (slot < 0 || !out) continue;                            // a user mask, or nothing to fill
    if (comp === 2 || comp === 3) throw new PsdError("saved with ZIP compression: save it with RLE");
    const plane = decodePlane(c, comp, w, h);
    for (let i = 0; i < w * h; i++) out[i * 4 + slot] = plane[i];
    if (slot === 3) hasAlpha = true;
  }
  if (!out) return null;
  if (!hasAlpha) for (let i = 3; i < out.length; i += 4) out[i] = 255;
  return out;                                                  // opacities applied with the groups' (readLayerInfo)
}

function decodePlane(r: Reader, comp: number, w: number, h: number): Uint8Array {
  if (comp === 0) return r.bytes(w * h);
  if (comp !== 1) throw new PsdError(`a channel compressed in a way this reader doesn't know (${comp})`);
  const counts: number[] = [];
  for (let y = 0; y < h; y++) counts.push(r.u16());
  const out = new Uint8Array(w * h);
  for (let y = 0; y < h; y++) unpackRow(r.sub(counts[y]), out, y * w, w);
  return out;
}

function unpackRow(r: Reader, out: Uint8Array, at: number, w: number) {
  let x = 0;
  while (r.pos < r.end && x < w) {
    const n = r.u8();
    if (n < 128) {
      const k = n + 1;
      if (x + k > w) throw new PsdError(BROKEN);
      out.set(r.bytes(k), at + x);
      x += k;
    } else if (n > 128) {
      const k = 257 - n;
      if (x + k > w) throw new PsdError(BROKEN);
      out.fill(r.u8(), at + x, at + x + k);
      x += k;
    }
  }
  if (x !== w) throw new PsdError(BROKEN);
}

// The layer's box cut to the canvas, its RGBA cut with it.
function clip(rec: Rec, rgba: Uint8ClampedArray | null, width: number, height: number): { box: Box; rgba: Uint8ClampedArray } {
  const x0 = Math.max(rec.left, 0), y0 = Math.max(rec.top, 0);
  const x1 = Math.min(rec.right, width), y1 = Math.min(rec.bottom, height);
  if (!rgba || x1 <= x0 || y1 <= y0) return { box: [0, 0, 0, 0], rgba: new Uint8ClampedArray(0) };
  if (x0 === rec.left && y0 === rec.top && x1 === rec.right && y1 === rec.bottom) return { box: [x0, y0, x1, y1], rgba };
  const w = rec.right - rec.left, bw = x1 - x0;
  const out = new Uint8ClampedArray(bw * (y1 - y0) * 4);
  for (let y = y0; y < y1; y++) {
    const from = ((y - rec.top) * w + (x0 - rec.left)) * 4;
    out.set(rgba.subarray(from, from + bw * 4), (y - y0) * bw * 4);
  }
  return { box: [x0, y0, x1, y1], rgba: out };
}

// A file with no layers (a flattened picture): its merged image as one layer, "Background".
function mergedLayer(r: Reader, w: number, h: number, channels: number): PsdLayer {
  const comp = r.u16();
  if (comp === 2 || comp === 3) throw new PsdError("saved with ZIP compression: save it with RLE");
  if (comp !== 0 && comp !== 1) throw new PsdError(BROKEN);
  const n = Math.min(channels, 4);
  const planes: Uint8Array[] = [];
  if (comp === 0) for (let c = 0; c < channels; c++) { const p = r.bytes(w * h); if (c < n) planes.push(p); }
  else {
    const counts: number[] = [];
    for (let i = 0; i < channels * h; i++) counts.push(r.u16());
    for (let c = 0; c < n; c++) {
      const p = new Uint8Array(w * h);
      for (let y = 0; y < h; y++) unpackRow(r.sub(counts[c * h + y]), p, y * w, w);
      planes.push(p);
    }
  }
  if (planes.length < 3) throw new PsdError(BROKEN);
  const rgba = new Uint8ClampedArray(w * h * 4);
  for (let i = 0; i < w * h; i++) {
    rgba[i * 4] = planes[0][i]; rgba[i * 4 + 1] = planes[1][i]; rgba[i * 4 + 2] = planes[2][i];
    rgba[i * 4 + 3] = planes[3] ? planes[3][i] : 255;
  }
  return { name: "Background", hidden: false, box: [0, 0, w, h], rgba, notes: [], kind: "pixels" };
}

// ---------------------------------------------------------------------------------------------------------------
// The writer: 8 bits a channel, RGB, RLE channels, Unicode names (and a Pascal name of their plain letters), the
// merged image the layers drawn over each other.

class Writer {
  buf = new Uint8Array(1 << 16);
  n = 0;
  grow(k: number) {
    if (this.n + k <= this.buf.length) return;
    let size = this.buf.length * 2;
    while (size < this.n + k) size *= 2;
    const b = new Uint8Array(size);
    b.set(this.buf.subarray(0, this.n));
    this.buf = b;
  }
  u8(v: number) { this.grow(1); this.buf[this.n++] = v & 255; }
  u16(v: number) { this.u8(v >> 8); this.u8(v); }
  u32(v: number) { this.u16((v >>> 16) & 0xffff); this.u16(v & 0xffff); }
  str(s: string) { for (let i = 0; i < s.length; i++) this.u8(s.charCodeAt(i)); }
  put(b: ArrayLike<number>) { this.grow(b.length); this.buf.set(b, this.n); this.n += b.length; }
  // a length-prefixed block, its length filled in after
  block(f: () => void, pad = 1) {
    const at = this.n;
    this.u32(0);
    f();
    while ((this.n - at - 4) % pad) this.u8(0);
    const len = this.n - at - 4;
    this.buf[at] = len >>> 24; this.buf[at + 1] = (len >>> 16) & 255; this.buf[at + 2] = (len >>> 8) & 255; this.buf[at + 3] = len & 255;
  }
  done() { return this.buf.slice(0, this.n); }
}

function packRow(src: Uint8Array, at: number, w: number, out: number[]) {
  let i = 0;
  while (i < w) {
    let run = 1;
    while (i + run < w && run < 128 && src[at + i + run] === src[at + i]) run++;
    if (run >= 2) { out.push(257 - run, src[at + i]); i += run; continue; }
    let lit = 1;
    while (i + lit < w && lit < 128 && !(i + lit + 1 < w && src[at + i + lit] === src[at + i + lit + 1])) lit++;
    out.push(lit - 1);
    for (let k = 0; k < lit; k++) out.push(src[at + i + k]);
    i += lit;
  }
}

function rlePlane(plane: Uint8Array, w: number, h: number): number[] {
  const rows: number[][] = [];
  for (let y = 0; y < h; y++) { const row: number[] = []; packRow(plane, y * w, w, row); rows.push(row); }
  const out: number[] = [];
  for (const r of rows) out.push(r.length >> 8, r.length & 255);
  for (const r of rows) for (const v of r) out.push(v);
  return out;
}

export function writePsd(width: number, height: number,
                         layers: { name: string; box: Box; rgba: Uint8ClampedArray; hidden?: boolean }[]): Uint8Array {
  const w = new Writer();
  w.str("8BPS"); w.u16(1); for (let i = 0; i < 6; i++) w.u8(0);
  w.u16(4); w.u32(height); w.u32(width); w.u16(8); w.u16(3);
  w.u32(0);                                                      // colour mode data
  w.u32(0);                                                      // image resources
  const chans = layers.map((l) => {
    const bw = l.box[2] - l.box[0], bh = l.box[3] - l.box[1];
    if (bw <= 0 || bh <= 0) return [[0, 0], [0, 0], [0, 0], [0, 0]];
    if (l.rgba.length !== bw * bh * 4) throw new PsdError(`layer "${l.name}" isn't the size of its box`);
    return [3, 0, 1, 2].map((c) => {
      const p = new Uint8Array(bw * bh);
      for (let i = 0; i < bw * bh; i++) p[i] = l.rgba[i * 4 + c];
      return [0, 1, ...rlePlane(p, bw, bh)];
    });
  });
  w.block(() => {                                                // layer and mask information
    w.block(() => {                                              // layer info
      w.u16((0x10000 - layers.length) & 0xffff);                 // negative: the merged alpha is transparency
      layers.forEach((l, li) => {
        const empty = l.box[2] <= l.box[0] || l.box[3] <= l.box[1];
        const [x0, y0, x1, y1] = empty ? [0, 0, 0, 0] : l.box;
        w.u32(y0); w.u32(x0); w.u32(y1); w.u32(x1);
        w.u16(4);
        [-1, 0, 1, 2].forEach((id, ci) => { w.u16(id & 0xffff); w.u32(chans[li][ci].length); });
        w.str("8BIM"); w.str("norm"); w.u8(255); w.u8(0); w.u8(l.hidden ? 2 : 0); w.u8(0);
        w.block(() => {
          w.u32(0);                                              // no mask
          w.u32(0);                                              // no blending ranges
          const plain = Array.from(l.name).map((c) => (c.charCodeAt(0) < 128 ? c : "_")).join("").slice(0, 255);
          w.u8(plain.length); w.str(plain);
          for (let k = (plain.length + 1) % 4; k % 4 !== 0; k++) w.u8(0);
          w.str("8BIM"); w.str("luni");
          w.block(() => { w.u32(l.name.length); for (let i = 0; i < l.name.length; i++) w.u16(l.name.charCodeAt(i)); w.u16(0); }, 4);
        });
      });
      for (const cs of chans) for (const c of cs) w.put(c);
    }, 2);
    w.u32(0);                                                    // global layer mask info
  });
  // the merged image: the layers drawn over each other
  const merged = new Float64Array(width * height * 4);
  for (const l of layers) {
    if (l.hidden) continue;
    const [x0, y0, x1, y1] = l.box, bw = x1 - x0;
    for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) {
      if (x < 0 || y < 0 || x >= width || y >= height) continue;
      const s = ((y - y0) * bw + (x - x0)) * 4, d = (y * width + x) * 4;
      const sa = l.rgba[s + 3] / 255, da = merged[d + 3];
      const oa = sa + da * (1 - sa);
      for (let c = 0; c < 3; c++) merged[d + c] = oa > 0 ? (l.rgba[s + c] * sa + merged[d + c] * da * (1 - sa)) / oa : 0;
      merged[d + 3] = oa;
    }
  }
  w.u16(1);
  const planes = [0, 1, 2, 3].map((c) => {
    const p = new Uint8Array(width * height);
    for (let i = 0; i < width * height; i++) p[i] = Math.round(c === 3 ? merged[i * 4 + 3] * 255 : merged[i * 4 + c]);
    return p;
  });
  const packed = planes.map((p) => {
    const rows: number[][] = [];
    for (let y = 0; y < height; y++) { const row: number[] = []; packRow(p, y * width, width, row); rows.push(row); }
    return rows;
  });
  for (const rows of packed) for (const r of rows) w.u16(r.length);
  for (const rows of packed) for (const r of rows) w.put(r);
  return w.done();
}
