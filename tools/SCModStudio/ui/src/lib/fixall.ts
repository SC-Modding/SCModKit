// Fix all (1.3 C): every fix Check the rig can make, in one model (one undo step), and what it did. A tiny circle's
// bone is placed again from a guessed joint: a newcomer puts the pivot at the tip of the part, so the joint is taken
// 70% of the way from it toward its parent's pivot (on the Testing rig that lands within about 20 px of the real
// shoulders); then room is made for the bones the body holds. Painted bones raise no warning (rigcheck.ts).
import { placeAgain, type RigModel } from "./rig";
import { makeRoom, rigWarnings } from "./rigcheck";

const JOINT = 0.7;

export function fixAll(m: RigModel): { model: RigModel; done: string[] } {
  let next = m;
  const done: string[] = [];
  for (const w of rigWarnings(m)) {
    if (w.kind !== "tiny") continue;
    const name = w.bones[0];
    const b = next.bones.find((x) => x.name === name);
    const p = b?.parent ? next.bones.find((x) => x.name === b.parent) : undefined;
    if (!b || !p) continue;
    const from: [number, number] = [b.px + JOINT * (p.px - b.px), b.py + JOINT * (p.py - b.py)];
    next = placeAgain(next, name, from, [b.px, b.py]).model;
    done.push(`placed ${name} again`);
  }
  for (const w of rigWarnings(next)) {
    if (w.kind !== "body_all") continue;
    const roomy = makeRoom(next, w.bones);
    if (roomy !== next) {
      next = roomy;
      done.push(`made room for ${w.bones.join(" and ")}`);
    }
  }
  return done.length ? { model: next, done } : { model: m, done: [] };
}

/** The note after Fix all. */
export function fixAllNote(done: string[]): string {
  return `Fix all: ${done.join(", ")}. Check them in What moves.`;
}
