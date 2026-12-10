// The Rigs page's plain warnings (1.3), with their fixes: only bones some animation moves are checked (a bone nothing
// moves can't go wrong). Picked against SC Motion's shipped rigs, which look right in the game and raise none, and a
// newcomer's first rig, which raised both (fixtures/rig_models.json).
import { movedBones, shares } from "./reach";
import type { Circle, RigModel } from "./rig";

export interface RigWarning {
  kind: "tiny" | "body_all";
  bones: string[];
  text: string;
  fix: "place_again" | "make_room";
}

const TINY = 20;                 // a moved bone's circle under this (px) moves a dot
const BODY_ALL = 0.9;            // the first circle at this share of the picture's larger side covers it all
const WEAK = 0.6;                // a moved bone owning under this at its centre is held by the body
const MIN_R = 20;                // Make room never shrinks a circle under this

function own(m: RigModel, bone: string): number {
  const c = m.skin.find((s) => s.bone === bone);
  if (!c) return 0;
  return shares(m, m.skin.map((s) => s.bone), c.x, c.y)[bone] ?? 0;
}

/** The warnings for this rig, in a steady order: tiny circles in skin order, then the body's. */
export function rigWarnings(m: RigModel): RigWarning[] {
  // painted bones (1.3 C) are left out: their paint is their reach, their circle a token one
  const painted = (bone: string) => (m.dabs?.[bone]?.length ?? 0) > 0;
  const moved = new Set([...movedBones(m)].filter((b) => !painted(b)));
  const out: RigWarning[] = [];
  m.skin.forEach((c, i) => {
    if (i > 0 && moved.has(c.bone) && c.r < TINY) {
      out.push({ kind: "tiny", bones: [c.bone], fix: "place_again",
                 text: `${c.bone}'s reach circle covers almost nothing (${Math.round(c.r)} px): it moves a dot. `
                   + "Place it again from its joint to the tip of its part." });
    }
  });
  const first = m.skin[0];
  if (first && !painted(first.bone) && first.r >= BODY_ALL * Math.max(...m.size)) {
    const weak = m.skin.slice(1).filter((c) => moved.has(c.bone) && own(m, c.bone) < WEAK).map((c) => c.bone);
    if (weak.length) {
      out.push({ kind: "body_all", bones: weak, fix: "make_room",
                 text: `The body bone covers the whole picture, so it holds ${weak.join(" and ")} still.` });
    }
  }
  return out;
}

/** Shrinks the other circles that keep each of `bones` under `target` at its own centre (the strongest there first,
 *  each as little as needed, never under 20 px). The same model when nothing needs it. */
export function makeRoom(m: RigModel, bones: string[], target = 0.8): RigModel {
  let skin: Circle[] = m.skin;
  const now = (): RigModel => ({ ...m, skin });
  for (const bone of bones) {
    const c = skin.find((s) => s.bone === bone);
    if (!c) continue;
    const kept = skin;                                       // put back if no shrinking gives it its part
    const others = skin.filter((s) => s.bone !== bone)
      .map((s) => ({ s, w: Math.exp(-((c.x - s.x) ** 2 + (c.y - s.y) ** 2) / (s.r * s.r)) * (s.s ?? 1) }))
      .sort((a, b) => b.w - a.w);
    for (const { s } of others) {
      if (own(now(), bone) >= target) break;
      const with_ = (r: number) => skin.map((x) => (x.bone === s.bone ? { ...x, r } : x));
      if (s.r <= MIN_R) continue;
      // the largest radius (to a pixel) that gives the bone its target, or the smallest allowed
      let lo = MIN_R, hi = s.r;
      skin = with_(lo);
      if (own(now(), bone) < target) {                     // even at its smallest it doesn't help: as it was
        skin = with_(s.r);
        continue;
      }
      while (hi - lo > 1) {
        const mid = (lo + hi) / 2;
        skin = with_(mid);
        if (own(now(), bone) >= target) lo = mid;
        else hi = mid;
      }
      skin = with_(Math.floor(lo));
    }
    if (own(now(), bone) < target) skin = kept;              // can't be given its part: nothing shrunk for it
  }
  return skin === m.skin ? m : now();
}
