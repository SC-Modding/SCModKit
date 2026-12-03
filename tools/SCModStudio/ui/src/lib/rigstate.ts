// The rig being edited, kept outside the Rigs section: leaving the section (another section, New) keeps the edits,
// and the window's close guard knows whether they are saved.
import { derived, writable } from "svelte/store";

import type { Picture, RigModel } from "./rig";

export interface RigState {
  folder: string;
  model: RigModel | null;
  saved: string;           // the model as opened or last saved (JSON)
  picture: Picture | null;
  savedPicture: string;    // the picture's path as opened or last saved (JSON)
  errors: string[];
  sceneFiles: string | null;
}

export const rigState = writable<RigState>({ folder: "", model: null, saved: "", picture: null, savedPicture: "",
                                             errors: [], sceneFiles: null });

export const rigDirty = derived(rigState, (s) =>
  !!s.model && (JSON.stringify(s.model) !== s.saved || JSON.stringify(s.picture) !== s.savedPicture));
