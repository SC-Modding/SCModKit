// The kit's rig maths in TypeScript (kitrig.ts) against the numbers the kit's own maths gave (fixtures/kitrig.json,
// written by sidecar/kitrig_fixture.py from scrig_core.kitmath): poses, skin weights, springs; and the preview's clock.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

import { Clock } from "./clock";
import { apply, KitRig, layoutKey, type Pose } from "./kitrig";
import { parseMaps } from "./maps";
import { parseMesh } from "./mesh";
import { skinUniforms } from "./skingl";

const fx = JSON.parse(readFileSync(new URL("./fixtures/kitrig.json", import.meta.url), "utf-8"));

function same(mine: Pose, theirs: Record<string, number[]>, where: string) {
  expect(Object.keys(mine).sort(), where).toEqual(Object.keys(theirs).sort());
  for (const [bone, m] of Object.entries(theirs)) {
    m.forEach((v, i) => expect(Math.abs(mine[bone][i] - v), `${where} ${bone}[${i}]: ${mine[bone][i]} vs ${v}`).toBeLessThan(1e-9));
  }
}

describe("kit rig", () => {
  it("poses_match_the_kit", () => {
    const rig = new KitRig(fx.skeleton, fx.skin);
    for (const c of fx.cases) {
      same(rig.pose(c.t, c.anim, c.amount, c.samples, c.smooth, false), c.pose,
           `${c.anim} t=${c.t} amount=${c.amount} samples=${c.samples} smooth=${c.smooth}`);
    }
  });

  it("at_matches_the_kit", () => {
    const rig = new KitRig(fx.skeleton, fx.skin);
    rig.setMaps(parseMaps(fx.maps));                                  // 1.3 D: the chest's map, drawn at High
    for (const a of fx.at) {
      const pose = rig.pose(a.t, a.anim, 1, null, false, false);
      const grid: [number, number] | null = a.tier === "high" ? [65, 37] : null;
      a.points.forEach(([x, y]: number[], i: number) => {
        const [ox, oy] = rig.at(pose, x, y, fx.drawn[a.tier], grid);
        expect(Math.abs(ox - a.out[i][0]), `${a.tier} ${x},${y}`).toBeLessThan(1e-9);
        expect(Math.abs(oy - a.out[i][1]), `${a.tier} ${x},${y}`).toBeLessThan(1e-9);
      });
    }
  });

  it("at_on_a_mesh_matches_the_kit", () => {
    // the mesh step: the chest's values from its triangle at every tier the mesh has (Light too)
    const rig = new KitRig(fx.skeleton, fx.skin);
    rig.setMesh(parseMesh(JSON.stringify(fx.mesh)));
    for (const a of fx.mesh_at) {
      const pose = rig.pose(a.t, a.anim, 1, null, false, false);
      a.points.forEach(([x, y]: number[], i: number) => {
        const [ox, oy] = rig.at(pose, x, y, fx.drawn[a.tier], null, a.tier);
        expect(Math.abs(ox - a.out[i][0]), `${a.tier} ${x},${y}`).toBeLessThan(1e-6);
        expect(Math.abs(oy - a.out[i][1]), `${a.tier} ${x},${y}`).toBeLessThan(1e-6);
      });
    }
  });

  it("springs_match_the_kit", () => {
    let now = 0;
    const rig = new KitRig(fx.skeleton, fx.skin, () => (now += 1 / 60));     // the kit's frame_clock(rig, 60)
    for (const [i, s] of fx.springs.entries()) same(rig.pose(s.t, "thrust", 1, null, true, true), s.pose, `springs ${i} t=${s.t}`);
  });

  it("still_animation", () => {
    const skeleton = { bones: [{ name: "root", x: 0, y: 0 }], animations: { still: { bones: { root: { translate: [{ time: 0, x: 0, y: 0 }] } } } } };
    const rig = new KitRig(skeleton, { size: [800, 600], skin: { root: [400, 300, 800] } });
    expect(rig.durations.still).toBe(0);
    for (const t of [0, 0.3, 5]) same(rig.pose(t, "still"), { root: [1, 0, 0, 1, 0, 0] }, `still t=${t}`);
  });

  it("deep_and_the_kit_s_size", () => {
    const rig = new KitRig(fx.skeleton, fx.skin);
    expect(rig.size).toEqual([800, 600]);
    expect(rig.bones).toEqual(["root", "hip", "chest", "head", "tail"]);
    expect(rig.durations).toEqual({ thrust: 0.8, idle: 2 });
    expect(fx.deep).toBe(0.4);
  });

  it("pivot_of_a_moved_bone", () => {
    const rig = new KitRig(fx.skeleton, fx.skin);
    // the root's pivot is the picture's centre; at rest it stays there, at t = 0.4 it has moved (30, -10) up = (30, 10) down
    expect(rig.pivot(rig.pose(0, "thrust", 1, null), "root").map((v) => Math.round(v * 1e6) / 1e6)).toEqual([400, 300]);
    expect(rig.pivot(rig.pose(0.4, "thrust", 1, null), "root").map((v) => Math.round(v * 1e6) / 1e6)).toEqual([430, 310]);
    // a child's pivot: hip is (100, -50) from the root, y up
    expect(rig.pivot(rig.pose(0, "thrust", 1, null), "hip").map((v) => Math.round(v * 1e6) / 1e6)).toEqual([500, 350]);
  });
});

describe("preview clock", () => {
  it("clock_speed_and_period_keep_the_phase", () => {
    let now = 100;
    const c = new Clock(0.8, () => now);
    now += 0.24;
    expect(c.phase()).toBeCloseTo(0.3, 12);
    c.setSpeed(2);
    expect(c.phase()).toBeCloseTo(0.3, 12);                                    // no jump, as the kit's
    now += 0.1;
    expect(c.phase()).toBeCloseTo(0.55, 12);                                   // twice as fast
    c.setPeriod(1.6);
    expect(c.phase()).toBeCloseTo(0.55, 12);                                   // a longer stroke keeps the place
    c.pause();
    now += 3;
    expect(c.phase()).toBeCloseTo(0.55, 12);                                   // paused: time changes nothing
    c.seek(0.75);
    expect(c.phase()).toBeCloseTo(0.75, 12);
    c.play();
    now += 0.4;
    expect(c.phase()).toBeCloseTo(0.25, 12);                                   // 0.4 s at speed 2 of a 1.6 s stroke
    expect(() => c.setSpeed(0)).toThrow("a clock's speed is a number above 0 (1 = as made)");
    expect(() => c.setPeriod(0)).toThrow();
  });
});

describe("review fixes", () => {
  const renamed = (from: string, to: string) => {
    const text = JSON.stringify([fx.skeleton, fx.skin]).replaceAll(`"${from}"`, `"${to}"`);
    return JSON.parse(text) as [typeof fx.skeleton, typeof fx.skin];
  };

  it("a_bone_named_like_an_object_s_own_keys", () => {
    // "constructor" is a fine bone name for the kit: the window must pose it as any other (hip: no keys of its own)
    const [sk, skin] = renamed("hip", "constructor");
    const rig = new KitRig(sk, skin);
    const plain = new KitRig(fx.skeleton, fx.skin);
    for (const [samples, smooth, springs] of [[240, false, false], [null, true, true]] as const) {
      const pose = rig.pose(0.27, "thrust", 1, samples, smooth, springs);
      expect(pose.constructor).toEqual(plain.pose(0.27, "thrust", 1, samples, smooth, springs).hip);
    }
  });

  it("skin_bones_named_like_numbers_keep_the_kit_s_order", async () => {
    // JavaScript puts number-like keys first; the kit's order is the drawn list's (from the sidecar)
    const { skinUniforms } = await import("./skingl");
    const [sk, skin] = renamed("hip", "1");
    const rig = new KitRig(sk, skin);
    const drawn = ["root", "1", "chest", "head", "tail"];                   // the kit's order (Python keeps it)
    const pose = rig.pose(0.27, "thrust", 1, null, false, false);
    const u = skinUniforms(rig, drawn, pose);
    expect(u.u_c0).toEqual([400, 300, 500, 1]);                                // the first is still the root
    expect(u.u_c1).toEqual([500, 350, 120, 2]);
    const plain = new KitRig(fx.skeleton, fx.skin);
    const p0 = plain.pose(0.27, "thrust", 1, null, false, false);
    for (const [x, y] of fx.at[1].points) {
      const a = rig.at(pose, x, y, drawn), b = plain.at(p0, x, y, fx.drawn.high);
      expect(Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1])).toBeLessThan(1e-9);
    }
  });
});

// step 1.3 B: the rig as drawn with one part posed, for posing by dragging and its ghosts
describe("posed", () => {
  const rig = () => new KitRig(fx.skeleton, fx.skin);

  it("is the drawing itself with nothing posed", () => {
    const r = rig(), p = r.posed(null, 0, 0, 0);
    for (const b of ["root", "hip", "chest", "head", "tail"]) {
      const [x, y] = apply(p[b], 300, 250);
      expect(x).toBeCloseTo(300, 6);
      expect(y).toBeCloseTo(250, 6);
    }
  });

  it("turns a part clockwise on the picture about its pivot, its children with it (a set-up rotation or not)", () => {
    const r = rig(), rest = r.posed(null, 0, 0, 0), p = r.posed("chest", 90, 0, 0);
    const [cx, cy] = r.pivot(rest, "chest"), [hx, hy] = r.pivot(rest, "head");
    const [c2x, c2y] = r.pivot(p, "chest"), [h2x, h2y] = r.pivot(p, "head");
    expect(c2x).toBeCloseTo(cx, 6);
    expect(c2y).toBeCloseTo(cy, 6);
    expect(h2x - cx).toBeCloseTo(-(hy - cy), 6);           // clockwise on a y-down picture: (x, y) -> (-y, x)
    expect(h2y - cy).toBeCloseTo(hx - cx, 6);
  });

  it("slides a part right and down on the picture", () => {
    const r = rig(), rest = r.posed(null, 0, 0, 0), p = r.posed("hip", 0, 10, 5);
    const [x, y] = r.pivot(rest, "hip"), [x2, y2] = r.pivot(p, "hip");
    expect(x2 - x).toBeCloseTo(10, 6);
    expect(y2 - y).toBeCloseTo(5, 6);
  });
});

describe("posed at the Force (the minors swept, 2026-12-13)", () => {
  // 1.3B: posing and its ghosts were drawn at full force while the playback scales the moves by Force
  it("scales the posed part's turn and slide by the amount, as the playback does", () => {
    const r = new KitRig(fx.skeleton, fx.skin), rest = r.posed(null, 0, 0, 0);
    const half = r.posed("hip", 0, 10, 5, 0.5);
    const [x, y] = r.pivot(rest, "hip"), [x2, y2] = r.pivot(half, "hip");
    expect(x2 - x).toBeCloseTo(5, 6);
    expect(y2 - y).toBeCloseTo(2.5, 6);
    const [cx, cy] = r.pivot(rest, "chest"), [hx, hy] = r.pivot(rest, "head");
    const turned = r.posed("chest", 180, 0, 0, 0.5);           // half of 180: a quarter turn clockwise
    const [h2x, h2y] = r.pivot(turned, "head");
    expect(h2x - cx).toBeCloseTo(-(hy - cy), 6);
    expect(h2y - cy).toBeCloseTo(hx - cx, 6);
    const full = r.posed("hip", 0, 10, 5);                     // no amount: full force, as before
    expect(r.pivot(full, "hip")[0] - x).toBeCloseTo(10, 6);
  });
});

describe("toParent (review)", () => {
  it("turns a slide on the picture into the parent's frame, so the part follows the mouse under a rotated parent", () => {
    const r = new KitRig(fx.skeleton, fx.skin), rest = r.posed(null, 0, 0, 0);
    const [dx, dy] = r.toParent("head", 10, 0);                // head's parent, chest, has a set-up rotation of 10
    const moved = r.posed("head", 0, dx, dy);
    const [x, y] = r.pivot(rest, "head"), [x2, y2] = r.pivot(moved, "head");
    expect(x2 - x).toBeCloseTo(10, 6);
    expect(y2 - y).toBeCloseTo(0, 6);
    expect(r.toParent("hip", 3, 4)).toEqual([3, 4]);          // an unrotated parent: the same
  });
});

describe("dabs (1.3 C)", () => {
  it("dab_uniforms_follow_the_drawn_bones", () => {
    const rig = new KitRig(fx.skeleton, fx.skin);
    const pose = rig.pose(0.27, "thrust", 1, null, false, false);
    const high = skinUniforms(rig, fx.drawn.high, pose);
    const dabs = fx.drawn.high.flatMap((b: string) => fx.skin.dabs[b] ?? []);
    dabs.forEach((d: number[], j: number) => expect(high[`u_d${j}`]).toEqual(d));
    expect(high[`u_d${dabs.length}`]).toBeUndefined();
    const light = skinUniforms(rig, fx.drawn.light, pose);           // the tail (a detail bone) and its dab left out
    expect(Object.keys(light).filter((k) => k.startsWith("u_d")).length)
      .toBe(fx.drawn.light.flatMap((b: string) => fx.skin.dabs[b] ?? []).length);
  });

  it("layout_keys_match_the_sidecar", () => {
    for (const tier of ["light", "high"]) {
      const counts: number[] = fx.layouts[tier];
      const key = counts.some((c) => c > 0) ? `${counts.length}:${counts.join(",")}` : String(counts.length);
      expect(layoutKey(fx.drawn[tier], fx.skin.dabs)).toBe(key);
    }
    expect(layoutKey(["a", "b"], {})).toBe("2");
  });
});

describe("maps (1.3 D)", () => {
  it("skin uniforms leave out a mapped bone's circle and dabs", () => {
    const rig = new KitRig(fx.skeleton, fx.skin);
    const pose = rig.pose(0.27, "thrust", 1, null, false, false);
    const chest = fx.drawn.high.indexOf("chest");
    const u = skinUniforms(rig, fx.drawn.high, pose, [chest]);
    expect(u[`u_c${chest}`]).toBeUndefined();
    const others = fx.drawn.high.filter((b: string) => b !== "chest").flatMap((b: string) => fx.skin.dabs[b] ?? []);
    expect(Object.keys(u).filter((k) => k.startsWith("u_d")).length).toBe(others.length);
    expect(u[`u_m${chest}`]).toBeDefined();                            // its pose still drawn
  });
});
