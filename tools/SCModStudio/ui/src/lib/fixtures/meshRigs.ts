// The mesh step's two acceptance rigs, made the Studio's own way (paint.ts's hard brush, paintStroke's dabs): the
// 1.3 video's sleeve repainted hard, and a lock of her hair painted hard to a bone of its own that trails her head.
// Both on the rite's hero picture (by reference: nothing of the game's art here). Test-only.
import { readFileSync } from "node:fs";
import type { Skin } from "../kitrig";
import { toBase64 } from "../masks";
import { paintSize, paintStroke, stroke } from "../paint";
import type { RigModel } from "../rig";

const fx = JSON.parse(readFileSync(new URL("./rig_models.json", import.meta.url), "utf-8"));
const DATA = new URL("../../../../sidecar/tests/data/testing_rig_sleeve/", import.meta.url);

export interface MeshRig { name: string; model: RigModel; skeleton: unknown; anim: string; peak: number;
                           lines: [number, number, number, number][];   // across the painted edge: part end, body end
                           part: string; body: string }                 // the painted part's bone, the body's under it

function paintedWith(m: RigModel, bone: string, strokes: [number, number][][], size: number): RigModel {
  const [pw, ph] = paintSize(m.size[0], m.size[1]);
  const a = new Uint8Array(pw * ph);
  for (const s of strokes) stroke(a, pw, ph, s, size, false, 100);
  return paintStroke(m, bone, a).model;
}

/** The kit's skin.json for a model: circles (strength 1 when left out) and dabs. */
export function skinOf(m: RigModel): Skin {
  return { size: m.size, skin: Object.fromEntries(m.skin.map((c) => [c.bone, [c.x, c.y, c.r, c.s ?? 1]])), dabs: m.dabs ?? {} };
}

/** The sleeve, painted hard with the 1.3 video's strokes; moveup's peak at 0.4 s. Lines from inside the sleeve out
 *  across its inner edge onto her side. */
export function sleeveHard(): MeshRig {
  const base = { ...(fx.testing_sleeve as RigModel), paint: {}, dabs: {} };
  const model = paintedWith(base, "bone3", [[[585, 245], [630, 250], [672, 258]], [[595, 285], [635, 290], [668, 296]],
                                            [[605, 322], [640, 328], [662, 330]]], 90);
  const skeleton = JSON.parse(readFileSync(new URL("skeleton.json", DATA), "utf-8"));
  return { name: "sleeve", model, skeleton, anim: "moveup", peak: 0.4,
           lines: [[640, 258, 790, 258], [640, 292, 790, 292], [640, 322, 790, 322], [600, 330, 600, 420], [630, 340, 630, 430]],
           part: "bone3", body: "root" };
}

/** A lock of her hair at her left cheek, painted hard to `lock`, a child of `head` (at her neck); `nod` turns the
 *  head a little and the lock a little more, later. Peak at 0.2 s. Lines from inside the lock out to her cheek. */
export function hairLock(): MeshRig {
  const s = fx.testing_sleeve as RigModel;
  const bones = [...s.bones, { name: "head", parent: "root", px: 800, py: 215, used: [] },
                 { name: "lock", parent: "head", px: 765, py: 150, used: [] }];
  const base: RigModel = { ...s, bones, paint: {}, dabs: {},
                           skin: [...s.skin, { bone: "head", x: 800, y: 150, r: 90, s: 4 }, { bone: "lock", x: 762, y: 180, r: 20, s: null }] };
  const model = paintedWith(base, "lock", [[[762, 135], [760, 175], [758, 212]]], 30);
  const sk = JSON.parse(readFileSync(new URL("skeleton.json", DATA), "utf-8"));
  // the skeleton's own (Spine) terms: the root at picture (788, 268); head and lock placed as above, y up
  sk.bones.push({ name: "head", parent: "root", x: 12, y: 53 }, { name: "lock", parent: "head", x: -35, y: 65 });
  const keys = (vals: number[]) => vals.map((value, i) => ({ time: i * 0.2, value }));
  sk.animations.nod = { bones: { head: { rotate: keys([0, 6, 0, -6, 0]) }, lock: { rotate: keys([0, 8, 0, -8, 0]) } } };
  return { name: "hair", model, skeleton: sk, anim: "nod", peak: 0.2,
           lines: [[758, 160, 800, 160], [758, 180, 800, 180], [757, 200, 800, 200], [762, 160, 720, 160], [760, 190, 718, 190]],
           part: "lock", body: "head" };
}

/** A painting's bytes as base64 (for a rig written to disk). */
export const paintingText = toBase64;
