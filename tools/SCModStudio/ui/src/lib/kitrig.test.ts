// The kit's rig maths in TypeScript (kitrig.ts) against the numbers the kit's own maths gave (fixtures/kitrig.json,
// written by sidecar/kitrig_fixture.py from scrig_core.kitmath): poses, skin weights, springs; and the preview's clock.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

import { Clock } from "./clock";
import { KitRig, type Pose } from "./kitrig";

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
    for (const a of fx.at) {
      const pose = rig.pose(a.t, a.anim, 1, null, false, false);
      a.points.forEach(([x, y]: number[], i: number) => {
        const [ox, oy] = rig.at(pose, x, y, fx.drawn[a.tier]);
        expect(Math.abs(ox - a.out[i][0]), `${a.tier} ${x},${y}`).toBeLessThan(1e-9);
        expect(Math.abs(oy - a.out[i][1]), `${a.tier} ${x},${y}`).toBeLessThan(1e-9);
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
