// The Rigs section's model: the bones' places on the picture (pixels, y down), the reach circles, the floor and the
// pinned edges, as the sidecar gives them (scmk_rig_project.py). Each edit gives a new model or throws plain words;
// the sidecar writes only what changed when it's saved.

import type { Skeleton, Skin } from "./kitrig";
import type { MaskRecipe } from "./masks";
import { movedBy, renameInMotion, type Motion } from "./motion";
import type { Shader } from "./skingl";
import { shares } from "./reach";
import { makeRoom } from "./rigcheck";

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

/** A dab (1.3 C): a soft circle a bone's painting became, [x, y, radius, strength] in the picture's pixels. */
export type Dab = [number, number, number, number];

export interface RigModel {
  size: [number, number];
  bones: RigBone[];
  skin: Circle[];
  dabs?: Record<string, Dab[]>;       // skin.json's "dabs" (1.3 C), by bone
  paint?: Record<string, string>;     // each painted bone's painting: its alpha, base64, a quarter of the picture's size
  painted?: string[];                 // the bones with a paint/<bone>.png when the rig opened (the sidecar's list)
  mapped?: string[];                  // 1.3 D: the bones maps.json maps (the window sets it from the paintings to save)
  maps_problem?: string;              // 1.3 D: why the kit would leave maps.json (a warning), "" when fine
  meshed?: boolean;                   // the mesh step: skin.json names mesh.json and it's there (from the sidecar)
  cuts?: Cuts | null;                 // stage 2: the painted parts cut out of the rig's picture (skin.json's "cuts")
  /** 1.4.5 part 2: the scene's layers placed in the drawing order: scene.json's layer index to the piece it's drawn
   *  after ("after"); a layer not in it is drawn among the pictures */
  sceneAfter?: Record<string, string>;
  root_floor: number | null;
  pin: Partial<Record<Side, number>>;
  locked: string | null;   // why this rig can only be looked at
  motion?: Motion;         // the animations (0.9.12): lengths, keys, generators
  masks?: { files: string[]; recipes: Record<string, MaskRecipe> };   // the rig folder's masks (0.9.13)
}

export type Picture = { game: string } | { file: string };

/** Stage 2: a cut bone's fill: the built-in one ({}), or a picture of the hole's box placed at "at". */
export interface CutEntry { fill?: string; at?: [number, number] }
/** skin.json's "cuts" as the model holds them (the picture is always the rig's own, written by the sidecar). */
/** skin.json's "cuts" in 1.4.5's form: every picture the rig bends is cut by these bones ({} each); prepared fills by
 *  picture (named as the scene names it, a game path or a file beside the skin), then by bone; pictures left uncut.
 *  (Part 2) `pieces`: the cut as named pieces in drawing order, fills then keyed by piece. */
export interface Cuts { bones?: Record<string, CutEntry>; fills?: Record<string, Record<string, CutEntry>>; skip?: string[]; pieces?: Piece[] }

/** 1.4.5 part 2: a piece's own drawing on one picture: its file (from the rig folder) and its box's corner. */
export interface ArtEntry { file: string; at: [number, number] }

/** 1.4.5 part 2: a named piece of the rig's cut: its bone (it bends with it), its shape file (a mask the picture's
 *  size; without one, its bone's painting), and its art per picture. */
export interface Piece { name: string; bone?: string; shape?: string; art?: Record<string, ArtEntry> }

/** 1.4.5 part 2: the model's pieces in drawing order: its pieces, or its cut bones as the pieces of their names in the
 *  skin's order. */
export function piecesOf(m: RigModel): Piece[] {
  if (m.cuts?.pieces) return m.cuts.pieces;
  const bones = m.cuts?.bones ?? {};
  return m.skin.map((c) => c.bone).filter((b) => Object.hasOwn(bones, b)).map((b) => ({ name: b, bone: b }));
}

// the model's cuts in the pieces form (a part 1 model's cut bones become the pieces of their names)
function withPieces(m: RigModel): Cuts {
  const { bones: _, ...rest } = m.cuts ?? {};
  return { ...rest, pieces: [...piecesOf(m)] };
}

/** 1.4.5 part 2: a piece set: in its place if the model has one of its name, else added at the top (drawn last). */
export function setPiece(m: RigModel, p: Piece): RigModel {
  const cuts = withPieces(m);
  const i = cuts.pieces!.findIndex((q) => q.name === p.name);
  const pieces = i < 0 ? [...cuts.pieces!, p] : cuts.pieces!.map((q, k) => (k === i ? p : q));
  return { ...m, cuts: { ...cuts, pieces } };
}

/** 1.4.5 part 2: a piece taken out, its fills and art entries with it (their files stay until saved). */
export function removePiece(m: RigModel, name: string): RigModel {
  const cuts = withPieces(m);
  const fills = cuts.fills ? Object.fromEntries(Object.entries(cuts.fills).flatMap(([p, f]) => {
    const { [name]: _, ...rest } = f;
    return Object.keys(rest).length ? [[p, rest]] : [];
  })) : undefined;
  const { fills: _f, ...without } = cuts;
  // a scene layer placed after it goes back among the pictures (scene.json never names a piece the rig hasn't)
  const after = m.sceneAfter ? Object.fromEntries(Object.entries(m.sceneAfter).filter(([, p]) => p !== name)) : undefined;
  return { ...m, cuts: { ...without, pieces: cuts.pieces!.filter((p) => p.name !== name),
                         ...(fills && Object.keys(fills).length ? { fills } : {}) },
           ...(after ? { sceneAfter: after } : {}) };
}

/** 1.4.5 part 2: a piece moved `by` places in the drawing order (up: later, drawn over more), as far as it goes. */
export function movePiece(m: RigModel, name: string, by: number): RigModel {
  const cuts = withPieces(m);
  const pieces = [...cuts.pieces!];
  const i = pieces.findIndex((p) => p.name === name);
  if (i < 0) return m;
  const [p] = pieces.splice(i, 1);
  pieces.splice(Math.min(Math.max(i + by, 0), pieces.length), 0, p);
  return { ...m, cuts: { ...cuts, pieces } };
}

/** 1.4.5 part 2: a piece's shape file (from the rig folder). */
export function shapePath(name: string): string {
  return `piece/${name}.png`;
}

/** 1.4.5 part 2: the file a piece's art on `picture` is written to (from the rig folder): its own art file when it has
 *  one in a picture's folder under art/, else art/<picture>/<piece>.png, unless another piece's art names that, then a
 *  free one. */
export function artPath(m: RigModel, picture: string, piece: string): string {
  const pieces = piecesOf(m);
  const own = pieces.find((p) => p.name === piece)?.art?.[picture]?.file;
  if (own && /^art\/[a-z][a-z0-9_]*\/[a-z][a-z0-9_]*\.png$/.test(own)) return own;
  const pictures = [...new Set([...pieces.flatMap((p) => Object.keys(p.art ?? {})), ...Object.keys(m.cuts?.fills ?? {}), picture])];
  const key = pictureKey(picture, pictures);
  const taken = new Set(pieces.flatMap((p) => Object.entries(p.art ?? {})
    .filter(([pic]) => !(p.name === piece && pic === picture)).map(([, a]) => a.file)));
  for (let i = 1; ; i++) {
    const f = i === 1 ? `art/${key}/${piece}.png` : `art/${key}/${piece}_${i}.png`;
    if (!taken.has(f)) return f;
  }
}

/** A quality tier's knobs the preview follows, as the kit's table has them. */
export interface Knobs {
  grid: [number, number];
  max_bones: number;
  rate: number;
  samples: number | null;
  smooth_keys: boolean;
  springs: boolean;
  paint_maps?: boolean;               // 1.3 D: painted bones drawn by their painting (maps.json) at this tier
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
  /** stage 2: a cut picture's base, the skin without the cut bones: which bones, and each tier's drawn bones, shader
   *  layout and mapped bones; null for a rig without cuts */
  cut?: { leave_out: string[]; drawn: Record<string, string[]>; layouts: Record<string, string>; mapped: Record<string, string[]> } | null;
  shaders?: Record<string, Shader>;
  layouts?: Record<string, string>;   // each tier's shader key (1.3 C): "n", or "n:c0,c1,..." with dabs; "|m i,j" (1.3 D)
  mapped?: Record<string, string[]>;  // each tier's bones drawn by their painting (1.3 D), in drawn order
  /** 1.4.5 part 2: each tier's shader key for a bound piece's part reading its weights at its spread points (the
   *  whole skin, "|w"); null for a rig not in the pieces form */
  spread?: Record<string, string> | null;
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
    ...byBone(m, (k) => (k === name ? to : k)),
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

/** The box of a picture's pixels that show (alpha over 8), from its RGBA bytes, sampling every `step` pixels and
 *  widened by a step so it holds them all; null when nothing shows. A new rig starts on it (1.3). */
export function visibleBox(rgba: Uint8ClampedArray, w: number, h: number, step = 4): [number, number, number, number] | null {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (let y = 0; y < h; y += step) {
    for (let x = 0; x < w; x += step) {
      if (rgba[(y * w + x) * 4 + 3] > 8) {
        if (x < x0) x0 = x;
        if (x > x1) x1 = x;
        if (y < y0) y0 = y;
        if (y > y1) y1 = y;
      }
    }
  }
  if (x1 < 0) return null;
  return [Math.max(0, x0 - step + 1), Math.max(0, y0 - step + 1), Math.min(w, x1 + step - 1), Math.min(h, y1 + step - 1)];
}

// ---- placing a bone by a drag from the joint to the tip (1.3) -------------------------------------------------
const CLICK = 8;          // a press and release closer than this (px) is a click
const CLICK_R = 40;       // a clicked bone's circle (px)
const MIN_R = 20;         // a dragged bone's smallest circle (px)

type Point = [number, number];

function inside(m: RigModel, [x, y]: Point): Point {
  return [Math.min(m.size[0], Math.max(0, x)), Math.min(m.size[1], Math.max(0, y))];
}

// the pivot at the press, the circle halfway along with half the length as its radius (a click: 40 px at the press)
function placed(m: RigModel, from: Point, to: Point): { pivot: Point; circle: { x: number; y: number; r: number } } {
  const a = inside(m, from), b = inside(m, to);
  const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
  if (len < CLICK) return { pivot: a, circle: { x: a[0], y: a[1], r: CLICK_R } };
  return { pivot: a, circle: { x: (a[0] + b[0]) / 2, y: (a[1] + b[1]) / 2, r: Math.max(MIN_R, len / 2) } };
}

// the circles Make room shrank, by bone
function shrunk(before: RigModel, after: RigModel): string[] {
  return after.skin.filter((c) => before.skin.find((o) => o.bone === c.bone && o.r !== c.r)).map((c) => c.bone);
}

/** A new bone dragged from its joint (`from`) to the tip of its part (`to`): its pivot at the joint, its circle along
 *  the part, its parent the bone that owns the most at the joint, and room made for it (one model: one undo step). */
export function addBoneDragged(m: RigModel, name: string, from: Point, to: Point):
    { model: RigModel; madeRoom: string[]; clicked: boolean } {
  editable(m);
  const why = nameProblem(m, name);
  if (why) throw new Error(why);
  const { pivot, circle } = placed(m, from, to);
  const sh = m.skin.length ? shares(m, m.skin.map((c) => c.bone), pivot[0], pivot[1]) : {};
  const parent = Object.entries(sh).sort((x, y) => y[1] - x[1])[0]?.[0] ?? m.bones[0].name;
  let next = addBone(m, name, parent, pivot[0], pivot[1]);
  next = setCircle(next, name, { ...circle, s: null });
  const roomy = makeRoom(next, [name]);
  return { model: roomy, madeRoom: shrunk(next, roomy), clicked: Math.hypot(to[0] - from[0], to[1] - from[1]) < CLICK };
}

/** What an Add press does on release: a click on a bone picks it; anything else (a drag, even from a bone) adds. */
export function addGesture(from: Point, to: Point, hitBone: string | null): "select" | "add" {
  return hitBone && Math.hypot(to[0] - from[0], to[1] - from[1]) < CLICK ? "select" : "add";
}

/** What an Add drag does when the pointer goes: as addGesture on release; a cancelled pointer (the system took it)
 *  does nothing. */
export function addEnded(from: Point, to: Point, hitBone: string | null, cancelled: boolean): "select" | "add" | "none" {
  return cancelled ? "none" : addGesture(from, to, hitBone);
}

/** The rig's floor from its field ("" for none). */
export function setFloor(m: RigModel, raw: string): RigModel {
  editable(m);
  return { ...m, root_floor: raw === "" ? null : Number(raw) };
}

/** A pinned edge from its field, whole px ("" or 0 and below: not pinned). */
export function setPin(m: RigModel, side: Side, raw: string): RigModel {
  editable(m);
  const pin = { ...m.pin };
  if (raw === "" || Number(raw) <= 0) delete pin[side];
  else pin[side] = Math.round(Number(raw));
  return { ...m, pin };
}

/** The bone being placed again, while that still makes sense: the Add tool on and the bone in this rig. */
export function stillPlacing(m: RigModel | null, placing: string | null, tool: string): string | null {
  return m && placing && tool === "add" && m.bones.some((b) => b.name === placing) ? placing : null;
}

/** An existing bone placed again by the same drag: its pivot and circle reset, its parent kept, room made. */
export function placeAgain(m: RigModel, name: string, from: Point, to: Point): { model: RigModel; madeRoom: string[] } {
  editable(m);
  bone(m, name);
  const { pivot, circle } = placed(m, from, to);
  const old = m.skin.find((c) => c.bone === name);
  let next: RigModel = { ...m, bones: m.bones.map((b) => (b.name === name ? { ...b, px: px(pivot[0]), py: px(pivot[1]) } : b)) };
  next = setCircle(next, name, { ...circle, s: old?.s ?? null });
  const roomy = makeRoom(next, [name]);
  return { model: roomy, madeRoom: shrunk(next, roomy) };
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
    ...byBone(m, (k) => (k === name ? null : k)),
  };
}

// a bone's dabs, painting and cut renamed (or dropped: null) with it; nothing when the model has none of them
function byBone(m: RigModel, to: (k: string) => string | null): Pick<RigModel, "dabs" | "paint" | "cuts" | "sceneAfter"> {
  const move = <T>(o: Record<string, T>, by = to) =>
    Object.fromEntries(Object.entries(o).flatMap(([k, v]) => { const n = by(k); return n === null ? [] : [[n, v]]; }));
  let cuts: Cuts | null = null;
  let sceneAfter: Record<string, string> | undefined;
  if (m.cuts?.pieces) {
    // (1.4.5 part 2) a piece follows its bone; one named after it is renamed with it (when the name is free), its
    // fills with it; a bone gone takes its pieces and their fills
    const pieces = m.cuts.pieces;
    const names: Record<string, string | null> = {};
    for (const p of pieces) {
      if (!p.bone) names[p.name] = p.name;
      else if (to(p.bone) === null) names[p.name] = null;
      else {
        const nb = to(p.bone)!;
        names[p.name] = p.name === p.bone && nb !== p.bone && !pieces.some((q) => q.name === nb) ? nb : p.name;
      }
    }
    const byName = (k: string) => (Object.hasOwn(names, k) ? names[k] : k);
    // the scene's places follow their piece: renamed with it, gone with it
    if (m.sceneAfter) {
      sceneAfter = Object.fromEntries(Object.entries(m.sceneAfter).flatMap(([i, p]) => {
        const n = byName(p);
        return n === null ? [] : [[i, n]];
      }));
    }
    cuts = { ...m.cuts,
             pieces: pieces.filter((p) => names[p.name] !== null).map((p) => ({ ...p, name: names[p.name]!,
                                                                               ...(p.bone ? { bone: to(p.bone)! } : {}) })),
             ...(m.cuts.fills ? { fills: Object.fromEntries(Object.entries(m.cuts.fills).map(([p, f]) => [p, move(f, byName)])) } : {}) };
  } else if (m.cuts) {
    cuts = { ...m.cuts, bones: move(m.cuts.bones ?? {}),
             ...(m.cuts.fills ? { fills: Object.fromEntries(Object.entries(m.cuts.fills).map(([p, f]) => [p, move(f)])) } : {}) };
  }
  return { ...(m.dabs ? { dabs: move(m.dabs) } : {}), ...(m.paint ? { paint: move(m.paint) } : {}), ...(cuts ? { cuts } : {}),
           ...(sceneAfter ? { sceneAfter } : {}) };
}

/** 1.4.5: a picture's folder name under fill/: its file's name without the extension, a to z, 0 to 9 and _ (a letter
 *  first); when another picture in `all` has the same, its folder's name in front. */
export function pictureKey(picture: string, all: string[]): string {
  const safe = (s: string) => {
    const t = s.toLowerCase().replace(/[^a-z0-9_]/g, "_");
    return /^[a-z]/.test(t) ? t : `p_${t}`;
  };
  const parts = picture.replace(/\\/g, "/").split("/");
  // (1.4.5 part 2) "art" and "piece" are folders of their own beside the skin: a picture so named gets p_ in front
  const stem = (p: string) => { const k = safe(p.replace(/\\/g, "/").split("/").pop()!.replace(/\.[^.]*$/, ""));
                                return k === "art" || k === "piece" ? `p_${k}` : k; };
  const key = stem(picture);
  const clash = all.some((o) => o !== picture && stem(o) === key);
  return clash && parts.length > 1 ? `${safe(parts[parts.length - 2])}_${key}` : key;
}

/** 1.4.5: the file a new fill for `bone` on `picture` is written to (from the rig folder): its own fill file when it
 *  has one in a picture's folder under fill/ (a renamed bone keeps its file), else fill/<picture>/<bone>.png, unless
 *  another fill names that, then a free one. */
export function fillPath(m: RigModel, picture: string, bone: string): string {
  const fills = m.cuts?.fills ?? {};
  const own = fills[picture]?.[bone]?.fill;
  if (own && /^fill\/[a-z][a-z0-9_]*\/[a-z][a-z0-9_]*\.png$/.test(own)) return own;
  const key = pictureKey(picture, [...Object.keys(fills), picture]);
  const taken = new Set(Object.entries(fills).flatMap(([p, f]) =>
    Object.entries(f).filter(([b]) => !(p === picture && b === bone)).map(([, e]) => e.fill)));
  for (let i = 1; ; i++) {
    const p = i === 1 ? `fill/${key}/${bone}.png` : `fill/${key}/${bone}_${i}.png`;
    if (!taken.has(p)) return p;
  }
}

/** 1.4.5: a bone's cut on one picture: null when the bone isn't cut, {} for the built-in fill, else its fill. (Part 2)
 *  In the pieces form: the piece named after the bone. */
export function cutEntry(m: RigModel, picture: string, bone: string): CutEntry | null {
  if (m.cuts?.pieces ? !m.cuts.pieces.some((p) => p.name === bone) : !Object.hasOwn(m.cuts?.bones ?? {}, bone)) return null;
  return m.cuts?.fills?.[picture]?.[bone] ?? {};
}

/** 1.4.5: one bone's cut set on the model as it is, everything else kept: null, not cut at all (its fills go too); {},
 *  cut, with the built-in fill on `picture`; a fill, cut, with that fill on `picture`. */
export function setCutEntry(m: RigModel, picture: string, bone: string, entry: CutEntry | null): RigModel {
  if (m.cuts?.pieces) {
    // (1.4.5 part 2) the piece named after the bone: made (at the top) when it's cut, gone when it isn't
    if (!entry) return removePiece(m, bone);
    const had = m.cuts.pieces.find((p) => p.name === bone);
    const out = had ? m : setPiece(m, { name: bone, bone });
    const fills = Object.fromEntries(Object.entries(out.cuts?.fills ?? {}).map(([p, f]) => [p, { ...f }]));
    if (entry.fill) fills[picture] = { ...(fills[picture] ?? {}), [bone]: entry };
    else if (fills[picture]) delete fills[picture][bone];
    return { ...out, cuts: { ...out.cuts, ...(Object.keys(fills).length ? { fills } : {}) } };
  }
  const bones = { ...(m.cuts?.bones ?? {}) };
  let fills = m.cuts?.fills ? Object.fromEntries(Object.entries(m.cuts.fills).map(([p, f]) => [p, { ...f }])) : undefined;
  if (entry) bones[bone] = {};
  else delete bones[bone];
  if (!entry) {
    for (const f of Object.values(fills ?? {})) delete f[bone];
  } else if (entry.fill) {
    fills = { ...(fills ?? {}), [picture]: { ...(fills?.[picture] ?? {}), [bone]: entry } };
  } else if (fills?.[picture]) {
    delete fills[picture][bone];
  }
  return { ...m, cuts: { ...m.cuts, bones, ...(fills ? { fills } : {}) } };
}

/** 1.4.5: `picture` left uncut (on), or cut again (off). */
export function setSkip(m: RigModel, picture: string, on: boolean): RigModel {
  const skip = (m.cuts?.skip ?? []).filter((p) => p !== picture);
  if (on) skip.push(picture);
  return { ...m, cuts: { ...(m.cuts ?? { bones: {} }), skip } };
}

/** Stage 2: the cuts a save writes: a bone with a reach circle (not the first: it holds the rest) and a painting (the
 *  model's, or the rig's files' while its paintings aren't read yet), in the skin's order; undefined when none is left
 *  (skin.json then has no "cuts"). */
export function cutsToSave(m: RigModel): Cuts | undefined {
  const bones = m.cuts?.bones ?? {};
  const painted = (b: string) => (m.paint ? !!m.paint[b] : (m.painted ?? []).includes(b));
  if (m.cuts?.pieces) {
    // (1.4.5 part 2) the pieces form, in drawing order: a piece the kit would leave out isn't written (a bone without
    // a circle or painting, the first bone, neither a bone nor a shape), nor its fills
    const circles = m.skin.slice(1).map((c) => c.bone);
    const kept = m.cuts.pieces.filter((p) => (p.bone ? circles.includes(p.bone) && painted(p.bone) : !!p.shape))
      .map((p) => ({ name: p.name, ...(p.bone ? { bone: p.bone } : {}), ...(p.shape ? { shape: p.shape } : {}),
                     ...(p.art && Object.keys(p.art).length ? { art: p.art } : {}) }));
    if (!kept.length) return undefined;
    const names = kept.map((p) => p.name);
    const fills = Object.fromEntries(Object.entries(m.cuts.fills ?? {}).flatMap(([p, f]) => {
      const own = names.filter((n) => f[n]?.fill).map((n) => [n, f[n]] as const);
      return own.length ? [[p, Object.fromEntries(own)]] : [];
    }));
    const skip = m.cuts.skip ?? [];
    return { pieces: kept, ...(Object.keys(fills).length ? { fills } : {}), ...(skip.length ? { skip: [...skip] } : {}) };
  }
  const kept = m.skin.slice(1).map((c) => c.bone).filter((b) => Object.hasOwn(bones, b) && painted(b));
  if (!kept.length) return undefined;
  const fills = Object.fromEntries(Object.entries(m.cuts?.fills ?? {}).flatMap(([p, f]) => {
    const own = kept.filter((b) => f[b]?.fill).map((b) => [b, f[b]] as const);
    return own.length ? [[p, Object.fromEntries(own)]] : [];
  }));
  const skip = m.cuts?.skip ?? [];
  return { bones: Object.fromEntries(kept.map((b) => [b, {}])), ...(Object.keys(fills).length ? { fills } : {}),
           ...(skip.length ? { skip: [...skip] } : {}) };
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
  return { ...m, skin: m.skin.filter((c) => c.bone !== name), ...byBone(m, (k) => (k === name ? null : k)) };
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
