// The Rigs page's plain warnings (1.3), with their fixes: only bones some animation moves are checked (a bone nothing
// moves can't go wrong). Picked against SC Motion's shipped rigs, which look right in the game and raise none, and a
// newcomer's first rig, which raised both (fixtures/rig_models.json).
import { BONE_DABS, FULL, fromBase64, MAX_DABS, paintSize } from "./paint";
import { movedBones, shares } from "./reach";
import { piecesOf, type Circle, type RigModel } from "./rig";

export interface RigWarning {
  kind: "tiny" | "body_all" | "faint" | "uncaught" | "covered" | "unpainted" | "unmatched";
  bones: string[];
  text: string;
  fix: "place_again" | "make_room" | "fade" | null;
  /** faint (1.3.1): the bone's largest share there, 0 to 1 */
  share?: number;
}

const TINY = 20;                 // a moved bone's circle under this (px) moves a dot
const BODY_ALL = 0.9;            // the first circle at this share of the picture's larger side covers it all
const WEAK = 0.6;                // a moved bone owning under this at its centre is held by the body
const MIN_R = 20;                // Make room never shrinks a circle under this

function own(m: RigModel, bone: string): number {
  const c = m.skin.find((s) => s.bone === bone);
  if (!c) return 0;
  return shares(m, m.skin.map((s) => s.bone), c.x, c.y)[bone] ?? 0;
}

/** The warnings for this rig, in a steady order: tiny circles in skin order, then the body's, then faint reach in skin
 *  order (1.3.1; `opaque`: the picture's opacityMask, null to look everywhere; `faint` false holds that check, while
 *  a rig's paintings are still being read, or when only the other warnings are wanted). */
export function rigWarnings(m: RigModel, opaque: Uint8Array | null = null, faint = true): RigWarning[] {
  // painted bones (1.3 C) are left out: their paint is their reach, their circle a token one
  const painted = (bone: string) => (m.dabs?.[bone]?.length ?? 0) > 0;
  const moved = new Set([...movedBones(m)].filter((b) => !painted(b)));
  const out: RigWarning[] = [];
  m.skin.forEach((c, i) => {
    if (i > 0 && moved.has(c.bone) && c.r < TINY) {
      out.push({ kind: "tiny", bones: [c.bone], fix: "place_again",
                 text: `${c.bone}'s reach circle covers almost nothing (${Math.round(c.r)} px): it moves a dot. `
                   + "Place it again from its joint to the tip of its part." });
    }
  });
  const first = m.skin[0];
  if (first && !painted(first.bone) && first.r >= BODY_ALL * Math.max(...m.size)) {
    const weak = m.skin.slice(1).filter((c) => moved.has(c.bone) && own(m, c.bone) < WEAK).map((c) => c.bone);
    if (weak.length) {
      out.push({ kind: "body_all", bones: weak, fix: "make_room",
                 text: `The body bone covers the whole picture, so it holds ${weak.join(" and ")} still.` });
    }
  }
  if (!faint) return out;
  const field = faintField(m, opaque);
  // an arm that holds a lot of the body far from its part (its circle too big) isn't faint: fading it can't help, and
  // fading another arm alone could take away a pull that was evening it out, so then nothing is faded
  const strong = field.checked.filter((b) => field.strong[b] > 0);
  for (const bone of field.checked) {
    if (field.strong[bone] > 0) {
      const n = Math.round(field.strong[bone] * 100);
      out.push({ kind: "faint", bones: [bone], fix: null, share: field.strong[bone],
                 text: `${bone} holds a lot of what the body holds, far from its part (up to ${n}%): it swings it when ${bone} moves. ` +
                   "Make its reach circle smaller, or paint its part and erase the rest." });
      continue;
    }
    const share = field.largest[bone];
    if (!share) continue;
    if (strong.length) {
      out.push({ kind: "faint", bones: [bone], fix: null, share,
                 text: `${bone} pulls a little on what the body holds (up to ${Math.round(share * 100)}%): it wobbles when ${bone} moves. ` +
                   `Fix ${strong.join(" and ")} first.` });
      continue;
    }
    if (!roomToFade(m, bone)) {
      out.push({ kind: "faint", bones: [bone], fix: null, share,
                 text: `${bone} can't be fixed here: the rig has too many painted bones for it. Erase its pull by hand.` });
      continue;
    }
    out.push({ kind: "faint", bones: [bone], fix: "fade", share,
               text: `${bone} pulls a little on what the body holds (up to ${Math.round(share * 100)}%): it wobbles when ${bone} moves.` });
  }
  return out;
}

// ---- faint reach (1.3.1) ---------------------------------------------------------------------------------------
// An arm's soft reach on what the body holds, away from the arm itself: a few percent of her head moves with the arm
// and it wobbles. Looked at on a grid of CELL picture pixels, at High (a painted bone by its painting, others by
// circle and dabs). A cell is faint for a bone some animation moves (not the first) when the first bone holds the most
// there, the bone's share is under FAINT_HIGH (a strong pull isn't faint), the picture shows there, it's farther than
// FAR from the bone's own part (where its share is at least OWN), and the wobble it makes there is at least WOBBLE px:
// its share times how far its turns carry that spot (each bone up its chain, not the first: its largest turn times the
// distance from its pivot). Every soft circle has a tail; what goes wrong is a limb turning far from its pivot, its
// tail swinging the body with it. A body bone's slide (a thrust's squish) is meant, so slides aren't counted.
// Picked on the 1.3 video's rig, where each arm swings her head by about 2.7 px (both together: 3.6 px, which shows
// in a close-up), against SC Motion's shipped rigs (2.3 px at most anywhere beyond 120 px). The fix fades the bone's pull from MARGIN to MARGIN + FADE from its part (never cut, so nothing tears
// where the part meets the body), wherever the first bone holds the most.
const CELL = 8;
const smooth = (t: number) => (t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t));
const FAINT_HIGH = 0.25;
const OWN = 0.5;
const MARGIN = 40;
const FADE = 50;
const FAR = 120;
const WOBBLE = 2.5;
const SOFT = 0.15;               // how wide each of the fade's soft gates is (in shares)
const MIN_CELLS = 4;             // fewer faint cells than this: noise, no warning

/** Each bone's largest turn (degrees) and move (px) over the rig's animations, from its keys or its moves' amounts
 *  (a trail counted as half its parent's turn). The check counts turns only. */
function moveAmounts(m: RigModel): Record<string, { turn: number; move: number }> {
  const out: Record<string, { turn: number; move: number }> = {};
  const get = (b: string) => (out[b] ??= { turn: 0, move: 0 });
  const trails: [string, number][] = [];
  for (const a of m.motion?.animations ?? []) {
    if (a.made === "generators") {
      for (const [bone, chans] of Object.entries(a.generators ?? {})) {
        for (const [ch, terms] of Object.entries(chans ?? {})) {
          let sum = 0;
          for (const t of terms ?? []) {
            if (t.kind === "push" || t.kind === "wobble") sum += Math.abs(t.amount);
            else if (t.kind === "points") sum += Math.max(0, ...t.points.map(([, v]) => Math.abs(v)));
            else if (t.kind === "pose") sum += Math.max(Math.abs(t.up), Math.abs(t.down));
            else if (t.kind === "trail") trails.push([bone, t.gain]);
          }
          const g = get(bone);
          if (ch === "turn") g.turn = Math.max(g.turn, sum);
          else g.move = Math.max(g.move, sum);
        }
      }
    } else {
      for (const [bone, tr] of Object.entries(a.keys ?? {})) {
        const g = get(bone);
        for (const k of tr.rotate ?? []) g.turn = Math.max(g.turn, Math.abs(k.turn));
        for (const k of tr.translate ?? []) g.move = Math.max(g.move, Math.hypot(k.x, k.y));
      }
    }
  }
  for (const [bone, gain] of trails) {
    const parent = m.bones.find((b) => b.name === bone)?.parent;
    if (parent) get(bone).turn = Math.max(get(bone).turn, 0.5 * Math.abs(gain) * (out[parent]?.turn ?? 0));
  }
  return out;
}

interface Field {
  cols: number;
  rows: number;
  checked: string[];                          // the bones looked at, in skin order
  share: Record<string, Float32Array>;        // each checked bone's share a cell
  go: Record<string, Float32Array>;           // how much of its pull is to go a cell, 0 to 1
  largest: Record<string, number>;            // its largest faint share (0 when too few faint cells)
  strong: Record<string, number>;             // its largest share over what the body holds far from its part, when
                                              // above FAINT_HIGH (then it isn't faint: fading can't help), else 0
}

const decoded = new Map<string, Uint8Array>();
function painting(text: string): Uint8Array {
  let a = decoded.get(text);
  if (!a) {
    if (decoded.size > 32) decoded.clear();
    a = fromBase64(text);
    decoded.set(text, a);
  }
  return a;
}

let lastField: { m: RigModel; opaque: Uint8Array | null; f: Field } | null = null;

function faintField(m: RigModel, opaque: Uint8Array | null): Field {
  if (lastField && lastField.m === m && lastField.opaque === opaque) return lastField.f;
  const [W, H] = m.size;
  const cols = Math.ceil(W / CELL), rows = Math.ceil(H / CELL), n = cols * rows;
  const [pw, ph] = paintSize(W, H);
  const bones = m.skin.map((c) => c.bone);
  const moved = movedBones(m);
  const floor = m.root_floor ?? 0.02;
  // each bone's pull a cell
  const pull = m.skin.map((c, b) => {
    const w = new Float32Array(n);
    const text = m.paint?.[c.bone];
    const own = text ? painting(text) : null;
    const dabs = own ? [] : m.dabs?.[c.bone] ?? [];
    for (let j = 0; j < rows; j++) {
      const y = j * CELL + CELL / 2;
      for (let i = 0; i < cols; i++) {
        const x = i * CELL + CELL / 2;
        let v: number;
        if (own) {
          v = (own[Math.min(ph - 1, Math.floor(y / 4)) * pw + Math.min(pw - 1, Math.floor(x / 4))] / 255) * FULL;
        } else {
          v = Math.exp(-((x - c.x) ** 2 + (y - c.y) ** 2) / (c.r * c.r)) * (c.s ?? 1);
          for (const [dx, dy, dr, ds] of dabs) v += Math.exp(-((x - dx) ** 2 + (y - dy) ** 2) / (dr * dr)) * ds;
        }
        if (b === 0) v = Math.max(v, floor);
        w[j * cols + i] = v;
      }
    }
    return w;
  });
  const total = new Float32Array(n);
  const rootLead = new Float32Array(n);       // the first bone's share less the strongest other's
  const seen = new Uint8Array(n);
  for (let k = 0; k < n; k++) {
    let t = 0, other = 0;
    for (let b = 0; b < pull.length; b++) {
      t += pull[b][k];
      if (b > 0) other = Math.max(other, pull[b][k]);
    }
    total[k] = t || 1;
    rootLead[k] = (pull[0][k] - other) / total[k];
    const j = Math.floor(k / cols), i = k % cols;
    const pj = Math.min(ph - 1, Math.floor((j * CELL + CELL / 2) / 4)), pi = Math.min(pw - 1, Math.floor((i * CELL + CELL / 2) / 4));
    seen[k] = opaque ? opaque[pj * pw + pi] : 1;
  }
  const f: Field = { cols, rows, checked: [], share: {}, go: {}, largest: {}, strong: {} };
  const amounts = moveAmounts(m);

  const first = bones[0];
  const byName = Object.fromEntries(m.bones.map((x) => [x.name, x]));
  bones.forEach((bone, b) => {
    // the bone and its parents up to (not with) the first bone: what carries a spot it pulls
    const chain: { x: number; y: number; turn: number; move: number }[] = [];
    for (let c: RigModel["bones"][number] | undefined = byName[bone]; c && c.name !== first; c = c.parent ? byName[c.parent] : undefined) {
      const am = amounts[c.name];
      if (am) chain.push({ x: c.px, y: c.py, turn: (am.turn * Math.PI) / 180, move: am.move });
    }
    if (b === 0 || !moved.has(bone)) return;
    const share = new Float32Array(n);
    for (let k = 0; k < n; k++) share[k] = pull[b][k] / total[k];
    if (!share.some((v) => v >= OWN)) return;                               // owns nothing: body_all's to say
    const dist = distanceFrom(share, cols, rows);
    const go = new Float32Array(n);
    let count = 0, largest = 0, strong = 0;
    for (let k = 0; k < n; k++) {
      if (rootLead[k] <= 0) continue;                                       // another bone holds the most here
      const d = dist[k] * CELL;
      if (d <= MARGIN) continue;
      // every gate soft, so the fade never jumps between neighbouring cells: the distance from the part, how faint
      // the pull is (none left to fade from FAINT_HIGH + SOFT), how clearly the first bone holds the most
      go[k] = smooth((d - MARGIN) / FADE) * (1 - smooth((share[k] - FAINT_HIGH) / SOFT)) * smooth(rootLead[k] / SOFT);
      // faded where the picture is see-through too: nothing shows there, and the game's grid would blend a pull left
      // there onto the body beside it (her neck, between her head and shoulders); the warning looks at what shows
      if (!seen[k] || d <= FAR) continue;
      const x = (k % cols) * CELL + CELL / 2, y = Math.floor(k / cols) * CELL + CELL / 2;
      let carried = 0;
      for (const c of chain) carried += Math.hypot(x - c.x, y - c.y) * c.turn;
      if (share[k] * carried < WOBBLE) continue;
      if (share[k] > FAINT_HIGH) strong = Math.max(strong, share[k]);
      else {
        count++;
        largest = Math.max(largest, share[k]);
      }
    }
    f.checked.push(bone);
    f.share[bone] = share;
    f.go[bone] = go;
    f.largest[bone] = count >= MIN_CELLS ? largest : 0;
    f.strong[bone] = strong;
  });
  lastField = { m, opaque, f };
  return f;
}

/** Each cell's distance (in cells) from the nearest cell whose share is at least OWN (two-pass chamfer, 1 and 1.414). */
function distanceFrom(share: Float32Array, cols: number, rows: number): Float32Array {
  const d = new Float32Array(cols * rows);
  for (let k = 0; k < d.length; k++) d[k] = share[k] >= OWN ? 0 : Infinity;
  const D = Math.SQRT2;
  for (let j = 0; j < rows; j++) {
    for (let i = 0; i < cols; i++) {
      const k = j * cols + i;
      let v = d[k];
      if (i > 0) v = Math.min(v, d[k - 1] + 1);
      if (j > 0) {
        v = Math.min(v, d[k - cols] + 1);
        if (i > 0) v = Math.min(v, d[k - cols - 1] + D);
        if (i < cols - 1) v = Math.min(v, d[k - cols + 1] + D);
      }
      d[k] = v;
    }
  }
  for (let j = rows - 1; j >= 0; j--) {
    for (let i = cols - 1; i >= 0; i--) {
      const k = j * cols + i;
      let v = d[k];
      if (i < cols - 1) v = Math.min(v, d[k + 1] + 1);
      if (j < rows - 1) {
        v = Math.min(v, d[k + cols] + 1);
        if (i < cols - 1) v = Math.min(v, d[k + cols + 1] + D);
        if (i > 0) v = Math.min(v, d[k + cols - 1] + D);
      }
      d[k] = v;
    }
  }
  return d;
}

/** Whether `bone` can be faded: its painting becomes up to 8 dabs, and the other bones' dabs must leave room for them
 *  under the rig's 32 (none of theirs cut). */
export function roomToFade(m: RigModel, bone: string): boolean {
  const others = Object.entries(m.dabs ?? {}).reduce((t, [b, ds]) => t + (b === bone ? 0 : ds.length), 0);
  return others + BONE_DABS <= MAX_DABS;
}

/** How much of `bone`'s pull is to go, at the painting's size (a quarter of the picture): 0 near the bone's own part
 *  and wherever another bone than the first holds the most, rising smoothly to 1 far over what the body holds (the
 *  picture's see-through parts too: only the warning looks at what shows). */
export function faintAreas(m: RigModel, bone: string, opaque: Uint8Array | null): Float32Array {
  const [pw, ph] = paintSize(m.size[0], m.size[1]);
  const out = new Float32Array(pw * ph);
  const f = faintField(m, opaque);
  const go = f.go[bone];
  if (!go) return out;
  for (let j = 0; j < ph; j++) {
    const cj = Math.min(f.rows - 1, Math.floor((j * 4 + 2) / CELL));
    for (let i = 0; i < pw; i++) out[j * pw + i] = go[cj * f.cols + Math.min(f.cols - 1, Math.floor((i * 4 + 2) / CELL))];
  }
  return out;
}

/** Shrinks the other circles that keep each of `bones` under `target` at its own centre (the strongest there first,
 *  each as little as needed, never under 20 px). The same model when nothing needs it. */
export function makeRoom(m: RigModel, bones: string[], target = 0.8): RigModel {
  let skin: Circle[] = m.skin;
  const now = (): RigModel => ({ ...m, skin });
  for (const bone of bones) {
    const c = skin.find((s) => s.bone === bone);
    if (!c) continue;
    const kept = skin;                                       // put back if no shrinking gives it its part
    const others = skin.filter((s) => s.bone !== bone)
      .map((s) => ({ s, w: Math.exp(-((c.x - s.x) ** 2 + (c.y - s.y) ** 2) / (s.r * s.r)) * (s.s ?? 1) }))
      .sort((a, b) => b.w - a.w);
    for (const { s } of others) {
      if (own(now(), bone) >= target) break;
      const with_ = (r: number) => skin.map((x) => (x.bone === s.bone ? { ...x, r } : x));
      if (s.r <= MIN_R) continue;
      // the largest radius (to a pixel) that gives the bone its target, or the smallest allowed
      let lo = MIN_R, hi = s.r;
      skin = with_(lo);
      if (own(now(), bone) < target) {                     // even at its smallest it doesn't help: as it was
        skin = with_(s.r);
        continue;
      }
      while (hi - lo > 1) {
        const mid = (lo + hi) / 2;
        skin = with_(mid);
        if (own(now(), bone) >= target) lo = mid;
        else hi = mid;
      }
      skin = with_(Math.floor(lo));
    }
    if (own(now(), bone) < target) skin = kept;              // can't be given its part: nothing shrunk for it
  }
  return skin === m.skin ? m : now();
}

/** 1.4.5 part 2: one of the scene's layers as the Pieces list shows it (open_rig's scene "draws"). */
export interface SceneDraw { index: number; label: string; kind: "skin" | "ride" | "rig" | "frames" | "other"; after: string | null;
                             picture: string | null }

type Box = [number, number, number, number];

/** 1.4.5 part 2: a bone-less piece drawn over a scene draw that is still below it in the order (not placed after it
 *  or a later piece): the eyes riding the neck hidden by a torso piece. `shapes`: each bone-less piece's shape box;
 *  `boxes`: each draw's game picture's visible box, by layer index. A draw it can't read (no picture, no box) says
 *  nothing; the skin's own pictures are cut, not covered. */
export function coveredWarnings(m: RigModel, draws: SceneDraw[], shapes: Record<string, Box>,
                                boxes: Record<number, Box | null>): RigWarning[] {
  const order = piecesOf(m).map((p) => p.name);
  const after = m.sceneAfter ?? {};
  const out: RigWarning[] = [];
  for (const d of draws) {
    const box = boxes[d.index];
    if (d.kind === "skin" || !box) continue;
    const placed = Object.hasOwn(after, String(d.index)) ? after[String(d.index)] : null;
    const at = placed ? order.indexOf(placed) : -1;
    const over = piecesOf(m).filter((p, i) => !p.bone && i > at && shapes[p.name] &&
      shapes[p.name][0] < box[2] && shapes[p.name][2] > box[0] && shapes[p.name][1] < box[3] && shapes[p.name][3] > box[1]);
    if (!over.length) continue;
    const names = over.map((p) => p.name);
    out.push({ kind: "covered", bones: [], fix: null,
               text: `"${d.label}" is drawn under the piece ${names.join(", ")}, which covers it: in the Pieces list, ` +
                     `move it after ${names[names.length - 1]}.` });
  }
  return out;
}

/** 1.4.5 part 2 (the final review): a piece bending with a bone that isn't painted: the kit leaves it out, and a save
 *  doesn't write it, so it's said here, one warning a bone. */
export function pieceWarnings(m: RigModel): RigWarning[] {
  const painted = (b: string) => (m.paint ? !!m.paint[b] : (m.painted ?? []).includes(b));
  const by = new Map<string, string[]>();
  for (const p of m.cuts?.pieces ?? []) {
    if (p.bone && m.skin.some((c) => c.bone === p.bone) && !painted(p.bone)) by.set(p.bone, [...(by.get(p.bone) ?? []), p.name]);
  }
  return [...by].map(([bone, names]) => ({
    kind: "unpainted" as const, bones: [bone], fix: null,
    text: `${names.join(", ")} bend${names.length === 1 ? "s" : ""} with ${bone}, which isn't painted: the game leaves ` +
          `${names.length === 1 ? "it" : "them"} out, and saving drops ${names.length === 1 ? "it" : "them"}, until ${bone} is painted ` +
          `(or pick No bone in the Pieces list).`,
  }));
}
