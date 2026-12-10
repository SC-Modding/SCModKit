// Moves by name (1.3): what a newcomer means ("swing the arm up and down") as the generator terms the Motion panel
// already edits, with the direction worked out from where the bone's part is: the line from its pivot to its reach
// circle's centre, on the picture (y down, a turn clockwise positive), never the bone's own rotation.
import { addTerm, setTerm, type Channel, type Term } from "./motion";
import type { RigModel } from "./rig";

export type MoveName = "swing_up" | "swing_side" | "slide" | "bob" | "wobble" | "trail";

export const MOVES: { name: MoveName; label: string; unit: "degrees" | "px" | "none"; amount: number }[] = [
  { name: "swing_up", label: "Swing up and down", unit: "degrees", amount: 15 },
  { name: "swing_side", label: "Swing side to side", unit: "degrees", amount: 15 },
  { name: "slide", label: "Slide", unit: "px", amount: 10 },
  { name: "bob", label: "Bob", unit: "px", amount: 10 },
  { name: "wobble", label: "Wobble", unit: "degrees", amount: 15 },
  { name: "trail", label: "Trail: follows its parent a little late and sways", unit: "none", amount: 0 },
];

const STRAIGHT = Math.tan((20 * Math.PI) / 180);    // within 20 degrees of straight down (or up): "hanging"

// the part's line: pivot to the circle's centre; a circle on the pivot (or none): from the parent's pivot to this one
function line(m: RigModel, bone: string): [number, number] {
  const b = m.bones.find((x) => x.name === bone);
  if (!b) throw new Error(`There is no bone "${bone}".`);
  const c = m.skin.find((x) => x.bone === bone);
  if (c && Math.hypot(c.x - b.px, c.y - b.py) >= 1) return [c.x - b.px, c.y - b.py];
  const p = b.parent ? m.bones.find((x) => x.name === b.parent) : undefined;
  if (p && Math.hypot(b.px - p.px, b.py - p.py) >= 1) return [b.px - p.px, b.py - p.py];
  throw new Error(`${bone}'s pivot is in the middle of what it moves, so it has no direction to swing or slide: `
    + "put its pivot at the joint it bends at (Place it again: drag from the joint to the tip).");
}

/** The sign of a turn that lifts the part's tip (a turn by +a moves the tip by (-y, x) a, y down); for a part hanging
 *  nearly straight, the one that swings it outward, away from the body bone's pivot, so left and right mirror. */
export function swingSign(m: RigModel, bone: string): 1 | -1 {
  const [x, y] = line(m, bone);
  if (Math.abs(x) < Math.abs(y) * STRAIGHT) {
    const b = m.bones.find((q) => q.name === bone)!, root = m.bones[0];
    const outwardLeft = b.px + x < root.px;
    const down = y > 0;
    return outwardLeft === down ? 1 : -1;
  }
  return x < 0 ? 1 : -1;
}

function addOne(m: RigModel, anim: string, bone: string, ch: Channel, term: Term): RigModel {
  const next = addTerm(m, anim, bone, ch, term.kind);
  const a = next.motion!.animations.find((x) => x.name === anim)!;
  const i = (a.generators![bone]![ch] ?? []).length - 1;
  const made = a.generators![bone]![ch]![i];
  return setTerm(next, anim, bone, ch, i, { ...made, ...term } as Term);
}

/** A trail (1.3 C) on the bone's turn: it follows its parent's whole turn a little late, its spring as Wobble's. The
 *  sidecar's words when there's nothing to follow; an animation of keys by hand refuses it as any move. */
function addTrail(m: RigModel, anim: string, bone: string): RigModel {
  const b = m.bones.find((x) => x.name === bone);
  if (!b) throw new Error(`There is no bone "${bone}".`);
  if (!b.parent) throw new Error(`${bone} holds the rest: it has no parent to trail.`);
  const a = m.motion?.animations.find((x) => x.name === anim);
  if (a?.made === "generators" && !(a.generators?.[b.parent]?.turn ?? []).length) {
    throw new Error(`${b.parent} doesn't turn here, so ${bone} has nothing to trail.`);
  }
  return addOne(m, anim, bone, "turn", { kind: "trail", k: 180, c: 11, gain: 1 });
}

/** The move added to the bone in an animation made by generators, as ordinary terms the panel shows and edits. */
export function addMove(m: RigModel, anim: string, bone: string, move: MoveName, amount: number): RigModel {
  if (move === "trail") return addTrail(m, anim, bone);
  if (!(amount > 0)) throw new Error("How far must be more than 0.");
  const sign = move === "bob" ? 1 : swingSign(m, bone);
  switch (move) {
    case "swing_up":
      return addOne(m, anim, bone, "turn", { kind: "push", amount: amount * sign, lag: 0 });
    case "swing_side":
      return addOne(m, anim, bone, "turn", { kind: "push", amount: -amount * sign, lag: 0 });
    case "bob":
      return addOne(m, anim, bone, "y", { kind: "push", amount: -amount, lag: 0 });
    case "slide": {
      const [x, y] = line(m, bone);
      const len = Math.hypot(x, y) || 1;
      const round = (v: number) => Math.round(v * 1000) / 1000;
      const sx = addOne(m, anim, bone, "x", { kind: "push", amount: round((amount * x) / len), lag: 0 });
      return addOne(sx, anim, bone, "y", { kind: "push", amount: round((amount * y) / len), lag: 0 });
    }
    case "wobble":
      return addOne(m, anim, bone, "turn", { kind: "wobble", amount: amount * sign } as Term);
  }
}
