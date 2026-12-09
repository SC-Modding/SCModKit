// The Rigs section's model: the bones' places on the picture (pixels, y down), the reach circles, the floor and the
// pinned edges, as the sidecar gives them (scmk_rig_project.py). Each edit gives a new model or throws plain words;
// the sidecar writes only what changed when it's saved.

import type { Skeleton, Skin } from "./kitrig";
import type { MaskRecipe } from "./masks";
import { movedBy, renameInMotion, type Motion } from "./motion";
import type { Shader } from "./skingl";

export type Side = "left" | "right" | "top" | "bottom";
export const SIDES: Side[] = ["left", "right", "top", "bottom"];

export interface RigBone {
  name: string;
  parent: string | null;
  px: number;
  py: number;
  used: string[];          // what keeps it from going: an animation that moves it, scene.json, springs, detail
  rotation?: number;       // its turn in degrees (a Spine rig's), shown, not edited; its children move in that frame
}

// a bone's frame's turn: the rotations of it and the bones above it
function turnOf(m: RigModel, name: string | null): number {
  let t = 0;
  for (let q = name; q !== null; q = m.bones.find((b) => b.name === q)?.parent ?? null) {
    t += m.bones.find((b) => b.name === q)?.rotation ?? 0;
  }
  return t;
}

// the bones under one (all the way down)
function under(m: RigModel, name: string): string[] {
  const out: string[] = [];
  for (const b of m.bones) if (b.parent === name) out.push(b.name, ...under(m, b.name));
  return out;
}

// whether an animation moves a bone along (translate keys not all 0, or generators on x or y): such moves are in its
// parent's frame, which a turn would turn
function translated(m: RigModel, name: string): boolean {
  return (m.motion?.animations ?? []).some((a) => (a.made === "generators"
    ? !!(a.generators?.[name]?.x?.length || a.generators?.[name]?.y?.length)
    : (a.keys[name]?.translate ?? []).some((k) => k.x || k.y)));
}

const moversText = (ms: string[]) => (ms.length === 1 ? `${ms[0]} moves` : `${ms.join(", ")} move`);

export interface Circle {
  bone: string;
  x: number;
  y: number;
  r: number;
  s: number | null;        // strength (1 when left out)
}

export interface RigModel {
  size: [number, number];
  bones: RigBone[];
  skin: Circle[];
  root_floor: number | null;
  pin: Partial<Record<Side, number>>;
  locked: string | null;   // why this rig can only be looked at
  motion?: Motion;         // the animations (0.9.12): lengths, keys, generators
  masks?: { files: string[]; recipes: Record<string, MaskRecipe> };   // the rig folder's masks (0.9.13)
}

export type Picture = { game: string } | { file: string };

/** A quality tier's knobs the preview follows, as the kit's table has them. */
export interface Knobs {
  grid: [number, number];
  max_bones: number;
  rate: number;
  samples: number | null;
  smooth_keys: boolean;
  springs: boolean;
}

/** What the kit would play after a save (the sidecar's rig.preview): only errors when the kit refuses the rig. */
export interface PreviewData {
  errors: string[];
  skeleton?: Skeleton;
  skin?: Skin;
  anim?: string;
  deep?: number;
  tiers?: string[];
  knobs?: Record<string, Knobs>;
  drawn?: Record<string, string[]>;
  shaders?: Record<string, Shader>;
}

export type Hit = { kind: "bone"; name: string } | { kind: "centre"; bone: string } | { kind: "edge"; bone: string };

const NAME = /^[a-z][a-z0-9_]*$/;
const REACH = 8;           // how near a click must be, in the window's pixels

const px = (v: number) => Math.round(v);

function editable(m: RigModel): void {
  if (m.locked) throw new Error(m.locked);
}

function bone(m: RigModel, name: string): RigBone {
  const b = m.bones.find((x) => x.name === name);
  if (!b) throw new Error(`There is no bone "${name}".`);
  return b;
}

/** "" when a new bone may have this name, else why not. */
export function nameProblem(m: RigModel, name: string): string {
  if (!name) return "A bone needs a name.";
  if (!NAME.test(name)) return `"${name}" can't be a bone's name: a to z, 0 to 9 and _, starting with a letter.`;
  if (m.bones.some((b) => b.name === name)) return `There is a bone "${name}" already.`;
  return "";
}

export function addBone(m: RigModel, name: string, parent: string, x: number, y: number): RigModel {
  editable(m);
  const why = nameProblem(m, name);
  if (why) throw new Error(why);
  bone(m, parent);
  return { ...m, bones: [...m.bones, { name, parent, px: px(x), py: px(y), used: [] }] };
}

/** Names a bone added since the rig was last saved (saved: the names in its files, which keep theirs: scene.json
 *  and scripts may name them). Its children and its reach circle follow. */
export function renameBone(m: RigModel, name: string, to: string, saved: string[]): RigModel {
  editable(m);
  bone(m, name);
  if (saved.includes(name)) throw new Error(`"${name}" is in the rig's files: its name stays (scene.json and scripts may name it).`);
  if (to === name) return m;
  const why = nameProblem(m, to);
  if (why) throw new Error(why);
  return renameInMotion({
    ...m,
    bones: m.bones.map((b) => ({ ...b, name: b.name === name ? to : b.name, parent: b.parent === name ? to : b.parent })),
    skin: m.skin.map((c) => (c.bone === name ? { ...c, bone: to } : c)),
  }, name, to);
}

/** A press becomes a drag only once the pointer has gone 3 of the window's pixels: a click selects, it doesn't move. */
export function dragStarted(dx: number, dy: number): boolean {
  return Math.hypot(dx, dy) >= 3;
}

/** Moves a bone's pivot; its children stay where they are on the picture. */
export function moveBone(m: RigModel, name: string, x: number, y: number): RigModel {
  editable(m);
  bone(m, name);
  return { ...m, bones: m.bones.map((b) => (b.name === name ? { ...b, px: px(x), py: px(y) } : b)) };
}

export function setParent(m: RigModel, name: string, parent: string): RigModel {
  editable(m);
  bone(m, name);
  bone(m, parent);
  for (let q: string | null = parent; q !== null; q = bone(m, q).parent) {
    if (q === name) throw new Error(`"${name}" can't be under "${parent}": that one is under it.`);
  }
  const was = turnOf(m, bone(m, name).parent), now = turnOf(m, parent);
  const movers = [name, ...under(m, name)].filter((n) => translated(m, n));
  if (Math.abs(was - now) > 1e-6 && movers.length) {
    throw new Error(`"${name}" can't go under "${parent}": ${moversText(movers)} in its turned frame (${was} degrees, not ${now}).`);
  }
  return { ...m, bones: m.bones.map((b) => (b.name === name ? { ...b, parent } : b)) };
}

/** Removes a bone that nothing uses; its children move to its parent, its reach circle goes. */
/** The selected bone, if the rig still has it (after an undo, a redo, another rig): else nothing selected. */
export function keptSelection(m: RigModel | null, selected: string | null): string | null {
  return m && selected && m.bones.some((b) => b.name === selected) ? selected : null;
}

export function removeBone(m: RigModel, name: string): RigModel {
  editable(m);
  const b = bone(m, name);
  if (b.parent === null) throw new Error(`"${name}" holds the rest: it can't go.`);
  const uses = [...b.used, ...movedBy(m, name).map((a) => `animation ${a}`).filter((u) => !b.used.includes(u))];
  if (uses.length) throw new Error(`"${name}" can't go: ${uses.join(", ")} name it.`);
  const movers = b.rotation ? under(m, name).filter((n) => translated(m, n)) : [];
  if (movers.length) {
    throw new Error(`"${name}" can't go: it has a rotation, and ${moversText(movers)} under it (` +
                    `${movers.length === 1 ? "its" : "their"} moves would turn).`);
  }
  return {
    ...m,
    bones: m.bones.filter((x) => x.name !== name).map((x) => (x.parent === name ? { ...x, parent: b.parent } : x)),
    skin: m.skin.filter((c) => c.bone !== name),
  };
}

/** Sets (or adds) a bone's reach circle, in whole pixels, its radius at least 1. */
export function setCircle(m: RigModel, name: string, c: { x: number; y: number; r: number; s: number | null }): RigModel {
  editable(m);
  bone(m, name);
  const next: Circle = { bone: name, x: px(c.x), y: px(c.y), r: Math.max(1, px(c.r)), s: c.s };
  return m.skin.some((x) => x.bone === name)
    ? { ...m, skin: m.skin.map((x) => (x.bone === name ? next : x)) }
    : { ...m, skin: [...m.skin, next] };
}

export function removeCircle(m: RigModel, name: string): RigModel {
  editable(m);
  return { ...m, skin: m.skin.filter((c) => c.bone !== name) };
}

/** What a click at (x, y) on the picture hits: a bone first, then a circle's centre, then its edge. */
export function hit(m: RigModel, x: number, y: number, scale: number): Hit | null {
  const reach = REACH / scale;
  const d = (ax: number, ay: number) => Math.hypot(ax - x, ay - y);
  let best: { d: number; h: Hit } | null = null;
  for (const b of m.bones) if (d(b.px, b.py) <= reach && (!best || d(b.px, b.py) < best.d)) best = { d: d(b.px, b.py), h: { kind: "bone", name: b.name } };
  if (best) return best.h;
  for (const c of m.skin) if (d(c.x, c.y) <= reach && (!best || d(c.x, c.y) < best.d)) best = { d: d(c.x, c.y), h: { kind: "centre", bone: c.bone } };
  if (best) return best.h;
  for (const c of m.skin) {
    const off = Math.abs(d(c.x, c.y) - c.r);
    if (off <= reach && (!best || off < best.d)) best = { d: off, h: { kind: "edge", bone: c.bone } };
  }
  return best?.h ?? null;
}

/** The picture fitted into a box, its aspect kept, centred. */
export function fit(w: number, h: number, boxW: number, boxH: number): { scale: number; dx: number; dy: number } {
  const scale = Math.min(boxW / w, boxH / h);
  return { scale, dx: (boxW - w * scale) / 2, dy: (boxH - h * scale) / 2 };
}

/** What the canvas says about its picture ("" when it's there and the skin's size). */
export function pictureNote(picture: Picture | null, hasGame: boolean, loaded: [number, number] | null,
                            size: [number, number]): string {
  if (!picture) return "This rig has no picture yet: choose one.";
  if ("game" in picture && !hasGame) {
    return `Choose the game in the toolbar to see the rig's picture (the game's ${picture.game}).`;
  }
  if (loaded && (loaded[0] !== size[0] || loaded[1] !== size[1])) {
    return `The picture is ${loaded[0]} x ${loaded[1]}, the skin says ${size[0]} x ${size[1]}: the bones may sit wrong.`;
  }
  return "";
}

/** How long an animation of a skeleton runs, as the kit reads it: its last key's time (0 for a still one). */
export function animLength(skeleton: Skeleton | undefined, anim: string): number {
  const tl = skeleton?.animations?.[anim]?.bones ?? {};
  let end = 0;
  for (const kinds of Object.values(tl)) {
    for (const keys of [kinds.translate, kinds.rotate]) for (const k of keys ?? []) end = Math.max(end, Number(k.time ?? 0));
  }
  return end;
}

/** What the Preview says instead of (or over) the playing rig: the kit's refusal, a still animation, or "". */
export function previewNote(preview: PreviewData, anim: string): string {
  if (preview.errors.length) return `The kit refuses this rig: ${preview.errors.join("; ")}`;
  if (animLength(preview.skeleton, anim) <= 0) return "This animation doesn't move (0 s): 0.9.12 makes motion.";
  return "";
}

/** Where the deepest moment (the hold's pose, t = deep) sits on the scrub bar, 0 to 1; null when nothing moves. */
export function deepMark(deep: number, length: number): number | null {
  if (!(length > 0)) return null;
  const m = deep % length;
  return (m < 0 ? m + length : m) / length;
}
