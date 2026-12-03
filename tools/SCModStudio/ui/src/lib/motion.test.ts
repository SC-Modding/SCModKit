// The Motion view's edits without a window: generator terms, the stroke length, animations, the keys table, and bones
// renamed or removed while the motion names them.
import { describe, expect, it } from "vitest";

import { addKey, addTerm, bakedKeys, keyRows, newAnimation, removeAnimation, removeKey, removeTerm, setKey, setLength,
         setPerStroke, setTerm, useGenerators, useKeys, type MotionAnim } from "./motion";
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
