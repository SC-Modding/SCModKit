// The Rigs section's model without a window: bones added, moved, re-parented and removed, the names a bone may
// have, whole pixels, what a click hits, the picture's fit, and what the canvas says without its picture.
import { describe, expect, it } from "vitest";

import { addBone, fit, hit, keptSelection, moveBone, nameProblem, pictureNote, removeBone, setCircle, setParent,
         type RigModel } from "./rig";

function model(): RigModel {
  return {
    size: [1920, 1080],
    bones: [
      { name: "root", parent: null, px: 960, py: 540, used: ["animation thrust"] },
      { name: "pelvis", parent: "root", px: 1560, py: 600, used: [] },
      { name: "belly", parent: "pelvis", px: 1450, py: 560, used: [] },
      { name: "chest", parent: "belly", px: 1200, py: 540, used: ["animation thrust", "scene.json"] },
    ],
    skin: [{ bone: "root", x: 640, y: 500, r: 330, s: null }, { bone: "chest", x: 1060, y: 500, r: 220, s: null }],
    root_floor: 0.02, pin: { right: 140 }, locked: null,
  };
}

const at = (m: RigModel, n: string) => m.bones.find((b) => b.name === n)!;

describe("rig model", () => {
  it("add_move_parent_remove", () => {
    let m = addBone(model(), "tip", "chest", 1100, 400);
    expect(at(m, "tip")).toEqual({ name: "tip", parent: "chest", px: 1100, py: 400, used: [] });
    m = moveBone(m, "chest", 1250, 500);
    expect([at(m, "tip").px, at(m, "tip").py]).toEqual([1100, 400]);        // a child keeps its place
    m = setParent(m, "tip", "belly");
    expect(at(m, "tip").parent).toBe("belly");
    expect(() => setParent(m, "pelvis", "chest")).toThrow('"pelvis" can\'t be under "chest": that one is under it.');
    expect(() => setParent(m, "belly", "belly")).toThrow();
    expect(() => removeBone(m, "chest")).toThrow('"chest" can\'t go: animation thrust, scene.json name it.');
    expect(() => removeBone(m, "root")).toThrow();
    m = addBone(m, "knee", "tip", 1000, 900);
    m = setCircle(m, "tip", { x: 1100, y: 400, r: 50, s: null });
    m = removeBone(m, "tip");
    expect(m.bones.map((b) => b.name)).toEqual(["root", "pelvis", "belly", "chest", "knee"]);
    expect(at(m, "knee").parent).toBe("belly");                                // its children move up
    expect(m.skin.map((c) => c.bone)).toEqual(["root", "chest"]);             // its circle goes with it
    const locked = { ...model(), locked: "bones with a rotation (x)" };
    expect(() => moveBone(locked, "chest", 1, 1)).toThrow("bones with a rotation (x)");
  });

  it("names", () => {
    const m = model();
    expect(nameProblem(m, "knee_2")).toBe("");
    expect(nameProblem(m, "")).toBe("A bone needs a name.");
    for (const n of ["грудь", "two words", "Big", "9lives"]) {
      expect(nameProblem(m, n)).toBe(`"${n}" can't be a bone's name: a to z, 0 to 9 and _, starting with a letter.`);
    }
    expect(nameProblem(m, "chest")).toBe('There is a bone "chest" already.');
    expect(() => addBone(m, "грудь", "root", 1, 1)).toThrow();
    expect(m.bones.length).toBe(4);                                            // nothing changed
  });

  it("whole_pixels", () => {
    let m = moveBone(model(), "belly", 10.6, 20.4);
    expect([at(m, "belly").px, at(m, "belly").py]).toEqual([11, 20]);
    m = setCircle(m, "belly", { x: 5.5, y: 6.4, r: 0.2, s: 2 });
    expect(m.skin[2]).toEqual({ bone: "belly", x: 6, y: 6, r: 1, s: 2 });     // a radius is at least 1
  });

  it("hit_prefers_bones_then_handles", () => {
    const m = model();
    expect(hit(m, 1562, 602, 1)).toEqual({ kind: "bone", name: "pelvis" });
    expect(hit(m, 642, 500, 1)).toEqual({ kind: "centre", bone: "root" });
    expect(hit(m, 640 + 330, 501, 1)).toEqual({ kind: "edge", bone: "root" });
    expect(hit(m, 100, 1000, 1)).toBeNull();
    expect(hit(m, 1575, 600, 0.5)).toEqual({ kind: "bone", name: "pelvis" });  // zoomed out: a wider reach
  });

  it("fit_keeps_the_aspect", () => {
    expect(fit(1920, 1080, 960, 960)).toEqual({ scale: 0.5, dx: 0, dy: 210 });
    expect(fit(1000, 2000, 500, 500)).toEqual({ scale: 0.25, dx: 125, dy: 0 });
  });

  it("blank_canvas_without_a_picture", () => {
    expect(pictureNote(null, true, null, [1920, 1080])).toBe("This rig has no picture yet: choose one.");
    expect(pictureNote({ game: "images/a.png" }, false, null, [1920, 1080]))
      .toBe("Choose the game in the toolbar to see the rig's picture (the game's images/a.png).");
    expect(pictureNote({ game: "images/a.png" }, true, [1280, 720], [1920, 1080]))
      .toBe("The picture is 1280 x 720, the skin says 1920 x 1080: the bones may sit wrong.");
    expect(pictureNote({ game: "images/a.png" }, true, [1920, 1080], [1920, 1080])).toBe("");
  });
});

describe("review fixes", () => {
  it("a_new_bone_can_be_named_a_saved_one_keeps_its_name", async () => {
    const { renameBone } = await import("./rig");
    let m = addBone(model(), "bone1", "chest", 1100, 400);
    m = addBone(m, "bone2", "bone1", 1000, 380);
    m = setCircle(m, "bone1", { x: 1100, y: 400, r: 40, s: null });
    const saved = model().bones.map((b) => b.name);
    m = renameBone(m, "bone1", "elbow", saved);
    expect(m.bones.map((b) => b.name)).toEqual(["root", "pelvis", "belly", "chest", "elbow", "bone2"]);
    expect(at(m, "bone2").parent).toBe("elbow");
    expect(m.skin.map((c) => c.bone)).toEqual(["root", "chest", "elbow"]);
    expect(() => renameBone(m, "chest", "torso", saved)).toThrow('"chest" is in the rig\'s files: its name stays (scene.json and scripts may name it).');
    expect(() => renameBone(m, "bone2", "two words", saved)).toThrow();
    expect(() => renameBone(m, "bone2", "elbow", saved)).toThrow('There is a bone "elbow" already.');
  });

  it("a_click_isnt_a_drag", async () => {
    const { dragStarted } = await import("./rig");
    expect(dragStarted(1, 1)).toBe(false);
    expect(dragStarted(2, -2)).toBe(false);
    expect(dragStarted(3, 0)).toBe(true);
  });

  it("rig_edits_survive_leaving_the_section", async () => {
    const { rigState, rigDirty } = await import("./rigstate");
    const { get } = await import("svelte/store");
    rigState.set({ folder: "C:/r", model: model(), saved: JSON.stringify(model()), picture: null, savedPicture: "null",
                   errors: [], sceneFiles: null });
    expect(get(rigDirty)).toBe(false);
    const again = (await import("./rigstate")).rigState;                       // the section shown again
    again.update((s) => ({ ...s, model: moveBone(s.model!, "belly", 1, 1) }));
    expect(get(rigDirty)).toBe(true);
    again.update((s) => ({ ...s, saved: JSON.stringify(s.model) }));
    expect(get(rigDirty)).toBe(false);
  });
});

describe("preview", () => {
  it("preview_note", async () => {
    const { previewNote } = await import("./rig");
    expect(previewNote({ errors: ["the skin has 25 bones, 24 at most"] }, "thrust"))
      .toBe("The kit refuses this rig: the skin has 25 bones, 24 at most");
    const still = { errors: [], skeleton: { bones: [{ name: "root" }], animations: { still: { bones: { root: { translate: [{ time: 0, x: 0, y: 0 }] } } } } } };
    expect(previewNote(still, "still")).toBe("This animation doesn't move (0 s): 0.9.12 makes motion.");
    const moving = { errors: [], skeleton: { bones: [{ name: "root" }], animations: { thrust: { bones: { root: { translate: [{ time: 0, x: 0, y: 0 }, { time: 0.8, x: 5, y: 0 }] } } } } } };
    expect(previewNote(moving, "thrust")).toBe("");
  });

  it("deep_mark", async () => {
    const { deepMark } = await import("./rig");
    expect(deepMark(0.6, 0.8)).toBeCloseTo(0.75, 12);
    expect(deepMark(1.0, 0.8)).toBeCloseTo(0.25, 12);
    expect(deepMark(0, 0.8)).toBe(0);
    expect(deepMark(0.4, 0)).toBeNull();
  });
});

describe("rotations review fix", () => {
  it("a_turned_bone_s_children_keep_their_moves", () => {
    const m: RigModel = {
      ...model(),
      bones: [
        { name: "root", parent: null, px: 960, py: 540, used: [] },
        { name: "turn", parent: "root", px: 1000, py: 500, used: [], rotation: 30 },
        { name: "chest", parent: "turn", px: 1200, py: 540, used: [] },
        { name: "tip", parent: "chest", px: 1250, py: 500, used: [] },
        { name: "other", parent: "root", px: 900, py: 500, used: [] },
      ],
      motion: { notes: [], animations: [{ name: "a", length: 0.8, made: "keys", per_stroke: null, used: [], generators: null,
        keys: { tip: { translate: [{ time: 0, x: 0, y: 0, stepped: false }, { time: 0.4, x: 5, y: 0, stepped: false }] } } }] },
    };
    expect(() => removeBone(m, "turn")).toThrow('"turn" can\'t go: it has a rotation, and tip moves under it (its moves would turn).');
    expect(() => setParent(m, "chest", "other")).toThrow('"chest" can\'t go under "other": tip moves in its turned frame (30 degrees, not 0).');
    expect(setParent(m, "other", "turn").bones.find((b) => b.name === "other")!.parent).toBe("turn");   // nothing under it moves
  });
});

describe("keptSelection", () => {
  // 1.2.1: an undo that takes a bone away leaves nothing selected (it said "There is no bone" again and again)
  it("keeps a bone that is still there, and lets go of one that isn't", () => {
    const m = model();
    const name = m.bones[0].name;
    expect(keptSelection(m, name)).toBe(name);
    expect(keptSelection(m, "bone2")).toBe(null);
    expect(keptSelection(null, name)).toBe(null);
    expect(keptSelection(m, null)).toBe(null);
  });
});
