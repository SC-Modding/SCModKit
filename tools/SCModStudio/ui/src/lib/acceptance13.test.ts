// 1.3's acceptance, without a window: a newcomer makes the arms of the rite's hero picture swing (a new rig on the
// figure, a drag from each shoulder to its hand, Swing up and down on each), and the newcomer's first rig is fixed by
// its warnings' buttons alone.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { addMove } from "./moves";
import { newAnimation, useGenerators } from "./motion";
import { shares } from "./reach";
import { addBoneDragged, placeAgain, type RigModel } from "./rig";
import { makeRoom, rigWarnings } from "./rigcheck";

const fx = JSON.parse(readFileSync(new URL("./fixtures/rig_models.json", import.meta.url), "utf-8"));

// what new_rig makes for images/scenes/rite/hero_0.png's visible box (490, 52, 1158, 626)
function newRig(): RigModel {
  return { size: [1920, 1080], root_floor: null, pin: {}, locked: null,
           bones: [{ name: "root", parent: null, px: 824, py: 339, used: [] }],
           skin: [{ bone: "root", x: 824, y: 339, r: 334, s: null }],
           motion: { animations: [], notes: [] } };
}

const ownAt = (m: RigModel, bone: string, x: number, y: number) => shares(m, m.skin.map((c) => c.bone), x, y)[bone];

describe("acceptance", () => {
  it("a newcomer's arms swing: drag shoulder to hand, Swing up and down, only the faint reach to warn of", () => {
    let m = newRig();
    m = addBoneDragged(m, "arm_l", [725, 237], [530, 147]).model;
    m = addBoneDragged(m, "arm_r", [885, 237], [1090, 147]).model;
    m = useGenerators(newAnimation(m, "lift"), "lift");
    m = addMove(m, "lift", "arm_l", "swing_up", 15);
    m = addMove(m, "lift", "arm_r", "swing_up", 15);
    // 1.3.1: each arm's soft reach swings her head a little (the 1.3 video's wobble); nothing else to warn of
    const left = rigWarnings(m);
    expect(left.every((w) => w.kind === "faint")).toBe(true);
    expect(left.map((w) => w.bones[0])).toContain("arm_r");
    expect(ownAt(m, "arm_l", 530, 147)).toBeGreaterThanOrEqual(0.6);      // the hands follow their arms
    expect(ownAt(m, "arm_r", 1090, 147)).toBeGreaterThanOrEqual(0.6);
    expect(m.bones.find((b) => b.name === "arm_r")!.parent).toBe("root");
    const g = m.motion!.animations.find((a) => a.name === "lift")!.generators!;
    expect([g.arm_l.turn![0].kind === "push" && g.arm_l.turn![0].amount,
            g.arm_r.turn![0].kind === "push" && g.arm_r.turn![0].amount]).toEqual([15, -15]);   // both lift
  });

  it("the newcomer's first rig is fixed by its buttons: Make room, then Place it again on each arm", () => {
    let m = fx.testing_before as RigModel;
    expect(rigWarnings(m).length).toBe(3);
    m = makeRoom(m, ["bone1", "bone2"]);
    m = placeAgain(m, "bone2", [725, 237], [530, 147]).model;
    m = placeAgain(m, "bone1", [885, 237], [1090, 147]).model;
    expect(rigWarnings(m)).toEqual([]);
  });
});
