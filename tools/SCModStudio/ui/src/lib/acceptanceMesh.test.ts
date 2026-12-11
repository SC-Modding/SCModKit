// The mesh step's acceptance (DESIGN.md acceptance 1, 2, 5): sleeves and hair bending cleanly at their painted edges,
// measured AS DRAWN (each triangle, or today each grid cell's two triangles, bent at its corners by the kit's maths
// and straight in between, as the graphics card draws it), on two rigs painted hard: the 1.3 video's sleeve and a
// lock of her hair. The band: where the move goes from the part's to the body's, 10% to 90% of the difference.
import { describe, expect, it } from "vitest";
import { hairLock, skinOf, sleeveHard, type MeshRig } from "./fixtures/meshRigs";
import { expectSound } from "./fixtures/meshSound";
import { apply, KitRig, type Pose } from "./kitrig";
import { decodedPaint, mapsOf, paintValue } from "./maps";
import { MESH_TIERS, meshOf, type TierMesh, type TierName } from "./mesh";
import { paintSize } from "./paint";
import { drawnSkin } from "./reach";

type Mover = (x: number, y: number) => [number, number];
const TIERS: TierName[] = ["light", "medium", "high", "ultra", "extreme"];
const MAPPED_GRID: Record<TierName, [number, number] | null> = { light: null, medium: null, high: [65, 37], ultra: [97, 55], extreme: [129, 73] };

// barycentric inside a triangle, or null
function inside(x: number, y: number, a: number[], b: number[], c: number[]): [number, number, number] | null {
  const den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1]);
  if (!den) return null;
  const la = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / den;
  const lb = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / den;
  const lc = 1 - la - lb;
  return Math.min(la, lb, lc) >= -1e-9 ? [la, lb, lc] : null;
}

// a point as drawn: its triangle's corners bent, straight in between
function drawnOnMesh(bend: Mover, m: TierMesh): Mover {
  const P = m.points, T = m.triangles;
  return (x, y) => {
    for (let t = 0; t < T.length; t += 3) {
      const a = [P[2 * T[t]], P[2 * T[t] + 1]], b = [P[2 * T[t + 1]], P[2 * T[t + 1] + 1]], c = [P[2 * T[t + 2]], P[2 * T[t + 2] + 1]];
      if (Math.max(a[0], b[0], c[0]) < x - 1e-9 || Math.min(a[0], b[0], c[0]) > x + 1e-9) continue;
      const w = inside(x, y, a, b, c);
      if (!w) continue;
      const [pa, pb, pc] = [bend(a[0], a[1]), bend(b[0], b[1]), bend(c[0], c[1])];
      return [w[0] * pa[0] + w[1] * pb[0] + w[2] * pc[0], w[0] * pa[1] + w[1] * pb[1] + w[2] * pc[1]];
    }
    throw new Error(`no triangle holds ${x}, ${y}`);
  };
}

// today: the tier's grid, each cell two triangles as the kit's grid mesh (a, a+1, a+cols | a+1, a+cols+1, a+cols)
function drawnOnGrid(bend: Mover, W: number, H: number, cols: number, rows: number): Mover {
  return (x, y) => {
    const cw = W / (cols - 1), ch = H / (rows - 1);
    const i = Math.min(cols - 2, Math.floor(x / cw)), j = Math.min(rows - 2, Math.floor(y / ch));
    const p = (ii: number, jj: number) => [ii * cw, jj * ch];
    for (const [a, b, c] of [[p(i, j), p(i + 1, j), p(i, j + 1)], [p(i + 1, j), p(i + 1, j + 1), p(i, j + 1)]]) {
      const w = inside(x, y, a, b, c);
      if (!w) continue;
      const [pa, pb, pc] = [bend(a[0], a[1]), bend(b[0], b[1]), bend(c[0], c[1])];
      return [w[0] * pa[0] + w[1] * pb[0] + w[2] * pc[0], w[0] * pa[1] + w[1] * pb[1] + w[2] * pc[1]];
    }
    throw new Error(`no cell holds ${x}, ${y}`);
  };
}

// the painting itself, read exactly at the point (no grid, no mesh): what any mesh can at best draw
function exact(rig: KitRig, pose: Pose, r: MeshRig, drawn: string[]): Mover {
  const [pw, ph] = paintSize(r.model.size[0], r.model.size[1]);
  const paint = Object.fromEntries(Object.entries(r.model.paint ?? {}).map(([b, t]) => [b, decodedPaint(t)]));
  return (x, y) => {
    let ax = 0, ay = 0, tot = 0;
    drawn.forEach((bone, i) => {
      let w: number;
      if (paint[bone]) w = (paintValue(paint[bone], pw, ph, x, y) / 255) * 20;
      else {
        const [cx, cy, rr] = rig.circle[bone];
        w = Math.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (rr * rr)) * rig.strength[bone];
        for (const [dx, dy, dr, ds] of rig.dabs[bone] ?? []) w += Math.exp(-((x - dx) ** 2 + (y - dy) ** 2) / (dr * dr)) * ds;
      }
      if (i === 0) w = Math.max(w, rig.floor);
      const [px, py] = apply(pose[bone], x, y);
      ax += w * px;
      ay += w * py;
      tot += w;
    });
    return [ax / tot, ay / tot];
  };
}

// the painted part's own pull along a line, as drawn: each point drawn with the pose, against the same point drawn
// with the part held still on its parent, as a share of the part's own move there (its bone's transform against its
// parent's). The arm's soft circle under a sleeve, or the part's own turn, don't count: only the painted bone's pull.
// The band runs from where the share falls under 90% of its value inside the part to where it falls under 10% of
// it; null when a line never crosses both (no band to speak of)
function band(full: Mover, held: Mover, partM: Mover, parentM: Mover, [x0, y0, x1, y1]: [number, number, number, number]): number | null {
  const n = Math.ceil(Math.hypot(x1 - x0, y1 - y0) * 2);
  const share = (k: number) => {
    const x = x0 + ((x1 - x0) * k) / n, y = y0 + ((y1 - y0) * k) / n;
    const [fx, fy] = full(x, y), [hx, hy] = held(x, y), [px, py] = partM(x, y), [qx, qy] = parentM(x, y);
    const dx = px - qx, dy = py - qy;
    return ((fx - hx) * dx + (fy - hy) * dy) / (dx * dx + dy * dy);
  };
  const inside = share(0);
  if (!(inside > 0.2)) return null;                 // the part hardly moves as itself here: no edge to measure
  let at90 = -1, at10 = -1;
  for (let k = 0; k <= n; k++) {
    const s = share(k) / inside;
    if (at90 < 0 && s < 0.9) at90 = k;
    if (at10 < 0 && s < 0.1) at10 = k;
  }
  if (at90 < 0 || at10 < 0) return null;
  return ((at10 - at90) / n) * Math.hypot(x1 - x0, y1 - y0);
}

describe("sharp painted edges, as drawn", { timeout: 300000 }, () => {
  for (const make of [sleeveHard, hairLock]) {
    const r = make();
    const rig = new KitRig(r.skeleton as never, skinOf(r.model));
    const pose = rig.pose(r.peak, r.anim, 1, 240, false, false);
    const mesh = meshOf(r.model)!;
    const meshed = new KitRig(r.skeleton as never, skinOf(r.model));
    meshed.setMesh(mesh);
    const today = new KitRig(r.skeleton as never, skinOf(r.model));
    today.setMaps(mapsOf(r.model));

    it(`${r.name}: its mesh comes from Save alone, sound at every tier`, () => {
      for (const t of TIERS) {
        expect(mesh.tiers[t].points.length / 2).toBeGreaterThanOrEqual(MESH_TIERS[t].grid[0] * MESH_TIERS[t].grid[1]);
        expectSound(mesh.tiers[t], r.model.size[0], r.model.size[1]);
      }
    });

    it(`${r.name}: inside the painted part, it moves as the painting says at every tier`, () => {
      const [x, y] = r.part === "lock" ? [761, 180] : [600, 290];
      const share = (f: Mover) => {
        const [qx, qy] = f(x, y), [px, py] = apply(pose[r.part], x, y), [bx, by] = apply(pose[r.body], x, y);
        const dx = px - bx, dy = py - by;
        return ((qx - bx) * dx + (qy - by) * dy) / (dx * dx + dy * dy);
      };
      for (const t of TIERS) {
        const drawn = drawnSkin(r.model, t === "ultra" || t === "extreme" ? "high" : t);
        const paint = share(exact(rig, pose, r, drawn));
        const m = share(drawnOnMesh((xx, yy) => meshed.at(pose, xx, yy, drawn, null, t), mesh.tiers[t]));
        expect(Math.abs(m - paint), `${t}: mesh ${m.toFixed(3)}, painting ${paint.toFixed(3)}`).toBeLessThan(0.05);
      }
    });

    for (const t of TIERS) {
      it(`${r.name} at ${t}: the painted edge as drawn`, () => {
        const drawn = drawnSkin(r.model, t === "ultra" || t === "extreme" ? "high" : t);
        const [cols, rows] = MESH_TIERS[t].grid;
        const parent = r.model.bones.find((b) => b.name === r.part)!.parent!;
        const held: Pose = { ...pose, [r.part]: pose[parent] };
        const onMesh = (p: Pose) => drawnOnMesh((x, y) => meshed.at(p, x, y, drawn, null, t), mesh.tiers[t]);
        const onGrid = (p: Pose) => drawnOnGrid((x, y) => today.at(p, x, y, drawn, MAPPED_GRID[t]), r.model.size[0], r.model.size[1], cols, rows);
        const partM: Mover = (x, y) => apply(pose[r.part], x, y), parentM: Mover = (x, y) => apply(pose[parent], x, y);
        for (const line of r.lines) {
          const m = band(onMesh(pose), onMesh(held), partM, parentM, line);
          const paint = band(exact(rig, pose, r, drawn), exact(rig, held, r, drawn), partM, parentM, line);
          const was = band(onGrid(pose), onGrid(held), partM, parentM, line);
          const said = `${t} ${line}: mesh ${m?.toFixed(1)}, painting ${paint?.toFixed(1)}, today ${was?.toFixed(1)}`;
          if (process.env.MESH_REPORT) console.log("EDGE " + r.name + " " + said);
          expect(paint, said).not.toBeNull();
          expect(m, said).not.toBeNull();
          // the mesh adds at most 8 px to the painting's own edge, at every tier
          expect(m!, said).toBeLessThanOrEqual(paint! + 8);
          // and at Light and Medium it's sharper than today's grid, wherever today's has an edge to measure
          if ((t === "light" || t === "medium") && was !== null) expect(m!, said).toBeLessThan(was);
        }
      });
    }
  }
});
