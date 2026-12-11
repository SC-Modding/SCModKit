// Fix all (1.3 C): every fix Check the rig can make, in one model (one undo step), and what it did. A tiny circle's
// bone is placed again from a guessed joint: a newcomer puts the pivot at the tip of the part, so the joint is taken
// 70% of the way from it toward its parent's pivot (on the Testing rig that lands within about 20 px of the real
// shoulders); then room is made for the bones the body holds. Painted bones raise no warning (rigcheck.ts).
import { paintStroke, startPaint } from "./paint";
import { placeAgain, type RigModel } from "./rig";
import { faintAreas, makeRoom, rigWarnings, roomToFade } from "./rigcheck";

const JOINT = 0.7;

/** A bone's faint reach (1.3.1) faded: its painting (its circle or dabs made paint first, as a first brush stroke
 *  does) times what's to keep, then painted again (its dabs fitted anew). `painted`: it had no painting before (the
 *  rig then needs kit 1.3.0); `refused`: no room for its dabs (the model as it was). */
export function fadeFaintReach(m: RigModel, bone: string, opaque: Uint8Array | null):
    { model: RigModel; painted: boolean; refused: boolean } {
  if (!roomToFade(m, bone)) return { model: m, painted: false, refused: true };
  const go = faintAreas(m, bone, opaque);
  const alpha = startPaint(m, bone);
  for (let k = 0; k < alpha.length; k++) alpha[k] = Math.round(alpha[k] * (1 - go[k]));
  const r = paintStroke(m, bone, alpha);
  // newly painted: it had neither a painting nor dabs (a painted bone whose painting isn't read yet has its dabs)
  return { model: r.model, painted: !m.paint?.[bone] && !(m.dabs?.[bone]?.length), refused: false };
}

export function fixAll(m: RigModel, opaque: Uint8Array | null = null): { model: RigModel; done: string[]; painted: string[] } {
  let next = m;
  const done: string[] = [];
  for (const w of rigWarnings(m, null, false)) {
    if (w.kind !== "tiny") continue;
    const name = w.bones[0];
    const b = next.bones.find((x) => x.name === name);
    const p = b?.parent ? next.bones.find((x) => x.name === b.parent) : undefined;
    if (!b || !p) continue;
    const from: [number, number] = [b.px + JOINT * (p.px - b.px), b.py + JOINT * (p.py - b.py)];
    next = placeAgain(next, name, from, [b.px, b.py]).model;
    done.push(`placed ${name} again`);
  }
  for (const w of rigWarnings(next, null, false)) {
    if (w.kind !== "body_all") continue;
    const roomy = makeRoom(next, w.bones);
    if (roomy !== next) {
      next = roomy;
      done.push(`made room for ${w.bones.join(" and ")}`);
    }
  }
  const painted: string[] = [];
  for (const w of rigWarnings(next, opaque)) {
    if (w.kind !== "faint" || w.fix !== "fade") continue;
    const r = fadeFaintReach(next, w.bones[0], opaque);
    if (r.refused) continue;
    next = r.model;
    done.push(`faded ${w.bones[0]}'s faint pull`);
    if (r.painted) painted.push(w.bones[0]);
  }
  return done.length ? { model: next, done, painted } : { model: m, done: [], painted: [] };
}

/** The note after Fix all (and the bones it painted that had a circle: the rig then needs kit 1.3.0). */
export function fixAllNote(done: string[], painted: string[] = []): string {
  const more = painted.length ? ` ${painted.join(" and ")} now painted: the rig needs SC Mod Kit 1.3.0 or newer.` : "";
  return `Fix all: ${done.join(", ")}. Check them in What moves.${more}`;
}
