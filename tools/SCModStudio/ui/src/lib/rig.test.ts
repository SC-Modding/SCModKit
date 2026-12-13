// The Rigs section's model without a window: bones added, moved, re-parented and removed, the names a bone may
// have, whole pixels, what a click hits, the picture's fit, and what the canvas says without its picture.
import { describe, expect, it } from "vitest";

import { readFileSync } from "node:fs";
import { addBone, addBoneDragged, fit, hit, keptSelection, moveBone, nameProblem, pictureNote, placeAgain, removeBone,
         setCircle, setParent, stillPlacing, visibleBox, addGesture, addEnded, setFloor, setPin, type RigModel } from "./rig";
import { shares } from "./reach";
import { rigWarnings } from "./rigcheck";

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

// 1.3: adding a bone by dragging from the joint to the tip, and placing a bone again the same way
describe("addBoneDragged", () => {
  const body = (): RigModel => ({ size: [1920, 1080], root_floor: null, pin: {}, locked: null,
    bones: [{ name: "root", parent: null, px: 800, py: 330, used: [] }],
    skin: [{ bone: "root", x: 800, y: 330, r: 280, s: null }] });
  const ownAt = (m: RigModel, b: string) => {
    const c = m.skin.find((s) => s.bone === b)!;
    return shares(m, m.skin.map((s) => s.bone), c.x, c.y)[b];
  };

  it("puts the pivot at the joint, the circle along the part, the body as parent, and makes room", () => {
    const r = addBoneDragged(body(), "arm", [725, 237], [530, 147]);
    expect(at(r.model, "arm")).toMatchObject({ parent: "root", px: 725, py: 237 });
    expect(r.model.skin.find((c) => c.bone === "arm")).toEqual({ bone: "arm", x: 628, y: 192, r: 107, s: null });
    expect(ownAt(r.model, "arm")).toBeGreaterThanOrEqual(0.8);
    expect(r.madeRoom).toEqual(["root"]);
  });

  it("gives the second arm the body as parent, never the first arm", () => {
    const one = addBoneDragged(body(), "arm_l", [725, 237], [530, 147]).model;
    const two = addBoneDragged(one, "arm_r", [885, 237], [1090, 147]).model;
    expect(at(two, "arm_r").parent).toBe("root");
  });

  it("takes a click (under 8 px) as a bone with a 40 px circle at it", () => {
    const r = addBoneDragged(body(), "dot", [700, 300], [702, 302]);
    expect(r.model.skin.find((c) => c.bone === "dot")).toEqual({ bone: "dot", x: 700, y: 300, r: 40, s: null });
  });

  it("keeps a drag that leaves the picture inside it", () => {
    const r = addBoneDragged(body(), "leg", [700, 900], [-50, 2000]);
    const b = at(r.model, "leg"), c = r.model.skin.find((s) => s.bone === "leg")!;
    for (const [x, y] of [[b.px, b.py], [c.x, c.y]]) {
      expect(x).toBeGreaterThanOrEqual(0);
      expect(x).toBeLessThanOrEqual(1920);
      expect(y).toBeGreaterThanOrEqual(0);
      expect(y).toBeLessThanOrEqual(1080);
    }
  });

  it("changes the new bone and the body's circle in one model: one undo step", () => {
    const before = body();
    const r = addBoneDragged(before, "arm", [725, 237], [530, 147]);
    expect(r.model.bones.length).toBe(before.bones.length + 1);
    expect(r.model.skin[0].r).toBeLessThan(before.skin[0].r);
    expect(before.skin[0].r).toBe(280);                    // the model before is left as it was
  });
});

describe("placeAgain", () => {
  const fx = JSON.parse(readFileSync(new URL("./fixtures/rig_models.json", import.meta.url), "utf-8"));

  it("re-places a bone's pivot and circle by the drag, keeping its parent", () => {
    const m = fx.testing_before as RigModel;
    const r = placeAgain(m, "bone2", [725, 237], [530, 147]);
    expect(at(r.model, "bone2")).toMatchObject({ parent: "root", px: 725, py: 237 });
    expect(r.model.skin.find((c) => c.bone === "bone2")!.r).toBe(107);
    expect(rigWarnings(r.model).some((w) => w.kind === "tiny" && w.bones[0] === "bone2")).toBe(false);
  });
});

describe("visibleBox", () => {
  it("finds the part of a picture that shows (1.3: a new rig starts on the figure)", () => {
    const w = 100, h = 50, alpha = new Uint8ClampedArray(w * h * 4);
    for (let y = 10; y < 20; y++) for (let x = 20; x < 40; x++) alpha[(y * w + x) * 4 + 3] = 255;
    const box = visibleBox(alpha, w, h, 4)!;
    expect(box[0]).toBeLessThanOrEqual(20);
    expect(box[1]).toBeLessThanOrEqual(10);
    expect(box[2]).toBeGreaterThanOrEqual(39);
    expect(box[3]).toBeGreaterThanOrEqual(19);
    expect(box[0]).toBeGreaterThan(20 - 4);
    expect(box[2]).toBeLessThan(40 + 4);
  });

  it("is nothing for a picture with nothing showing", () => {
    expect(visibleBox(new Uint8ClampedArray(10 * 10 * 4), 10, 10)).toBe(null);
  });
});

describe("the Add drag's fixes from the review", () => {
  it("a press on a bone that drags away still adds; a click on one picks it", () => {
    expect(addGesture([0, 0], [3, 3], "root")).toBe("select");
    expect(addGesture([0, 0], [60, 0], "root")).toBe("add");
    expect(addGesture([0, 0], [3, 3], null)).toBe("add");
  });

  it("says when the drag was only a click (for its hint)", () => {
    const m: RigModel = { size: [1920, 1080], root_floor: null, pin: {}, locked: null,
      bones: [{ name: "root", parent: null, px: 800, py: 330, used: [] }],
      skin: [{ bone: "root", x: 800, y: 330, r: 280, s: null }] };
    expect(addBoneDragged(m, "a", [700, 300], [702, 301]).clicked).toBe(true);
    expect(addBoneDragged(m, "b", [700, 300], [600, 300]).clicked).toBe(false);
  });

  it("lets go of a bone being placed again once the tool, the rig or the bone changes", () => {
    const m = model();
    expect(stillPlacing(m, "chest", "add")).toBe("chest");
    expect(stillPlacing(m, "chest", "move")).toBe(null);
    expect(stillPlacing(m, "gone", "add")).toBe(null);
    expect(stillPlacing(null, "chest", "add")).toBe(null);
  });
});

describe("paint and dabs follow their bone (1.3 C)", () => {
  it("rename_moves_them_remove_drops_them", async () => {
    const { renameBone, removeCircle } = await import("./rig");
    let m = addBone(model(), "bone1", "chest", 1100, 400);
    m = setCircle(m, "bone1", { x: 1100, y: 400, r: 40, s: 0.001 });
    m = { ...m, dabs: { bone1: [[1100, 400, 40, 20]] }, paint: { bone1: "AAAA" } };
    const r = renameBone(m, "bone1", "sleeve", model().bones.map((b) => b.name));
    expect(r.dabs).toEqual({ sleeve: [[1100, 400, 40, 20]] });
    expect(r.paint).toEqual({ sleeve: "AAAA" });
    const gone = removeBone(r, "sleeve");
    expect(gone.dabs).toEqual({});
    expect(gone.paint).toEqual({});
    const noCircle = removeCircle(r, "sleeve");
    expect(noCircle.dabs).toEqual({});
    expect(noCircle.paint).toEqual({});
  });
});

const HERO = "images/scenes/rite/hero_0.png";
const LEGS = "images/scenes/rite/legs_1.png";

describe("a cut follows its bone (stage 2, 1.4.5's form)", () => {
  it("test_cut_follows_rename_and_goes_with_painting", async () => {
    const { renameBone, removeCircle, cutsToSave } = await import("./rig");
    let m = addBone(model(), "bone1", "chest", 1100, 400);
    m = setCircle(m, "bone1", { x: 1100, y: 400, r: 40, s: 0.001 });
    m = { ...m, paint: { bone1: "AAAA" },
          cuts: { bones: { bone1: {} }, fills: { [HERO]: { bone1: { fill: "fill/hero_0/bone1.png", at: [1000, 300] } } },
                  skip: [LEGS] } };
    const r = renameBone(m, "bone1", "sleeve", model().bones.map((b) => b.name));
    expect(r.cuts).toEqual({ bones: { sleeve: {} }, fills: { [HERO]: { sleeve: { fill: "fill/hero_0/bone1.png", at: [1000, 300] } } },
                             skip: [LEGS] });                                    // the path as written
    expect(cutsToSave(r)).toEqual(r.cuts);
    expect(cutsToSave({ ...r, paint: {} })).toBeUndefined();                    // erased to nothing: the cut goes
    expect(removeBone(r, "sleeve").cuts).toEqual({ bones: {}, fills: { [HERO]: {} }, skip: [LEGS] });
    expect(cutsToSave(removeCircle(r, "sleeve"))).toBeUndefined();               // no circle: can't be cut
    const first = { ...r, paint: { ...r.paint, root: "AAAA" }, cuts: { ...r.cuts!, bones: { ...r.cuts!.bones, root: {} } } };
    expect(Object.keys(cutsToSave(first)!.bones!)).toEqual(["sleeve"]);           // the first bone holds the rest
    expect(cutsToSave(model())).toBeUndefined();
    const { paint: _, ...unread } = r;                                            // paintings not read yet: the files'
    expect(cutsToSave({ ...unread, painted: ["sleeve"] })).toEqual(r.cuts);
    // a fill of a bone no longer cut, an empty picture's fills, an empty skip: not saved
    const loose = { ...r, cuts: { bones: { sleeve: {} }, fills: { [HERO]: { gone: { fill: "fill/hero_0/gone.png", at: [0, 0] as [number, number] } } }, skip: [] } };
    expect(cutsToSave(loose)).toEqual({ bones: { sleeve: {} } });
  });
});

describe("setCutEntry (a picture's fill lands on the model as it is now)", () => {
  it("cuts a bone, sets or clears one picture's fill, and keeps every other change", async () => {
    const { setCutEntry, cutEntry } = await import("./rig");
    const m = { ...model(), cuts: { bones: { chest: {} } }, root_floor: 0.5 };
    const out = setCutEntry(m, LEGS, "belly", { fill: "fill/legs_1/belly.png", at: [1, 2] });
    expect(out.cuts).toEqual({ bones: { chest: {}, belly: {} }, fills: { [LEGS]: { belly: { fill: "fill/legs_1/belly.png", at: [1, 2] } } } });
    expect(out.root_floor).toBe(0.5);
    expect(cutEntry(out, LEGS, "belly")).toEqual({ fill: "fill/legs_1/belly.png", at: [1, 2] });
    expect(cutEntry(out, HERO, "belly")).toEqual({});                              // cut, the built-in fill there
    expect(cutEntry(out, HERO, "arm")).toBeNull();                                 // not cut
    expect(setCutEntry(out, LEGS, "belly", {}).cuts).toEqual({ bones: { chest: {}, belly: {} }, fills: { [LEGS]: {} } });
    expect(setCutEntry(out, LEGS, "belly", null).cuts).toEqual({ bones: { chest: {} }, fills: { [LEGS]: {} } });   // not cut at all
    expect(setCutEntry(model(), HERO, "chest", {}).cuts).toEqual({ bones: { chest: {} } });
  });

  it("setSkip leaves a picture uncut, or cut again", async () => {
    const { setSkip } = await import("./rig");
    const m = { ...model(), cuts: { bones: { chest: {} } } };
    const out = setSkip(m, LEGS, true);
    expect(out.cuts).toEqual({ bones: { chest: {} }, skip: [LEGS] });
    expect(setSkip(out, LEGS, true).cuts!.skip).toEqual([LEGS]);
    expect(setSkip(out, LEGS, false).cuts).toEqual({ bones: { chest: {} }, skip: [] });
  });
});

describe("fillPath (a fill per picture, never over one another cut names)", () => {
  it("keeps a cut's own file, else the picture's folder and the bone, else a free one", async () => {
    const { fillPath } = await import("./rig");
    const m = { ...model(), cuts: { bones: { sleeve: {}, chest: {} },
                                    fills: { [HERO]: { sleeve: { fill: "fill/hero_0/bone3.png", at: [1, 2] as [number, number] } } } } };
    expect(fillPath(m, HERO, "sleeve")).toBe("fill/hero_0/bone3.png");          // renamed: its own file, as written
    expect(fillPath(m, HERO, "chest")).toBe("fill/hero_0/chest.png");
    expect(fillPath(m, HERO, "bone3")).toBe("fill/hero_0/bone3_2.png");         // the name another cut still uses
    expect(fillPath(m, LEGS, "chest")).toBe("fill/legs_1/chest.png");
    const odd = { ...m, cuts: { bones: { chest: {} }, fills: { [HERO]: { chest: { fill: "art/x.png", at: [0, 0] as [number, number] } } } } };
    expect(fillPath(odd, HERO, "chest")).toBe("fill/hero_0/chest.png");         // a hand-written path elsewhere: not written over
  });

  it("pictureKey: the file's name, safe, and the folder's in front on a clash", async () => {
    const { pictureKey } = await import("./rig");
    expect(pictureKey("images/scenes/rite/legs_1.png", [])).toBe("legs_1");
    expect(pictureKey("a/legs_1.png", ["a/legs_1.png", "b/legs_1.png"])).toBe("a_legs_1");
    expect(pictureKey("pic.png", ["pic.png"])).toBe("pic");
    expect(pictureKey("images/Body-Main 2.webp", [])).toBe("body_main_2");
    expect(pictureKey("images/2.png", [])).toBe("p_2");                          // a letter first, as a fill name needs
  });
});

// 1.4.5 part 2: the cut as named pieces in drawing order
describe("pieces in the model", () => {
  const ART = { [HERO]: { file: "art/hero_0/arm.png", at: [10, 20] as [number, number] } };
  async function piecesModel(): Promise<RigModel> {
    let m = addBone(model(), "arm", "chest", 1100, 400);
    m = setCircle(m, "arm", { x: 1100, y: 400, r: 40, s: null });
    return { ...m, paint: { arm: "AAAA", chest: "AAAA" },
             cuts: { pieces: [{ name: "torso", shape: "piece/torso.png" }, { name: "arm", bone: "arm", art: ART }],
                     fills: { [HERO]: { arm: { fill: "fill/hero_0/arm.png", at: [1, 2] as [number, number] },
                                        torso: { fill: "fill/hero_0/torso.png", at: [3, 4] as [number, number] } } } } };
  }

  it("pieces moved, set and removed", async () => {
    const { setPiece, removePiece, movePiece, piecesOf, artPath, shapePath } = await import("./rig");
    const m = await piecesModel();
    const names = (x: RigModel) => piecesOf(x).map((p) => p.name);
    const added = setPiece(m, { name: "sleeve", bone: "arm" });
    expect(names(added)).toEqual(["torso", "arm", "sleeve"]);                     // new: at the top
    expect(names(setPiece(added, { name: "torso", shape: "piece/torso2.png" }))).toEqual(["torso", "arm", "sleeve"]);
    expect(piecesOf(setPiece(added, { name: "torso", shape: "piece/torso2.png" }))[0].shape).toBe("piece/torso2.png");
    expect(names(movePiece(added, "sleeve", -1))).toEqual(["torso", "sleeve", "arm"]);
    expect(names(movePiece(added, "sleeve", -9))).toEqual(["sleeve", "torso", "arm"]);   // as far as it goes
    expect(names(movePiece(added, "torso", 1))).toEqual(["arm", "torso", "sleeve"]);
    const gone = removePiece(added, "arm");
    expect(names(gone)).toEqual(["torso", "sleeve"]);
    expect(gone.cuts!.fills).toEqual({ [HERO]: { torso: { fill: "fill/hero_0/torso.png", at: [3, 4] } } });
    expect(m.cuts!.pieces!.length).toBe(2);                                         // the model given is left as it was
    expect(shapePath("torso")).toBe("piece/torso.png");
    expect(artPath(m, HERO, "arm")).toBe("art/hero_0/arm.png");                    // its own file
    expect(artPath(m, LEGS, "arm")).toBe("art/legs_1/arm.png");
    expect(artPath(m, HERO, "torso")).toBe("art/hero_0/torso.png");
    // a picture named like the folders under a rig gets its key made safe
    expect(artPath(m, "images/piece.png", "arm")).toBe("art/p_piece/arm.png");
  });

  it("a cut bone is the piece of its name", async () => {
    const { setCutEntry, cutEntry, piecesOf } = await import("./rig");
    const m = await piecesModel();
    expect(cutEntry(m, HERO, "arm")).toEqual({ fill: "fill/hero_0/arm.png", at: [1, 2] });
    expect(cutEntry(m, LEGS, "arm")).toEqual({});
    expect(cutEntry(m, HERO, "chest")).toBeNull();
    const cut = setCutEntry(m, LEGS, "chest", { fill: "fill/legs_1/chest.png", at: [5, 6] });
    expect(piecesOf(cut).map((p) => [p.name, p.bone ?? null])).toEqual([["torso", null], ["arm", "arm"], ["chest", "chest"]]);
    expect(cut.cuts!.fills![LEGS]).toEqual({ chest: { fill: "fill/legs_1/chest.png", at: [5, 6] } });
    expect(piecesOf(setCutEntry(cut, LEGS, "arm", null)).map((p) => p.name)).toEqual(["torso", "chest"]);
    expect(piecesOf(setCutEntry(m, HERO, "arm", {}))[1]).toEqual({ name: "arm", bone: "arm", art: ART });   // kept as it was
    // a part 1 model: its cut bones are pieces of their names, in the skin's order
    const old = { ...model(), skin: [...model().skin, { bone: "belly", x: 1400, y: 560, r: 60, s: null }],
                  cuts: { bones: { belly: {}, chest: {} } } };
    expect(piecesOf(old).map((p) => [p.name, p.bone])).toEqual([["chest", "chest"], ["belly", "belly"]]);   // skin order
  });

  it("cutsToSave writes pieces in order", async () => {
    const { cutsToSave, setPiece, removeCircle } = await import("./rig");
    const m = await piecesModel();
    expect(cutsToSave(m)).toEqual({
      pieces: [{ name: "torso", shape: "piece/torso.png" }, { name: "arm", bone: "arm", art: ART }],
      fills: { [HERO]: { arm: { fill: "fill/hero_0/arm.png", at: [1, 2] }, torso: { fill: "fill/hero_0/torso.png", at: [3, 4] } } } });
    // pieces the kit would leave out aren't written, nor their fills: no circle, the first bone, no bone nor shape
    let x = setPiece(setPiece(setPiece(m, { name: "loose" }), { name: "body", bone: "root" }), { name: "leg", bone: "nope" });
    expect(cutsToSave(x)!.pieces!.map((p) => p.name)).toEqual(["torso", "arm"]);
    x = removeCircle(m, "arm");
    expect(cutsToSave(x)).toEqual({ pieces: [{ name: "torso", shape: "piece/torso.png" }],
                                    fills: { [HERO]: { torso: { fill: "fill/hero_0/torso.png", at: [3, 4] } } } });
    expect(cutsToSave({ ...m, cuts: { pieces: [] } })).toBeUndefined();
  });

  it("a bone renamed or removed carries its pieces", async () => {
    const { renameBone, piecesOf } = await import("./rig");
    const m = await piecesModel();
    const r = renameBone(m, "arm", "limb", model().bones.map((b) => b.name));
    expect(piecesOf(r)).toEqual([{ name: "torso", shape: "piece/torso.png" }, { name: "limb", bone: "limb", art: ART }]);
    expect(Object.keys(r.cuts!.fills![HERO]).sort()).toEqual(["limb", "torso"]);
    const gone = removeBone(m, "arm");
    expect(piecesOf(gone).map((p) => p.name)).toEqual(["torso"]);
    expect(gone.cuts!.fills).toEqual({ [HERO]: { torso: { fill: "fill/hero_0/torso.png", at: [3, 4] } } });
  });
});

describe("a scene's places follow their piece (the minors before the release)", () => {
  it("renaming or removing a piece updates or clears sceneAfter", async () => {
    // M7: scene.json's "after" never names a piece the rig doesn't have
    const { removePiece, renameBone, setCircle: circle } = await import("./rig");
    let m = addBone(model(), "arm", "chest", 1100, 400);
    m = circle(m, "arm", { x: 1100, y: 400, r: 40, s: null });
    m = { ...m, paint: { arm: "AAAA" }, sceneAfter: { "1": "arm", "2": "torso", "3": "torso" },
          cuts: { pieces: [{ name: "torso", shape: "piece/torso.png" }, { name: "arm", bone: "arm" }] } };
    expect(removePiece(m, "torso").sceneAfter).toEqual({ "1": "arm" });
    expect(renameBone(m, "arm", "limb", model().bones.map((b) => b.name)).sceneAfter).toEqual({ "1": "limb", "2": "torso", "3": "torso" });
    expect(removeBone(m, "arm").sceneAfter).toEqual({ "2": "torso", "3": "torso" });
  });
});

describe("the minors swept (2026-12-13)", () => {
  // 0.9.10 M6: the floor and pin fields went past the locked check, and only the save refused them
  it("refuses the floor and a pin on a locked rig, as every other edit", () => {
    const locked = { ...model(), locked: "bones with a rotation (x)" };
    expect(() => setFloor(locked, "0.1")).toThrow("bones with a rotation (x)");
    expect(() => setPin(locked, "left", "20")).toThrow("bones with a rotation (x)");
    expect(setFloor(model(), "0.1").root_floor).toBe(0.1);
    expect(setFloor(model(), "").root_floor).toBe(null);
    expect(setPin(model(), "left", "20.4").pin).toEqual({ right: 140, left: 20 });
    expect(setPin(model(), "right", "0").pin).toEqual({});
  });

  // 1.3: a cancelled pointer (onpointercancel) still added a bone
  it("a cancelled Add drag adds nothing and picks nothing", () => {
    expect(addEnded([0, 0], [300, 0], null, true)).toBe("none");
    expect(addEnded([0, 0], [1, 0], "chest", true)).toBe("none");
    expect(addEnded([0, 0], [300, 0], null, false)).toBe("add");
    expect(addEnded([0, 0], [1, 0], "chest", false)).toBe("select");
  });
});
