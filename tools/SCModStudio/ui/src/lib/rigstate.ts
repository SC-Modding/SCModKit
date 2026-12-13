// The rig being edited, kept outside the Rigs section: leaving the section (another section, New) keeps the edits,
// and the window's close guard knows whether they are saved. The Preview's settings and clock are kept the same way.
import { derived, writable } from "svelte/store";

import { Clock } from "./clock";
import { History } from "./history";
import type { SceneInfo } from "./api";
import type { Picture, RigModel } from "./rig";

export interface RigState {
  folder: string;
  model: RigModel | null;
  saved: string;           // the model as opened or last saved (JSON)
  picture: Picture | null;
  savedPicture: string;    // the picture's path as opened or last saved (JSON)
  errors: string[];
  sceneFiles: string | null;
  /** (1.4.5) the scene's layers as written (Cut it out's pictures, Check the rig), none without a scene.json */
  scene?: SceneInfo | null;
}

export const rigState = writable<RigState>({ folder: "", model: null, saved: "", picture: null, savedPicture: "",
                                             errors: [], sceneFiles: null });

/** The rig's undo and redo (1.2.1), kept here too: leaving the section and coming back keeps them. */
export const rigHistory = new History<{ model: RigModel | null; picture: Picture | null }>();

export const rigDirty = derived(rigState, (s) =>
  !!s.model && (JSON.stringify(s.model) !== s.saved || JSON.stringify(s.picture) !== s.savedPicture));

/** The Preview's settings and its clock, kept too: leaving the section and coming back plays on where it was. */
export interface PreviewLook {
  view: "edit" | "preview" | "motion";
  anim: string | null;     // null: the scene's own (scene.json's "anim"), else the skeleton's first
  tier: string;
  period: number;          // seconds a stroke
  speed: number;           // percent
  force: number;           // percent
  bones: boolean;
}

export const previewLook = writable<PreviewLook>({ view: "edit", anim: null, tier: "high", period: 0.8, speed: 100,
                                                   force: 100, bones: true });

export const previewClock = new Clock(0.8);

/** The Preview's settings when another rig opens: back to Edit, and its own animation (one chosen on the last rig
 *  doesn't carry over to a rig that has one of that name). */
export function lookForAnotherRig(look: PreviewLook): PreviewLook {
  return { ...look, view: "edit", anim: null };
}
