// The Motion view's edits without a window: generator terms, the stroke length, animations, the keys table, and bones
// renamed or removed while the motion names them.
import { describe, expect, it } from "vitest";

import { addKey, addTerm, bakedKeys, insertKey, keyDragRange, keyRows, snapTime, newAnimation, poseSide, removeAnimation, removeKey, removeTerm, setKey,
         setLength, setPerStroke, setPose, setTerm, useGenerators, useKeys, posedFromDrag, checkTerm, slideSide, type MotionAnim, type Term } from "./motion";
import { removeBone, renameBone, type RigModel } from "./rig";

function model(): RigModel {
  const idle: MotionAnim = {
    name: "idle", length: 0.8, made: "keys", per_stroke: null, used: ["scene.json"], generators: null,
    keys: { chest: { translate: [{ time: 0, x: 0, y: 0, stepped: false }, { time: 0.4, x: 5, y: -2, stepped: false },
                                 { time: 0.8, x: 0, y: 0, stepped: false }],
                     rotate: [{ time: 0, turn: 0, stepped: false }, { time: 0.8, turn: 0, stepped: false }] } },
  };
  const thrust: MotionAnim = { name: "thrust", length: 0.8, made: "generators", per_stroke: 16, used: [], keys: {},
                               generators: { chest: { x: [{ kind: "push", amount: 10, lag: 0 }] } } };
  return {
    size: [800, 600],
    bones: [{ name: "root", parent: null, px: 400, py: 300, used: [] },
            { name: "chest", parent: "root", px: 400, py: 200, used: ["animation idle"] }],
    skin: [{ bone: "root", x: 400, y: 300, r: 500, s: null }], root_floor: null, pin: {}, locked: null,
    motion: { animations: [idle, thrust], notes: [] },
  };
}

const anim = (m: RigModel, n: string) => m.motion!.animations.find((a) => a.name === n)!;

describe("motion", () => {
  it("terms_add_set_remove", () => {
    let m = addTerm(model(), "thrust", "chest", "x", "wobble");
    expect(anim(m, "thrust").generators!.chest.x![1]).toEqual({ kind: "wobble", amount: 10, lag: 0, shift: 0, k: 180, c: 11, gain: 1 });
    m = addTerm(m, "thrust", "root", "turn", "points");
    expect(anim(m, "thrust").generators!.root.turn).toEqual([{ kind: "points", points: [[0, 0], [0.5, 10]] }]);
    m = setTerm(m, "thrust", "chest", "x", 0, { kind: "push", amount: -4, lag: 0.25 });
    expect(anim(m, "thrust").generators!.chest.x![0]).toEqual({ kind: "push", amount: -4, lag: 0.25 });
    m = removeTerm(m, "thrust", "root", "turn", 0);
    expect(anim(m, "thrust").generators!.root).toBeUndefined();              // an empty bone goes from the recipe
    expect(() => addTerm(model(), "idle", "chest", "x", "push")).toThrow("idle's keys are edited by hand: make it with generators first.");
    expect(() => addTerm(model(), "thrust", "nobody", "x", "push")).toThrow('There is no bone "nobody".');
  });

  it("numbers_refused", () => {
    const m = model();
    const bad: [unknown, string][] = [
      [{ kind: "push", amount: Number.NaN, lag: 0 }, "chest x: a push's amount is not a number"],
      [{ kind: "push", amount: 1, lag: 3 }, "chest x: a lag is a part of a stroke, -1 to 1"],
      [{ kind: "wobble", amount: 1, lag: 0, shift: 0, k: 0, c: 11, gain: 1 }, "chest x: a wobble's stiffness (k) is above 0"],
      [{ kind: "points", points: [[0, 1]] }, "chest x: points need two or more [t, value], t from 0 to 1"],
    ];
    for (const [t, said] of bad) expect(() => setTerm(m, "thrust", "chest", "x", 0, t as never)).toThrow(said);
    expect(anim(m, "thrust").generators!.chest.x![0]).toEqual({ kind: "push", amount: 10, lag: 0 });   // unchanged
    expect(() => setKey(m, "idle", "chest", 0.4, "x", Number.NaN)).toThrow("A key's x is a number.");
    expect(() => setKey(m, "idle", "chest", 0.4, "time", 0.9)).toThrow("A key's time is 0 to the stroke's length (0.80 s).");
    expect(() => setKey(m, "idle", "chest", 0.4, "time", 0.8)).toThrow("There is a key at 0.80 s already.");
    expect(() => addKey(m, "idle", "chest", 0.4)).toThrow("There is a key at 0.40 s already.");
  });

  it("length_bounds_and_still", () => {
    let m = setLength(model(), "idle", 1.6);
    expect(keyRows(anim(m, "idle"), "chest").map((r) => r.time)).toEqual([0, 0.8, 1.6]);   // keys: times scaled
    expect(anim(m, "idle").length).toBe(1.6);
    m = setLength(m, "thrust", 2);
    expect(anim(m, "thrust").length).toBe(2);
    expect(() => setLength(m, "thrust", 0.01)).toThrow("A stroke is 0.05 to 30 seconds.");
    expect(() => setPerStroke(m, "thrust", 1)).toThrow("Keys a stroke is a whole number, 2 to 120.");
    expect(anim(setPerStroke(m, "thrust", 24), "thrust").per_stroke).toBe(24);
    // a still animation (a new rig's, 0 s) is given 0.8 s with its first move
    let s = useGenerators({ ...model(), motion: { animations: [{ ...anim(model(), "idle"), name: "still", length: 0, used: [] }], notes: [] } }, "still");
    expect(anim(s, "still").length).toBe(0.8);
    s = { ...s, motion: { ...s.motion!, animations: [{ ...anim(s, "still"), length: 0 }] } };
    s = addTerm(s, "still", "chest", "x", "push");
    expect(anim(s, "still").length).toBe(0.8);
  });

  it("keys_table_rows_merge_tracks", () => {
    expect(keyRows(anim(model(), "idle"), "chest")).toEqual([
      { time: 0, x: 0, y: 0, turn: 0, stepped: false },
      { time: 0.4, x: 5, y: -2, turn: null, stepped: false },
      { time: 0.8, x: 0, y: 0, turn: 0, stepped: false },
    ]);
    expect(keyRows(anim(model(), "idle"), "root")).toEqual([]);
  });

  it("a_key_edit_keeps_the_rest", () => {
    const m0 = model();
    let m = setKey(m0, "idle", "chest", 0.4, "x", 7);
    expect(anim(m, "idle").keys.chest.translate![1]).toEqual({ time: 0.4, x: 7, y: -2, stepped: false });
    expect(anim(m, "idle").keys.chest.translate![0]).toBe(anim(m0, "idle").keys.chest.translate![0]);
    m = setKey(m, "idle", "chest", 0.4, "turn", 3);                          // no turn key at 0.4: one is added
    expect(anim(m, "idle").keys.chest.rotate!.map((k) => [k.time, k.turn])).toEqual([[0, 0], [0.4, 3], [0.8, 0]]);
    m = setKey(m, "idle", "chest", 0.4, "time", 0.5);                        // both tracks' keys move
    expect(keyRows(anim(m, "idle"), "chest").map((r) => r.time)).toEqual([0, 0.5, 0.8]);
    m = addKey(m, "idle", "root", 0.2);
    expect(keyRows(anim(m, "idle"), "root")).toEqual([{ time: 0.2, x: 0, y: 0, turn: 0, stepped: false }]);
    m = removeKey(m, "idle", "chest", 0.5);
    expect(keyRows(anim(m, "idle"), "chest").map((r) => r.time)).toEqual([0, 0.8]);
    expect(() => setKey(model(), "thrust", "chest", 0, "x", 1)).toThrow("thrust is made with generators: its keys are baked from them.");
  });

  it("animation_rules", () => {
    let m = newAnimation(model(), "walk");
    expect(anim(m, "walk")).toEqual({ name: "walk", length: 0.8, made: "generators", per_stroke: 16, used: [], keys: {}, generators: {} });
    expect(() => newAnimation(m, "walk")).toThrow('There is an animation "walk" already.');
    expect(() => newAnimation(m, "Two words")).toThrow('"Two words" can\'t be an animation\'s name: a to z, 0 to 9 and _, starting with a letter.');
    expect(() => removeAnimation(m, "idle")).toThrow('"idle" can\'t go: scene.json names it.');
    m = removeAnimation(m, "walk");
    m = removeAnimation(m, "thrust");
    expect(() => removeAnimation({ ...m, motion: { ...m.motion!, animations: [{ ...anim(m, "idle"), used: [] }] } }, "idle"))
      .toThrow("A rig needs at least one animation.");
    // made with generators, then back to keys: the keys baked last are kept
    const baked = { chest: { translate: [{ time: 0, x: 1, y: 2, stepped: false }] } };
    m = useKeys(model(), "thrust", baked);
    expect(anim(m, "thrust")).toMatchObject({ made: "keys", per_stroke: null, generators: null, keys: baked });
    m = useGenerators(m, "thrust");
    expect(anim(m, "thrust")).toMatchObject({ made: "generators", per_stroke: 16, generators: {} });
  });

  it("baked_keys_in_the_picture_s_terms", () => {
    const skeleton = { bones: [{ name: "root" }], animations: { a: { bones: { root: {
      translate: [{ time: 0, x: 1, y: 2 }], rotate: [{ time: 0, value: 10, curve: "stepped" }] } } } } };
    expect(bakedKeys(skeleton, "a")).toEqual({ root: { translate: [{ time: 0, x: 1, y: -2, stepped: false }],
                                                         rotate: [{ time: 0, turn: -10, stepped: true }] } });
  });

  it("bone_rename_follows_into_motion", () => {
    let m = model();
    m = { ...m, bones: [...m.bones, { name: "bone1", parent: "chest", px: 1, py: 1, used: [] }] };
    m = addTerm(m, "thrust", "bone1", "y", "push");
    m = addKey(m, "idle", "bone1", 0.2);
    m = renameBone(m, "bone1", "tip", ["root", "chest"]);
    expect(Object.keys(anim(m, "thrust").generators!)).toEqual(["chest", "tip"]);
    expect(Object.keys(anim(m, "idle").keys)).toEqual(["chest", "tip"]);
  });

  it("remove_bone_moved_by_motion_refused", () => {
    let m = model();
    m = { ...m, bones: [...m.bones, { name: "tip", parent: "chest", px: 1, py: 1, used: [] }] };
    m = addTerm(m, "thrust", "tip", "x", "push");
    expect(() => removeBone(m, "tip")).toThrow('"tip" can\'t go: animation thrust name it.');
  });
});

describe("motion review fixes", () => {
  it("trails_checked_with_the_sidecar_s_words", () => {
    const t = { kind: "trail", k: 180, c: 11, gain: 1 } as const;
    expect(() => checkTerm({ ...t, k: 0 }, "leg turn")).toThrow("leg turn: a trail's stiffness (k) is above 0");
    expect(() => checkTerm({ ...t, c: -1 }, "leg turn")).toThrow("leg turn: a trail's damping (c) is 0 or more");
    expect(() => checkTerm({ ...t, k: 1e6 }, "leg turn", 0.8)).toThrow(/^leg turn: this trail's spring can't settle at a 0.80 s stroke/);
    expect(() => checkTerm(t, "leg x")).toThrow("leg x: a trail only turns: put it on turn");
    expect(() => checkTerm({ kind: "spin" } as unknown as Term, "leg x")).toThrow("(push, wobble, pose, trail or points)");
    expect(() => checkTerm(t, "leg turn", 0.8)).not.toThrow();
  });

  it("unstable_wobbles_refused", () => {
    const m = addTerm(model(), "thrust", "chest", "y", "wobble");
    const w = { kind: "wobble", amount: 10, lag: 0, shift: 0, k: 180, c: 700, gain: 1 } as const;
    expect(() => setTerm(m, "thrust", "chest", "y", 0, w)).toThrow(/^chest y: this wobble's spring can't settle at a 0.80 s stroke/);
    expect(() => setLength(m, "thrust", 25)).toThrow(/^chest y: this wobble's spring can't settle at a 25.00 s stroke/);
    expect(anim(setLength(m, "thrust", 1.6), "thrust").length).toBe(1.6);
  });

  it("a_keyed_length_follows_its_keys", () => {
    let m = removeKey(model(), "idle", "chest", 0.8);
    expect(anim(m, "idle").length).toBe(0.4);
    m = setLength(m, "idle", 0.8);
    expect(keyRows(anim(m, "idle"), "chest").map((r) => r.time)).toEqual([0, 0.8]);
    m = setKey(model(), "idle", "chest", 0.8, "time", 0.6);
    expect(anim(m, "idle").length).toBe(0.6);
  });

  it("keys_by_hand_need_the_baked_keys", () => {
    expect(() => useKeys(model(), "thrust", {})).toThrow("Wait for the preview: thrust's keys aren't baked yet.");
  });
});

// step 1.3 B: the pose move, two drags (up, then down) on one part
describe("pose", () => {
  const turnTerms = (m: RigModel) => anim(m, "thrust").generators!.chest.turn;

  it("sets up first, then down, then the side nearer the slider", () => {
    let m = model();
    expect(poseSide(m, "thrust", "chest", "turn", 0.1)).toBe("up");
    m = setPose(m, "thrust", "chest", "turn", "up", 25);
    expect(poseSide(m, "thrust", "chest", "turn", 0.1)).toBe("down");
    m = setPose(m, "thrust", "chest", "turn", "down", -12);
    expect(poseSide(m, "thrust", "chest", "turn", 0.45)).toBe("up");
    expect(poseSide(m, "thrust", "chest", "turn", 0.9)).toBe("down");
  });

  it("keeps one pose term per channel, a drag replacing its side", () => {
    let m = setPose(model(), "thrust", "chest", "turn", "up", 25);
    m = setPose(m, "thrust", "chest", "turn", "down", -12);
    expect(turnTerms(m)).toEqual([{ kind: "pose", up: 25, down: -12, lag: 0 }]);
    m = setPose(m, "thrust", "chest", "turn", "up", 30);
    expect(turnTerms(m)).toEqual([{ kind: "pose", up: 30, down: -12, lag: 0 }]);
    expect(anim(m, "thrust").generators!.chest.x).toEqual([{ kind: "push", amount: 10, lag: 0 }]);   // left as it was
  });

  it("refuses an animation made by hand, and values that mean nothing", () => {
    expect(() => setPose(model(), "idle", "chest", "turn", "up", 10)).toThrow(/edited by hand/);
    expect(() => setPose(model(), "thrust", "chest", "turn", "up", NaN)).toThrow();
    expect(() => setPose(model(), "thrust", "chest", "turn", "up", 720)).toThrow();
  });
});

describe("a slide's side (the minors swept, 2026-12-13)", () => {
  // 1.3B: a diagonal slide up, then a straight one down, left x's down at 0, and every later slide read x and set down
  it("picks by the slider once either of x and y has both sides", () => {
    let m = posedFromDrag(model(), "thrust", "chest", { turn: 0, dx: 10, dy: -20, slide: true }, 0.45)!.model;
    const r = posedFromDrag(m, "thrust", "chest", { turn: 0, dx: 0, dy: 15, slide: true }, 0.9)!;
    expect(r.side).toBe("down");
    m = r.model;
    expect(slideSide(m, "thrust", "chest", 0.45)).toBe("up");
    expect(slideSide(m, "thrust", "chest", 0.9)).toBe("down");
  });
});

describe("pose from a drag (review)", () => {
  it("does nothing when the drag rounds to nothing and the part has no pose", () => {
    const m = model();
    expect(posedFromDrag(m, "thrust", "chest", { turn: 0.04, dx: 0, dy: 0, slide: false }, 0.3)).toBe(null);
    expect(posedFromDrag(m, "thrust", "chest", { turn: 0, dx: 0.3, dy: -0.2, slide: true }, 0.3)).toBe(null);
  });

  it("sets the side the rule picks, rounded", () => {
    const r = posedFromDrag(model(), "thrust", "chest", { turn: 24.96, dx: 0, dy: 0, slide: false }, 0.3)!;
    expect(r.side).toBe("up");
    expect(anim(r.model, "thrust").generators!.chest.turn).toEqual([{ kind: "pose", up: 25, down: 0, lag: 0 }]);
  });

  it("refuses a pose past a full turn however it's entered (Fine-tune too)", () => {
    const m = setPose(model(), "thrust", "chest", "turn", "up", 25);
    expect(() => setTerm(m, "thrust", "chest", "turn", 0, { kind: "pose", up: 720, down: 0, lag: 0 })).toThrow(/too far/);
  });
});

// 1.3.1's key bar: a key dragged along a bar, one added by a double-click holding the pose the bone has there
describe("the key bar's rules", () => {
  // a channel's value at t, straight between keys (a stepped key holds until the next)
  function valueAt(ks: { time: number; stepped: boolean }[], t: number, f: (k: never) => number): number {
    const at = ks.filter((k) => k.time <= t + 1e-9).pop() ?? ks[0];
    const next = ks.find((k) => k.time > t + 1e-9);
    if (!next || at.stepped) return f(at as never);
    const u = (t - at.time) / (next.time - at.time);
    return f(at as never) + (f(next as never) - f(at as never)) * u;
  }
  function turning(): RigModel {
    const m = model();
    anim(m, "idle").keys.chest.rotate = [{ time: 0, turn: 0, stepped: false }, { time: 0.2, turn: 10, stepped: false },
                                         { time: 0.4, turn: 30, stepped: false }, { time: 0.8, turn: 0, stepped: false }];
    return m;
  }

  it("adds a key at the straight in-between value, the motion unchanged", () => {
    const m0 = turning();
    const m = insertKey(m0, "idle", "chest", 0.3);
    const row = keyRows(anim(m, "idle"), "chest").find((r) => Math.abs(r.time - 0.3) < 1e-9)!;
    expect(row.turn).toBeCloseTo(20, 9);
    for (let t = 0; t <= 0.8; t += 0.01) {
      for (const [ch, f] of [["rotate", (k: { turn: number }) => k.turn], ["translate", (k: { x: number }) => k.x],
                             ["translate", (k: { y: number }) => k.y]] as const) {
        const before = valueAt(anim(m0, "idle").keys.chest[ch]!, t, f as never);
        const after = valueAt(anim(m, "idle").keys.chest[ch]!, t, f as never);
        expect(Math.abs(after - before), `${ch} at ${t}`).toBeLessThan(0.01);
      }
    }
  });

  it("holds a stepped key's value after it", () => {
    const m0 = turning();
    anim(m0, "idle").keys.chest.rotate![1].stepped = true;              // 0.2: turn 10, held until 0.4
    const m = insertKey(m0, "idle", "chest", 0.3);
    expect(keyRows(anim(m, "idle"), "chest").find((r) => Math.abs(r.time - 0.3) < 1e-9)!.turn).toBe(10);
  });

  it("lets a key move between its neighbours, 0.01 s short, and pins the stroke's start and end", () => {
    const a = anim(turning(), "idle");
    expect(keyDragRange(a, "chest", 0)).toBeNull();
    expect(keyDragRange(a, "chest", 0.8)).toBeNull();
    expect(keyDragRange(a, "chest", 0.2)).toEqual([0.01, 0.39]);         // exactly: a time a key is saved at
    expect(keyDragRange(a, "chest", 0.4)).toEqual([0.21, 0.79]);
  });

  it("snaps to hundredths of a second", () => {
    expect(snapTime(0.4449)).toBe(0.44);
    expect(snapTime(0.4451)).toBe(0.45);
  });

  it("drags a key from 0.40 to 0.55: the table shows 0.55", () => {
    const m = setKey(turning(), "idle", "chest", 0.4, "time", 0.55);
    expect(keyRows(anim(m, "idle"), "chest").map((r) => r.time)).toContain(0.55);
  });
});
