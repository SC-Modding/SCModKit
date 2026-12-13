// The Motion view's model: each animation's length, how it's made (generators the sidecar bakes with scrig_core.gen,
// or keys by hand), its generator terms and its keys, in the picture's terms (x and y in pixels, y down; turn in
// degrees, clockwise), as the sidecar gives them (scmk_rig_motion.py). Each edit gives a new model or throws plain
// words; the sidecar checks the same and writes only what changed.
import type { Skeleton } from "./kitrig";
import type { RigModel } from "./rig";

export type Channel = "x" | "y" | "turn";
export const CHANNELS: Channel[] = ["x", "y", "turn"];
export type Term =
  | { kind: "push"; amount: number; lag: number }
  | { kind: "wobble"; amount: number; lag: number; shift: number; k: number; c: number; gain: number }
  | { kind: "points"; points: [number, number][] }
  | { kind: "pose"; up: number; down: number; lag: number }
  | { kind: "trail"; k: number; c: number; gain: number };          // 1.3 C: the parent's turn, late (turn only)
export interface TrKey { time: number; x: number; y: number; stepped: boolean }
export interface RoKey { time: number; turn: number; stepped: boolean }
export interface Tracks { translate?: TrKey[]; rotate?: RoKey[] }
export type Recipe = Record<string, Partial<Record<Channel, Term[]>>>;
export interface MotionAnim {
  name: string;
  length: number;                 // seconds a stroke
  made: "generators" | "keys";
  per_stroke: number | null;      // keys a stroke the generators bake
  used: string[];                 // what keeps it from going ("scene.json")
  keys: Record<string, Tracks>;
  generators: Recipe | null;
}
export interface Motion { animations: MotionAnim[]; notes: string[] }
export interface KeyRow { time: number; x: number | null; y: number | null; turn: number | null; stepped: boolean }

const NAME = /^[a-z][a-z0-9_]*$/;
const NAMES: Record<string, string> = { amount: "amount", lag: "lag", shift: "shift", k: "stiffness (k)", c: "damping (c)", gain: "gain",
                                        up: "up", down: "down" };
const FIELDS: Record<string, string[]> = { push: ["amount", "lag"], wobble: ["amount", "lag", "shift", "k", "c", "gain"],
                                           pose: ["up", "down", "lag"], trail: ["k", "c", "gain"] };
const DEFAULTS: Record<Term["kind"], Term> = {
  push: { kind: "push", amount: 10, lag: 0 },
  wobble: { kind: "wobble", amount: 10, lag: 0, shift: 0, k: 180, c: 11, gain: 1 },
  points: { kind: "points", points: [[0, 0], [0.5, 10]] },
  pose: { kind: "pose", up: 0, down: 0, lag: 0 },
  trail: { kind: "trail", k: 180, c: 11, gain: 1 },
};
const same = (a: number, b: number) => Math.abs(a - b) < 1e-9;
const finite = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

function find(m: RigModel, name: string): MotionAnim {
  const a = m.motion?.animations.find((x) => x.name === name);
  if (!a) throw new Error(`There is no animation "${name}".`);
  if (m.locked) throw new Error(m.locked);
  return a;
}

function put(m: RigModel, a: MotionAnim): RigModel {
  return { ...m, motion: { ...m.motion!, animations: m.motion!.animations.map((x) => (x.name === a.name ? a : x)) } };
}

function bone(m: RigModel, name: string): void {
  if (!m.bones.some((b) => b.name === name)) throw new Error(`There is no bone "${name}".`);
}

function generators(a: MotionAnim): Recipe {
  if (a.made !== "generators" || !a.generators) throw new Error(`${a.name}'s keys are edited by hand: make it with generators first.`);
  return a.generators;
}

function byHand(a: MotionAnim): void {
  if (a.made !== "keys") throw new Error(`${a.name} is made with generators: its keys are baked from them.`);
}

/** gen.spring's step (240 a stroke) is stable for these: the swing dies down instead of growing. */
export function settles(k: number, c: number, stroke: number): boolean {
  const dt = stroke / 240;
  return c * dt < 2 && k * dt * dt < 4 - 2 * c * dt;
}

/** The sidecar's checks of one term (scmk_rig_motion.check_terms), with its words; with the stroke, a wobble whose
 *  spring can't settle at it too. */
export function checkTerm(t: Term, where: string, stroke?: number): void {
  if (t.kind === "points") {
    const ok = Array.isArray(t.points) && t.points.length >= 2 &&
      t.points.every((p) => Array.isArray(p) && p.length === 2 && p.every(finite) && p[0] >= 0 && p[0] <= 1);
    if (!ok) throw new Error(`${where}: points need two or more [t, value], t from 0 to 1`);
    return;
  }
  if (!(t.kind in FIELDS)) throw new Error(`${where}: "${(t as { kind: string }).kind}" isn't a kind of move (push, wobble, pose, trail or points)`);
  const v = t as unknown as Record<string, unknown>;
  for (const f of FIELDS[t.kind]) if (!finite(v[f])) throw new Error(`${where}: a ${t.kind}'s ${NAMES[f]} is not a number`);
  for (const f of ["lag", "shift"]) {
    if (f in v && !((v[f] as number) >= -1 && (v[f] as number) <= 1)) throw new Error(`${where}: a ${f} is a part of a stroke, -1 to 1`);
  }
  if (t.kind === "pose") {
    const most = where.endsWith("turn") ? 360 : 10000;           // a full turn; a slide well past any picture
    for (const v of [t.up, t.down]) {
      if (Math.abs(v) > most) throw new Error(`${where}: a pose of ${Math.round(v)} is too far (at most ${most}).`);
    }
  }
  if (t.kind === "wobble" || t.kind === "trail") {
    if (t.k <= 0) throw new Error(`${where}: a ${t.kind}'s stiffness (k) is above 0`);
    if (t.c < 0) throw new Error(`${where}: a ${t.kind}'s damping (c) is 0 or more`);
    if (t.kind === "trail" && !where.endsWith(" turn")) throw new Error(`${where}: a trail only turns: put it on turn`);
    if (stroke !== undefined && !settles(t.k, t.c, stroke)) {
      throw new Error(`${where}: this ${t.kind}'s spring can't settle at a ${stroke.toFixed(2)} s stroke (stiffness ${t.k}, ` +
                      `damping ${t.c}): make them smaller, or the stroke shorter`);
    }
  }
}

function withChannel(a: MotionAnim, b: string, ch: Channel, terms: Term[]): MotionAnim {
  const g = { ...generators(a) };
  const chans = { ...(g[b] ?? {}) };
  if (terms.length) chans[ch] = terms;
  else delete chans[ch];
  if (Object.keys(chans).length) g[b] = chans;
  else delete g[b];
  return { ...a, generators: g };
}

export function addTerm(m: RigModel, anim: string, b: string, ch: Channel, kind: Term["kind"]): RigModel {
  const a = find(m, anim);
  generators(a);
  bone(m, b);
  const terms = [...(a.generators![b]?.[ch] ?? []), structuredClone(DEFAULTS[kind])];
  const next = withChannel(a, b, ch, terms);
  return put(m, { ...next, length: next.length > 0 ? next.length : 0.8 });
}

export function setTerm(m: RigModel, anim: string, b: string, ch: Channel, i: number, term: Term): RigModel {
  const a = find(m, anim);
  const terms = [...(generators(a)[b]?.[ch] ?? [])];
  if (i < 0 || i >= terms.length) throw new Error(`${b} ${ch} has no move ${i + 1}.`);
  checkTerm(term, `${b} ${ch}`, a.length > 0 ? a.length : 0.8);
  terms[i] = term;
  return put(m, withChannel(a, b, ch, terms));
}

export function removeTerm(m: RigModel, anim: string, b: string, ch: Channel, i: number): RigModel {
  const a = find(m, anim);
  const terms = (generators(a)[b]?.[ch] ?? []).filter((_, j) => j !== i);
  return put(m, withChannel(a, b, ch, terms));
}

/** The stroke's length: generators bake to it; keys by hand have their times scaled. */
export function setLength(m: RigModel, anim: string, s: number): RigModel {
  const a = find(m, anim);
  if (!finite(s) || s < 0.05 || s > 30) throw new Error("A stroke is 0.05 to 30 seconds.");
  if (a.made === "generators") {
    for (const [b, chans] of Object.entries(a.generators ?? {})) {
      for (const ch of CHANNELS) for (const t of chans[ch] ?? []) checkTerm(t, `${b} ${ch}`, s);
    }
    return put(m, { ...a, length: s });
  }
  if (!(a.length > 0)) throw new Error(`${a.name}'s keys are all at 0 s: there is nothing to stretch.`);
  const f = s / a.length;
  const keys: Record<string, Tracks> = {};
  for (const [b, t] of Object.entries(a.keys)) {
    keys[b] = {
      ...(t.translate ? { translate: t.translate.map((k) => ({ ...k, time: k.time * f })) } : {}),
      ...(t.rotate ? { rotate: t.rotate.map((k) => ({ ...k, time: k.time * f })) } : {}),
    };
  }
  return put(m, { ...a, length: s, keys });
}

export function setPerStroke(m: RigModel, anim: string, n: number): RigModel {
  const a = find(m, anim);
  generators(a);
  if (!Number.isInteger(n) || n < 2 || n > 120) throw new Error("Keys a stroke is a whole number, 2 to 120.");
  return put(m, { ...a, per_stroke: n });
}

export function newAnimation(m: RigModel, name: string): RigModel {
  if (m.locked) throw new Error(m.locked);
  if (!NAME.test(name)) throw new Error(`"${name}" can't be an animation's name: a to z, 0 to 9 and _, starting with a letter.`);
  if (m.motion!.animations.some((a) => a.name === name)) throw new Error(`There is an animation "${name}" already.`);
  const a: MotionAnim = { name, length: 0.8, made: "generators", per_stroke: 16, used: [], keys: {}, generators: {} };
  return { ...m, motion: { ...m.motion!, animations: [...m.motion!.animations, a] } };
}

export function removeAnimation(m: RigModel, name: string): RigModel {
  const a = find(m, name);
  if (a.used.length) throw new Error(`"${name}" can't go: ${a.used.join(", ")} names it.`);
  if (m.motion!.animations.length <= 1) throw new Error("A rig needs at least one animation.");
  return { ...m, motion: { ...m.motion!, animations: m.motion!.animations.filter((x) => x.name !== name) } };
}

/** Made with generators from now on: its keys are baked from them (none yet: nothing moves). */
export function useGenerators(m: RigModel, anim: string): RigModel {
  const a = find(m, anim);
  return put(m, { ...a, made: "generators", per_stroke: a.per_stroke ?? 16, generators: a.generators ?? {},
                  length: a.length > 0 ? a.length : 0.8 });
}

/** Edited by hand from now on, starting from the keys its generators baked last (the preview of this very model:
 *  the window passes none while that's on its way, so nothing is lost to stale or missing keys). */
export function useKeys(m: RigModel, anim: string, baked: Record<string, Tracks>): RigModel {
  const a = find(m, anim);
  if (Object.keys(a.generators ?? {}).some((b) => !Object.hasOwn(baked, b))) {
    throw new Error(`Wait for the preview: ${anim}'s keys aren't baked yet.`);
  }
  return put(m, { ...a, made: "keys", per_stroke: null, generators: null, keys: baked });
}

/** The keys table's rows for a bone: its translate and rotate keys merged by time. */
export function keyRows(a: MotionAnim, b: string): KeyRow[] {
  const t = a.keys[b] ?? {};
  const rows: KeyRow[] = [];
  const row = (time: number) => {
    let r = rows.find((x) => same(x.time, time));
    if (!r) rows.push(r = { time, x: null, y: null, turn: null, stepped: false });
    return r;
  };
  for (const k of t.translate ?? []) Object.assign(row(k.time), { x: k.x, y: k.y, stepped: k.stepped });
  for (const k of t.rotate ?? []) {
    const r = row(k.time);
    r.turn = k.turn;
    r.stepped = r.stepped || k.stepped;
  }
  return rows.sort((p, q) => p.time - q.time);
}

function timeOk(a: MotionAnim, b: string, time: number, except: number | null): void {
  if (!finite(time) || time < 0 || time > a.length + 1e-9) {
    throw new Error(`A key's time is 0 to the stroke's length (${a.length.toFixed(2)} s).`);
  }
  if (keyRows(a, b).some((r) => same(r.time, time) && (except === null || !same(r.time, except)))) {
    throw new Error(`There is a key at ${time.toFixed(2)} s already.`);
  }
}

const sorted = <T extends { time: number }>(ks: T[]) => [...ks].sort((p, q) => p.time - q.time);

// a keyed animation's length as the kit reads it: its last key's time
function keyedLength(keys: Record<string, Tracks>): number {
  let end = 0;
  for (const t of Object.values(keys)) for (const k of [...(t.translate ?? []), ...(t.rotate ?? [])]) end = Math.max(end, k.time);
  return end;
}

/** One cell of the keys table: x, y or turn at a key's time (a track's key is added there if it has none), the
 *  key's time (both tracks' keys move), or whether it's stepped. */
export function setKey(m: RigModel, anim: string, b: string, time: number, field: "time" | Channel | "stepped",
                       value: number | boolean): RigModel {
  const a = find(m, anim);
  byHand(a);
  const t: Tracks = { ...(a.keys[b] ?? {}) };
  if (field === "stepped") {
    t.translate = t.translate?.map((k) => (same(k.time, time) ? { ...k, stepped: !!value } : k));
    t.rotate = t.rotate?.map((k) => (same(k.time, time) ? { ...k, stepped: !!value } : k));
  } else if (!finite(value)) {
    throw new Error(`A key's ${field} is a number.`);
  } else if (field === "time") {
    timeOk(a, b, value, time);
    t.translate = t.translate && sorted(t.translate.map((k) => (same(k.time, time) ? { ...k, time: value } : k)));
    t.rotate = t.rotate && sorted(t.rotate.map((k) => (same(k.time, time) ? { ...k, time: value } : k)));
  } else if (field === "turn") {
    const has = (t.rotate ?? []).some((k) => same(k.time, time));
    t.rotate = has ? t.rotate!.map((k) => (same(k.time, time) ? { ...k, turn: value } : k))
                   : sorted([...(t.rotate ?? []), { time, turn: value, stepped: false }]);
  } else {
    const has = (t.translate ?? []).some((k) => same(k.time, time));
    t.translate = has ? t.translate!.map((k) => (same(k.time, time) ? { ...k, [field]: value } : k))
                      : sorted([...(t.translate ?? []), { time, x: 0, y: 0, stepped: false, [field]: value }]);
  }
  if (!t.translate) delete t.translate;
  if (!t.rotate) delete t.rotate;
  const keys = { ...a.keys, [b]: t };
  return put(m, { ...a, keys, length: field === "time" ? keyedLength(keys) : a.length });
}

/** A new key on both tracks at a time, at rest (0, 0, 0). */
export function addKey(m: RigModel, anim: string, b: string, time: number): RigModel {
  const a = find(m, anim);
  byHand(a);
  bone(m, b);
  timeOk(a, b, time, null);
  const t = a.keys[b] ?? {};
  const next: Tracks = { translate: sorted([...(t.translate ?? []), { time, x: 0, y: 0, stepped: false }]),
                         rotate: sorted([...(t.rotate ?? []), { time, turn: 0, stepped: false }]) };
  return put(m, { ...a, keys: { ...a.keys, [b]: next } });
}

/** 1.3.1's key bar: a new key at a time on each track the bone has keys on, holding the value the track has there
 *  (straight between its neighbours; a stepped key's value, and its step, after one), so the motion doesn't change. */
export function insertKey(m: RigModel, anim: string, b: string, time: number): RigModel {
  const a = find(m, anim);
  byHand(a);
  bone(m, b);
  timeOk(a, b, time, null);
  const t = a.keys[b] ?? {};
  // the key holding `time` (the last at or before it) and the next, and how far between
  function around<K extends { time: number; stepped: boolean }>(ks: K[]): { at: K; next: K | null; u: number } {
    const at = [...ks].reverse().find((k) => k.time <= time) ?? ks[0];
    const next = ks.find((k) => k.time > time) ?? null;
    const u = next && !at.stepped && next.time > at.time ? Math.max(0, (time - at.time) / (next.time - at.time)) : 0;
    return { at, next, u };
  }
  const mix = (p: number, q: number | undefined, u: number) => (q === undefined ? p : p + (q - p) * u);
  const next: Tracks = { ...t };
  if (t.translate?.length) {
    const { at, next: n, u } = around(t.translate);
    next.translate = sorted([...t.translate, { time, x: mix(at.x, n?.x, u), y: mix(at.y, n?.y, u), stepped: at.stepped }]);
  }
  if (t.rotate?.length) {
    const { at, next: n, u } = around(t.rotate);
    next.rotate = sorted([...t.rotate, { time, turn: mix(at.turn, n?.turn, u), stepped: at.stepped }]);
  }
  if (!t.translate?.length && !t.rotate?.length) return addKey(m, anim, b, time);
  return put(m, { ...a, keys: { ...a.keys, [b]: next } });
}

/** 1.3.1's key bar: where a key may be dragged, from its last neighbour's time + 0.01 s to its next's - 0.01 s; null
 *  for the keys at the stroke's start and end, which stay (moving them would shift or shorten the whole loop). */
export function keyDragRange(a: MotionAnim, b: string, time: number): [number, number] | null {
  if (same(time, 0) || same(time, a.length)) return null;
  const times = keyRows(a, b).map((r) => r.time);
  const i = times.findIndex((x) => same(x, time));
  if (i < 0) return null;
  // on the hundredth, so a key dragged to a limit is saved at a round time (0.21, not 0.21000000000000002)
  const lo = snapTime(i > 0 ? times[i - 1] + 0.01 : 0.01), hi = snapTime(i < times.length - 1 ? times[i + 1] - 0.01 : a.length - 0.01);
  return lo <= hi ? [lo, hi] : null;
}

/** A time to the hundredth of a second. */
export function snapTime(t: number): number {
  return Math.round(t * 100) / 100;
}

export function removeKey(m: RigModel, anim: string, b: string, time: number): RigModel {
  const a = find(m, anim);
  byHand(a);
  const t = a.keys[b] ?? {};
  const next: Tracks = {};
  const tr = (t.translate ?? []).filter((k) => !same(k.time, time));
  const ro = (t.rotate ?? []).filter((k) => !same(k.time, time));
  if (tr.length) next.translate = tr;
  if (ro.length) next.rotate = ro;
  const keys = { ...a.keys };
  if (Object.keys(next).length) keys[b] = next;
  else delete keys[b];
  return put(m, { ...a, keys, length: keyedLength(keys) });
}

/** An animation's keys from a skeleton (the preview's: what the generators bake), in the picture's terms. */
export function bakedKeys(skeleton: Skeleton | undefined, anim: string): Record<string, Tracks> {
  const out: Record<string, Tracks> = {};
  for (const [b, kinds] of Object.entries(skeleton?.animations?.[anim]?.bones ?? {})) {
    const t: Tracks = {};
    if (kinds.translate?.length) {
      t.translate = kinds.translate.map((k) => ({ time: k.time ?? 0, x: k.x ?? 0, y: -(k.y ?? 0), stepped: k.curve === "stepped" }));
    }
    if (kinds.rotate?.length) {
      t.rotate = kinds.rotate.map((k) => ({ time: k.time ?? 0, turn: -(k.value ?? k.angle ?? 0), stepped: k.curve === "stepped" }));
    }
    out[b] = t;
  }
  return out;
}

/** The animations of the model's motion that move a bone (by generators or keys). */
export function movedBy(m: RigModel, b: string): string[] {
  return (m.motion?.animations ?? [])
    .filter((a) => (a.made === "generators" ? Object.hasOwn(a.generators ?? {}, b) : Object.hasOwn(a.keys, b)))
    .map((a) => a.name);
}

/** A bone renamed in the motion too (its generators and keys follow it, in their places). */
export function renameInMotion(m: RigModel, from: string, to: string): RigModel {
  if (!m.motion) return m;
  const re = <T>(o: Record<string, T> | null) =>
    o && Object.fromEntries(Object.entries(o).map(([k, v]) => [k === from ? to : k, v]));
  return { ...m, motion: { ...m.motion, animations: m.motion.animations.map((a) => ({ ...a, keys: re(a.keys)!, generators: re(a.generators) })) } };
}

// ---- the pose move (step 1.3 B): two drags, up then down, on one part's channel ----------------------------------
const POSE_MOST: Record<Channel, number> = { turn: 360, x: 10000, y: 10000 };

function poseTerm(m: RigModel, anim: string, b: string, ch: Channel): Extract<Term, { kind: "pose" }> | null {
  const a = find(m, anim);
  const t = (a.generators?.[b]?.[ch] ?? []).find((x) => x.kind === "pose");
  return (t as Extract<Term, { kind: "pose" }>) ?? null;
}

/** Which side the next drag sets: up with no pose yet, then down, then the side nearer the slider (the deepest
 *  moment, 0.5, is up's; the stroke's start is down's). */
export function poseSide(m: RigModel, anim: string, b: string, ch: Channel, phase: number): "up" | "down" {
  const t = poseTerm(m, anim, b, ch);
  if (!t) return "up";
  if (t.down === 0) return "down";
  return Math.abs((((phase % 1) + 1) % 1) - 0.5) < 0.25 ? "up" : "down";
}

/** One side of the part's pose on a channel: the pose move added if the channel has none, else that side replaced
 *  (never a second pose term). */
export function setPose(m: RigModel, anim: string, b: string, ch: Channel, side: "up" | "down", value: number): RigModel {
  const a = find(m, anim);
  generators(a);
  bone(m, b);
  if (!finite(value)) throw new Error(`${b} ${ch}: the pose isn't a number.`);
  if (Math.abs(value) > POSE_MOST[ch]) {
    throw new Error(`${b} ${ch}: a pose of ${Math.round(value)} is too far (at most ${POSE_MOST[ch]}).`);
  }
  const terms = [...(a.generators![b]?.[ch] ?? [])];
  const i = terms.findIndex((x) => x.kind === "pose");
  const old = (i >= 0 ? terms[i] : structuredClone(DEFAULTS.pose)) as Extract<Term, { kind: "pose" }>;
  const next: Term = { ...old, [side]: value };
  checkTerm(next, `${b} ${ch}`, a.length > 0 ? a.length : 0.8);
  if (i >= 0) terms[i] = next;
  else terms.push(next);
  const done = withChannel(a, b, ch, terms);
  return put(m, { ...done, length: done.length > 0 ? done.length : 0.8 });
}

/** A Shift drag's slide as poses on x and y: a direction it didn't move in, with no pose there yet, gets none (a
 *  straight-down slide adds no empty x pose). */
export function slidePose(m: RigModel, anim: string, b: string, side: "up" | "down", dx: number, dy: number): RigModel {
  let next = m;
  for (const [ch, v] of [["x", dx], ["y", dy]] as [Channel, number][]) {
    if (v === 0 && !poseTerm(next, anim, b, ch)) continue;
    next = setPose(next, anim, b, ch, side, v);
  }
  return next;
}

/** Which side a Shift drag sets: as poseSide, from whichever of x and y has a pose (a straight slide makes only one),
 *  the one with both sides first (a straight slide down after a diagonal one leaves the other's down at 0). */
export function slideSide(m: RigModel, anim: string, b: string, phase: number): "up" | "down" {
  const posed = (["x", "y"] as Channel[]).filter((ch) => poseTerm(m, anim, b, ch));
  const ch = posed.find((c) => poseTerm(m, anim, b, c)!.down !== 0) ?? posed[0] ?? "y";
  return poseSide(m, anim, b, ch, phase);
}

/** A finished drag as the pose it sets (rounded: a turn to a tenth of a degree, a slide to whole px), and the side;
 *  null when it rounds to nothing on a part with no pose there yet (a click with a shake poses nothing). */
export function posedFromDrag(m: RigModel, anim: string, b: string,
                              drag: { turn: number; dx: number; dy: number; slide: boolean }, phase: number):
    { model: RigModel; side: "up" | "down" } | null {
  if (drag.slide) {
    const dx = Math.round(drag.dx), dy = Math.round(drag.dy);
    if (dx === 0 && dy === 0) return null;
    const side = slideSide(m, anim, b, phase);
    return { model: slidePose(m, anim, b, side, dx, dy), side };
  }
  const v = Math.round(drag.turn * 10) / 10;
  if (v === 0 && !poseTerm(m, anim, b, "turn")) return null;
  const side = poseSide(m, anim, b, "turn", phase);
  return { model: setPose(m, anim, b, "turn", side, v), side };
}
