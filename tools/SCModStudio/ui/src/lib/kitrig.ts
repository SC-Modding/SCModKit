// The kit's rig maths for the Rigs section's Preview: SC Mod Kit's SCMKRig (scmk_67_rig.rpy) ported line for line,
// so the window poses a rig as the game does. The sidecar's rig.preview has the kit itself read the rig first (its
// refusals, the deepest moment, each tier's drawn bones), so nothing is checked again here. The numbers are pinned by
// fixtures/kitrig.json, which the kit's own maths wrote (sidecar/kitrig_fixture.py): keep the order of operations.
import type { MeshFile, TierMesh } from "./mesh";

export type Affine = [number, number, number, number, number, number];   // (a, b, c, d, tx, ty): x' = a x + b y + tx
export type Pose = Record<string, Affine>;

interface Key { time?: number; x?: number; y?: number; value?: number; angle?: number; curve?: string }
interface Kinds { translate?: Key[]; rotate?: Key[] }
type Timeline = Record<string, Kinds>;
export interface Skeleton {
  bones: { name: string; parent?: string | null; x?: number; y?: number; rotation?: number }[];
  animations: Record<string, { bones?: Timeline }>;
}
export interface Skin {
  size: number[];
  skin: Record<string, number[]>;
  root_floor?: number;
  pin?: Partial<Record<"left" | "right" | "top" | "bottom", number>>;
  springs?: Record<string, { follow: string; k: number; c: number; scale: number[]; lag?: number }>;
  dabs?: Record<string, number[][]>;
}

/** The skin shader's key for these drawn bones (the sidecar's preview_rig): "n", or "n:c0,c1,..." when they have dabs. */
export function layoutKey(drawn: string[], dabs: Record<string, number[][]>): string {
  const counts = drawn.map((b) => (Object.hasOwn(dabs, b) ? dabs[b].length : 0));
  return counts.some((c) => c > 0) ? `${counts.length}:${counts.join(",")}` : String(counts.length);
}
type Spring = [string, number, number, [number, number], number];    // (follow, k, c, scale, lag)
interface SpringState { now: number; t: number; S: Record<string, number>; V: Record<string, number>; X: Record<string, number> }
type Table = Record<string, [[number, number][] | null, number[] | null]>;

// a key of an object read from JSON, its own only: a bone or animation named "constructor" is not Object's
function own<T>(o: Record<string, T>, k: string): T | undefined {
  return Object.hasOwn(o, k) ? o[k] : undefined;
}

// Python's float % (the sign of the divisor), exactly: fmod, then the divisor added only when the signs differ
export function pymod(a: number, b: number): number {
  const m = a % b;
  return m !== 0 && (m < 0) !== (b < 0) ? m + b : m;
}

export function mul(A: Affine, B: Affine): Affine {
  const [a, b, c, d, tx, ty] = A;
  const [e, f, g, h, ux, uy] = B;
  return [a * e + b * g, a * f + b * h, c * e + d * g, c * f + d * h, a * ux + b * uy + tx, c * ux + d * uy + ty];
}

export function inv(A: Affine): Affine {
  const [a, b, c, d, tx, ty] = A;
  const det = a * d - b * c;
  return [d / det, -b / det, -c / det, a / det, (b * ty - d * tx) / det, (c * tx - a * ty) / det];
}

function local(x: number, y: number, deg: number): Affine {
  // Spine's bone: move to (x, y), turn counter-clockwise (y up)
  const r = deg * (Math.PI / 180);
  const c = Math.cos(r), s = Math.sin(r);
  return [c, -s, s, c, x, y];
}

export function apply(m: Affine, x: number, y: number): [number, number] {
  const [a, b, c, d, tx, ty] = m;
  return [a * x + b * y + tx, c * x + d * y + ty];
}

function val(k: Key, f: string): number {
  let v = (k as Record<string, unknown>)[f] as number | undefined | null;
  if ((v === undefined || v === null) && f === "value") v = k.angle;   // Spine 3's name for it
  return Number(v || 0);
}

const time = (k: Key) => k.time ?? 0;

/** The keys' value at t: straight between two keys, or (smooth) on a Catmull-Rom curve through them; a stepped key
 *  holds until the next. */
export function sample(keys: Key[], t: number, fields: string[], smooth = false): number[] {
  if (t <= time(keys[0])) return fields.map((f) => val(keys[0], f));
  for (let j = 0; j < keys.length - 1; j++) {
    const a = keys[j], b = keys[j + 1];
    const ta = time(a), tb = time(b);
    if (ta <= t && t < tb) {
      if (a.curve === "stepped") return fields.map((f) => val(a, f));
      const u = (t - ta) / (tb - ta);
      if (!smooth) return fields.map((f) => val(a, f) + (val(b, f) - val(a, f)) * u);
      // a loop (the last key the same as the first) wraps round its seam: no kink where it starts again
      const loop = keys.length > 2 && fields.every((f) => val(keys[0], f) === val(keys[keys.length - 1], f));
      let k0: Key, k3: Key;
      if (loop) {
        k0 = j > 0 ? keys[j - 1] : keys[keys.length - 2];
        k3 = j + 2 < keys.length ? keys[j + 2] : keys[1];
      } else {
        k0 = keys[Math.max(j - 1, 0)];
        k3 = keys[Math.min(j + 2, keys.length - 1)];
      }
      return fields.map((f) => {
        const p0 = val(k0, f), p1 = val(a, f), p2 = val(b, f), p3 = val(k3, f);
        return 0.5 * (2 * p1 + (p2 - p0) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u +
                      (3 * p1 - p0 - 3 * p2 + p3) * u * u * u);
      });
    }
  }
  return fields.map((f) => val(keys[keys.length - 1], f));
}

/** GLSL's smoothstep(0, width, d). */
function smoothEdge(width: number, d: number): number {
  if (width <= 0) return 1.0;
  const t = Math.min(Math.max(d / width, 0.0), 1.0);
  return t * t * (3.0 - 2.0 * t);
}

export class KitRig {
  size: [number, number];
  bones: string[] = [];
  parent: Record<string, string | null> = {};
  anims: Record<string, Timeline> = {};
  durations: Record<string, number> = {};
  anim: string;
  circle: Record<string, [number, number, number]> = {};     // each skin bone's (cx, cy, radius); its order is the
  strength: Record<string, number> = {};                     // drawn list's (JSON keys that look like numbers move)
  dabs: Record<string, [number, number, number, number][]> = {};   // 1.3 C: added to their bone's pull
  maps: Record<string, Record<string, Uint8Array>> = {};           // 1.3 D: by grid ("65x37"), each bone's bytes
  floor: number;
  pin: [number, number, number, number];
  springs: Record<string, Spring> = {};
  private C: Affine;
  private setup: Record<string, [number, number, number]> = {};
  private post: Record<string, Affine> = {};
  private setupWorld: Record<string, Affine>;
  private springState: Record<string, SpringState> = {};
  private tables = new Map<string, Table>();
  private last: [string | null, Pose | null] = [null, null];

  constructor(skeleton: Skeleton, skin: Skin, readonly springTime: () => number = () => performance.now() / 1000) {
    this.size = [Math.round(Number(skin.size[0])), Math.round(Number(skin.size[1]))];
    const [w, h] = this.size;
    // Spine (origin at the picture's centre, y up) to the picture (y down) and back
    this.C = [1.0, 0.0, 0.0, -1.0, w / 2.0, h / 2.0];
    const Ci = inv(this.C);
    const world: Record<string, Affine> = {};
    for (const b of skeleton.bones) {
      const n = b.name, p = b.parent ?? null;
      const x = Number(b.x ?? 0), y = Number(b.y ?? 0), rot = Number(b.rotation ?? 0);
      this.bones.push(n);
      this.parent[n] = p;
      this.setup[n] = [x, y, rot];
      const l = local(x, y, rot);
      world[n] = p ? mul(world[p], l) : l;
      this.post[n] = mul(inv(world[n]), Ci);
    }
    for (const [name, a] of Object.entries(skeleton.animations)) {
      const tl = a.bones ?? {};
      let end = 0.0;
      for (const kinds of Object.values(tl)) {
        for (const kind of ["translate", "rotate"] as const) {
          const keys = kinds[kind];
          if (!keys) continue;
          end = Math.max(end, Math.max(...keys.map((k) => Number(k.time ?? 0))));
        }
      }
      this.anims[name] = tl;
      this.durations[name] = end;
    }
    this.anim = Object.keys(skeleton.animations)[0];
    for (const [bone, v] of Object.entries(skin.skin)) {
      this.circle[bone] = [Number(v[0]), Number(v[1]), Number(v[2])];
      this.strength[bone] = v.length === 4 ? Number(v[3]) : 1.0;
    }
    for (const [bone, ds] of Object.entries(skin.dabs ?? {})) {
      if (ds.length) this.dabs[bone] = ds.map((d) => [Number(d[0]), Number(d[1]), Number(d[2]), Number(d[3])]);
    }
    this.floor = Number(skin.root_floor ?? 0.02);
    const pin = skin.pin ?? {};
    this.pin = [Number(pin.left ?? 0), Number(pin.right ?? 0), Number(pin.top ?? 0), Number(pin.bottom ?? 0)];
    for (const [bone, sp] of Object.entries(skin.springs ?? {})) {
      this.springs[bone] = [sp.follow, Number(sp.k), Number(sp.c), [Number(sp.scale[0]), Number(sp.scale[1])], Number(sp.lag ?? 0)];
    }
    this.setupWorld = world;
  }

  private table(anim: string, samples: number, smooth: boolean): Table {
    // each moving bone's keys sampled at samples + 1 even steps over the stroke (made once, when first asked for)
    const key = `${anim}\u0000${samples}\u0000${smooth}`;
    let table = this.tables.get(key);
    if (!table) {
      const tl = this.anims[anim], end = this.durations[anim];
      const times = Array.from({ length: samples + 1 }, (_, i) => (i * end) / samples);
      table = {};
      for (const n of this.bones) {
        const kinds = own(tl, n) ?? {};
        const tr = kinds.translate?.length ? times.map((t) => sample(kinds.translate!, t, ["x", "y"], smooth) as [number, number]) : null;
        const ro = kinds.rotate?.length ? times.map((t) => sample(kinds.rotate!, t, ["value"], smooth)[0]) : null;
        if (tr || ro) table[n] = [tr, ro];
      }
      this.tables.set(key, table);
    }
    return table;
  }

  private locals(t: number, anim: string, amount: number, samples: number | null, smooth: boolean): Record<string, [number, number, number]> {
    // each bone's (x, y, degrees) at t (already within the stroke), from the keys or the tables
    const tl = this.anims[anim], end = this.durations[anim];
    let table: Table | null = null;
    let i = 0, w = 0;
    if (samples && end > 0) {
      table = this.table(anim, samples, smooth);
      const f = (t / end) * samples;
      i = Math.min(Math.trunc(f), samples - 1);
      w = f - i;
    }
    const out: Record<string, [number, number, number]> = {};
    for (const n of this.bones) {
      let [x, y, rot] = this.setup[n];
      if (table !== null) {
        const [tr, ro] = own(table, n) ?? [null, null];
        if (tr) {
          const [ax, ay] = tr[i], [bx, by] = tr[i + 1];
          x = x + (ax + (bx - ax) * w) * amount;
          y = y + (ay + (by - ay) * w) * amount;
        }
        if (ro) rot += (ro[i] + (ro[i + 1] - ro[i]) * w) * amount;
      } else {
        const kinds = own(tl, n) ?? {};
        if (kinds.translate?.length) {
          const [dx, dy] = sample(kinds.translate, t, ["x", "y"], smooth);
          x = x + dx * amount;
          y = y + dy * amount;
        }
        if (kinds.rotate?.length) rot += sample(kinds.rotate, t, ["value"], smooth)[0] * amount;
      }
      out[n] = [x, y, rot];
    }
    return out;
  }

  private worlds(locs: Record<string, [number, number, number]>): Record<string, Affine> {
    const world: Record<string, Affine> = {};
    for (const n of this.bones) {
      const l = local(...locs[n]);
      const p = this.parent[n];
      world[n] = p ? mul(world[p], l) : l;
    }
    return world;
  }

  private followX(bone: string, world: Record<string, Affine>): number {
    // how far a bone has moved sideways from where it's set up, against the skeleton's first bone
    const root = this.bones[0];
    return (world[bone][4] - world[root][4]) - (this.setupWorld[bone][4] - this.setupWorld[root][4]);
  }

  private springOffsets(t: number, anim: string, amount: number, samples: number | null, smooth: boolean,
                        locs: Record<string, [number, number, number]>): Record<string, [number, number]> {
    // Extreme's live secondary motion, as the kit steps it (see scmk_67_rig.rpy _spring_offsets)
    const end = this.durations[anim];
    const targets: Record<string, number> = {}, here: Record<string, number> = {};
    const worlds = new Map<number, Record<string, Affine>>([[0.0, this.worlds(locs)]]);
    for (const [bone, [follow, , , , lag]] of Object.entries(this.springs)) {
      if (!worlds.has(lag)) worlds.set(lag, this.worlds(this.locals(pymod(t - lag, end), anim, amount, samples, smooth)));
      targets[bone] = this.followX(follow, worlds.get(lag)!);
      here[bone] = this.followX(follow, worlds.get(0.0)!);
    }
    const now = this.springTime();
    let st = own(this.springState, anim);
    let jumped = false;
    if (st !== undefined) {
      let moved = pymod(t - st.t, end);
      moved = Math.min(moved, end - moved);
      jumped = moved > Math.max(end / 4.0, 6.0 * 2.0 * Math.max(0.0, now - st.now));
    }
    if (st === undefined || jumped || !(0 <= now - st.now && now - st.now <= end / 2.0)) {
      st = this.springState[anim] = { now, t, S: {}, V: {}, X: { ...targets } };
      const tl = this.anims[anim];
      for (const [bone, [, , , scale]] of Object.entries(this.springs)) {
        const keys = own(tl, bone)?.translate;
        const baked = keys && keys.length ? sample(keys, t, ["x"], smooth)[0] * amount : 0.0;
        st.S[bone] = here[bone] + (scale[0] ? baked / scale[0] : 0.0);
        st.V[bone] = 0.0;
      }
    } else {
      const dt = now - st.now;
      if (dt > 0) {
        const steps = Math.max(1, Math.trunc(Math.ceil(dt / (end / 240.0))));
        const h = dt / steps;
        for (const [bone, [, k, c]] of Object.entries(this.springs)) {
          const x0 = st.X[bone], x1 = targets[bone];
          let s = st.S[bone], v = st.V[bone];
          for (let j = 1; j <= steps; j++) {
            v += (k * (x0 + ((x1 - x0) * j) / steps - s) - c * v) * h;
            s += v * h;
          }
          st.S[bone] = s;
          st.V[bone] = v;
        }
      }
      st.now = now;
      st.t = t;
      st.X = { ...targets };
    }
    const out: Record<string, [number, number]> = {};
    for (const [bone, [, , , scale]] of Object.entries(this.springs)) {
      const d = st.S[bone] - here[bone];
      out[bone] = [scale[0] * d, scale[1] * d];
    }
    return out;
  }

  /** Each bone's skin matrix at t seconds into anim, looping, the moves times amount. samples: from tables of that
   *  many samples a stroke (null: the keys themselves). smooth, springs: as the tier says (the caller passes them).
   *  The last pose is kept: asking again for the same moment costs nothing (don't change what it gives). */
  pose(t: number, anim: string | null = null, amount = 1.0, samples: number | null = 240, smooth = false, springs = false): Pose {
    anim = anim || this.anim;
    if (!Object.hasOwn(this.anims, anim)) throw new Error(`the rig has no animation ${anim}`);
    const end = this.durations[anim];
    t = end > 0 ? pymod(t, end) : 0.0;
    springs = springs && Object.keys(this.springs).length > 0 && end > 0;
    const key = JSON.stringify([anim, Math.round(t * 1e4) / 1e4, amount, samples, smooth, springs]);
    if (this.last[0] === key) return this.last[1]!;
    const locs = this.locals(t, anim, amount, samples, smooth);
    if (springs) {
      for (const [bone, [dx, dy]] of Object.entries(this.springOffsets(t, anim, amount, samples, smooth, locs))) {
        const [x, y] = this.setup[bone];
        locs[bone] = [x + dx, y + dy, locs[bone][2]];
      }
    }
    const world = this.worlds(locs);
    const out: Pose = {};
    for (const n of this.bones) out[n] = mul(this.C, mul(world[n], this.post[n]));
    this.last = [key, out];
    return out;
  }

  /** The rig as drawn with one part posed (step 1.3 B: posing by dragging, and its ghosts): every bone at its set-up,
   *  `bone` turned `turn` degrees clockwise on the picture about its pivot and slid (dx, dy) px right and down in its
   *  parent's frame, converted as the bake converts the Studio's units (a turn clockwise is the file's -turn, down is
   *  the file's -y); `bone` null: the drawing itself. The turn and slide times amount (the Force), as pose() plays
   *  the moves. */
  posed(bone: string | null, turn: number, dx: number, dy: number, amount = 1.0): Pose {
    const locs: Record<string, [number, number, number]> = {};
    for (const n of this.bones) locs[n] = [...this.setup[n]] as [number, number, number];
    if (bone !== null && Object.hasOwn(locs, bone)) {
      const [x, y, rot] = locs[bone];
      locs[bone] = [x + dx * amount, y - dy * amount, rot - turn * amount];
    }
    const world = this.worlds(locs);
    const out: Pose = {};
    for (const n of this.bones) out[n] = mul(this.C, mul(world[n], this.post[n]));
    return out;
  }

  /** A slide on the picture (dx right, dy down, px) as the slide in `bone`'s parent's frame, in the same units, so a
   *  part under a rotated parent follows the mouse (posed() and the bake move a bone in its parent's frame). */
  toParent(bone: string, dx: number, dy: number): [number, number] {
    const p = this.parent[bone];
    if (!p) return [dx, dy];
    const [a, b, c, d] = this.setupWorld[p];
    const det = a * d - b * c;
    if (!det) return [dx, dy];
    const wx = dx, wy = -dy;                                     // the skeleton's world: y up
    const lx = (d * wx - b * wy) / det, ly = (-c * wx + a * wy) / det;
    return [lx, -ly];
  }

  /** The rig's meshes (the mesh step: mesh.json, a mesh a tier), each with the triangles touching each of 32 x 32
   *  cells, as the kit finds a point's triangle. */
  meshes: Record<string, TierMesh & { cells: Map<number, number[]> }> = {};

  setMesh(f: MeshFile | null): void {
    this.meshes = {};
    if (!f) return;
    const [w, h] = this.size;
    for (const [tier, m] of Object.entries(f.tiers)) {
      const cells = new Map<number, number[]>();
      for (let t = 0; t < m.triangles.length / 3; t++) {
        const [a, b, c] = [m.triangles[3 * t], m.triangles[3 * t + 1], m.triangles[3 * t + 2]];
        const xs = [m.points[2 * a], m.points[2 * b], m.points[2 * c]], ys = [m.points[2 * a + 1], m.points[2 * b + 1], m.points[2 * c + 1]];
        for (let i = Math.max(0, Math.trunc((Math.min(...xs) / w) * 32)); i <= Math.min(31, Math.trunc((Math.max(...xs) / w) * 32)); i++) {
          for (let j = Math.max(0, Math.trunc((Math.min(...ys) / h) * 32)); j <= Math.min(31, Math.trunc((Math.max(...ys) / h) * 32)); j++) {
            const k = i * 32 + j;
            (cells.get(k) ?? cells.set(k, []).get(k)!).push(t);
          }
        }
      }
      this.meshes[tier] = { ...m, cells };
    }
  }

  /** The drawn bones (their indices) drawn by the tier's mesh values: the first 16 in drawn order. */
  meshLayout(drawn: string[], tier: string | null): number[] {
    const m = tier ? own(this.meshes, tier) : undefined;
    return m ? drawn.map((b, i) => (m.bones.includes(b) ? i : -1)).filter((i) => i >= 0).slice(0, 16) : [];
  }

  // a painted bone's pull at (x, y) on the tier's mesh: straight between its triangle's three points (the kit's
  // mesh_value: the triangle the point is most inside, among those touching its cell)
  private meshValue(tier: string, bone: string, x: number, y: number): number {
    const m = this.meshes[tier], P = m.points, v = m.values[bone];
    const [w, h] = this.size;
    const i = Math.min(31, Math.max(0, Math.trunc((x / w) * 32))), j = Math.min(31, Math.max(0, Math.trunc((y / h) * 32)));
    let best: [number, number] | null = null;
    for (const t of m.cells.get(i * 32 + j) ?? []) {
      const a = m.triangles[3 * t], b = m.triangles[3 * t + 1], c = m.triangles[3 * t + 2];
      const ax = P[2 * a], ay = P[2 * a + 1], bx = P[2 * b], by = P[2 * b + 1], cx = P[2 * c], cy = P[2 * c + 1];
      const den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy);
      if (den === 0) continue;
      const la = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / den;
      const lb = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / den;
      const lc = 1.0 - la - lb;
      const worst = Math.min(la, lb, lc);
      if (best === null || worst > best[0]) best = [worst, la * v[a] + lb * v[b] + lc * v[c]];
      if (worst >= -1e-9) break;
    }
    return ((best ? best[1] : 0) / 255.0) * 20.0;
  }

  /** The rig's maps (1.3 D: maps.json's bytes by grid and bone). */
  setMaps(maps: { grids: Record<string, Record<string, Uint8Array>> } | null): void {
    this.maps = maps?.grids ?? {};
  }

  /** The drawn bones (their indices) drawn by their painting on this grid: the first 16 in drawn order. */
  mapLayout(drawn: string[], grid: [number, number] | null): number[] {
    const by = grid ? own(this.maps, `${grid[0]}x${grid[1]}`) : undefined;
    return by ? drawn.map((b, i) => (Object.hasOwn(by, b) ? i : -1)).filter((i) => i >= 0).slice(0, 16) : [];
  }

  // a map's pull at (x, y): straight between the grid's points around it (the kit's _map_value)
  private mapValue(values: Uint8Array, grid: [number, number], x: number, y: number): number {
    const [cols, rows] = grid;
    const fx = Math.min(Math.max((x / this.size[0]) * (cols - 1), 0), cols - 1);
    const fy = Math.min(Math.max((y / this.size[1]) * (rows - 1), 0), rows - 1);
    const i = Math.min(Math.trunc(fx), cols - 2), j = Math.min(Math.trunc(fy), rows - 2);
    const u = fx - i, v = fy - j;
    const a = values[j * cols + i], b = values[j * cols + i + 1], c = values[(j + 1) * cols + i], d = values[(j + 1) * cols + i + 1];
    return (((a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v) / 255.0) * 20.0;
  }

  /** A point moved by the pose; `grid` (1.3 D): the tier's grid where it draws maps (High and up), else null; `tier`
   *  (the mesh step): the tier, whose mesh (if the rig has one) gives its painted bones' values. */
  at(pose: Pose, x: number, y: number, drawn: string[], grid: [number, number] | null = null,
     tier: string | null = null): [number, number] {
    let ax = 0.0, ay = 0.0, tot = 0.0;
    const meshed = !!tier && Object.hasOwn(this.meshes, tier);
    const mapped = meshed ? this.meshLayout(drawn, tier) : this.mapLayout(drawn, grid);
    const by = grid ? own(this.maps, `${grid[0]}x${grid[1]}`) : undefined;
    drawn.forEach((bone, i) => {
      const [cx, cy, r] = this.circle[bone];
      let w: number;
      if (mapped.includes(i) && meshed) w = this.meshValue(tier!, bone, x, y);
      else if (mapped.includes(i)) w = this.mapValue(by![bone], grid!, x, y);
      else {
        w = Math.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (r * r)) * this.strength[bone];
        for (const [dx, dy, dr, ds] of own(this.dabs, bone) ?? []) w += Math.exp(-((x - dx) ** 2 + (y - dy) ** 2) / (dr * dr)) * ds;
      }
      if (i === 0) w = Math.max(w, this.floor);
      const [px, py] = apply(pose[bone], x, y);
      ax += w * px;
      ay += w * py;
      tot += w;
    });
    const [left, right, top, bottom] = this.pin, [sw, sh] = this.size;
    const k = smoothEdge(left, x) * smoothEdge(right, sw - x) * smoothEdge(top, y) * smoothEdge(bottom, sh - y);
    return [x + (ax / tot - x) * k, y + (ay / tot - y) * k];
  }

  /** A bone's pivot on the picture (y down), moved by its matrix in pose: where the preview draws its dot. */
  pivot(pose: Pose, bone: string): [number, number] {
    const w = this.setupWorld[bone];
    const [px, py] = apply(this.C, w[4], w[5]);
    return apply(pose[bone], px, py);
  }
}
