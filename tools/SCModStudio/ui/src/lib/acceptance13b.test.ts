// Step 1.3 B's acceptance, without a window: on the 1.3 newcomer rig, drag the left arm up, then down; and slide the
// body down then up with Shift: each becomes one pose move, the part's other moves untouched.
import { describe, expect, it } from "vitest";
import { addMove } from "./moves";
import { newAnimation, poseSide, setPose, slidePose, slideSide, useGenerators } from "./motion";
import { dragSlide, dragTurn } from "./posing";
import { addBoneDragged, type RigModel } from "./rig";

function newcomerRig(): RigModel {
  let m: RigModel = { size: [1920, 1080], root_floor: null, pin: {}, locked: null,
                      bones: [{ name: "root", parent: null, px: 824, py: 339, used: [] }],
                      skin: [{ bone: "root", x: 824, y: 339, r: 334, s: null }],
                      motion: { animations: [], notes: [] } };
  m = addBoneDragged(m, "arm_l", [725, 237], [530, 147]).model;
  m = addBoneDragged(m, "arm_r", [885, 237], [1090, 147]).model;
  m = useGenerators(newAnimation(m, "wave"), "wave");
  return addMove(m, "wave", "arm_r", "swing_up", 15);
}

const gens = (m: RigModel) => m.motion!.animations.find((a) => a.name === "wave")!.generators!;

describe("acceptance 1.3 B", () => {
  it("drag the arm up, then down: one pose move with both sides", () => {
    let m = newcomerRig();
    const shoulder: [number, number] = [725, 237];
    const up = dragTurn(shoulder, [530, 147], [560, 60]);
    let side = poseSide(m, "wave", "arm_l", "turn", 0.3);
    expect(side).toBe("up");
    m = setPose(m, "wave", "arm_l", "turn", side, up);
    const down = dragTurn(shoulder, [530, 147], [520, 230]);
    side = poseSide(m, "wave", "arm_l", "turn", 0.3);
    expect(side).toBe("down");
    m = setPose(m, "wave", "arm_l", "turn", side, down);
    const turn = gens(m).arm_l.turn!;
    expect(turn.length).toBe(1);
    expect(turn[0]).toMatchObject({ kind: "pose" });
    const t = turn[0] as { up: number; down: number };
    expect(t.up).toBeGreaterThan(0);                       // the left arm's tip went up: clockwise
    expect(t.down).toBeLessThan(0);
    expect(gens(m).arm_r.turn).toEqual([{ kind: "push", amount: -15, lag: 0 }]);   // the other arm untouched
  });

  it("Shift-slide the body down then up: a pose on each of x and y", () => {
    let m = newcomerRig();
    const [dx1, dy1] = dragSlide([824, 339], [824, 360]);
    expect(slideSide(m, "wave", "root", 0.3)).toBe("up");
    m = slidePose(m, "wave", "root", "up", dx1, dy1);
    expect(slideSide(m, "wave", "root", 0.3)).toBe("down");   // from the y pose: the slide made no x pose
    const [dx2, dy2] = dragSlide([824, 339], [824, 325]);
    m = slidePose(m, "wave", "root", "down", dx2, dy2);
    expect(gens(m).root.x).toBeUndefined();               // a straight slide adds no empty x pose
    expect(gens(m).root.y).toEqual([{ kind: "pose", up: 21, down: -14, lag: 0 }]);
  });
});
