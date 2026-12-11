// The Rigs page's rows as icon buttons (1.3.1: less room, a cleaner page): each button's icon, its name (its
// aria-label: what screen readers say and scripts find it by) and its hover text (the name, then what it does).
// Save the rig keeps its words: the one button nobody may miss.
export interface RigTool { id: string; icon: string; label: string; hint: string }

export const RIG_TOOLS: RigTool[] = [
  { id: "move", icon: "move", label: "Move", hint: "Move: drag a bone's dot, or a circle's centre or edge" },
  { id: "add", icon: "boneadd", label: "Add bone", hint: "Add bone: drag from the joint it bends at to the tip of the part" },
  { id: "circle", icon: "circle", label: "Circle", hint: "Circle: draw the selected bone's reach circle out from it" },
  { id: "mask", icon: "mask", label: "Mask", hint: "Mask: masks over the picture, from a polygon or a picture" },
  { id: "paint", icon: "brush", label: "Paint", hint: "Paint: paint what the selected bone moves, erase where it shouldn't" },
  { id: "whatmoves", icon: "tint", label: "What moves", hint: "What moves: tint the picture by what each bone moves" },
  { id: "mesh", icon: "mesh", label: "Mesh", hint: "Mesh: the points the game bends the picture by, at the quality tier shown" },
  { id: "motion", icon: "wave", label: "Motion", hint: "Motion: the rig's animations, their moves and keys" },
  { id: "preview", icon: "eye", label: "Preview", hint: "Preview: the rig playing as the game draws it, at a quality tier" },
];

export const RIG_FILES: RigTool[] = [
  { id: "open", icon: "folder", label: "Open a rig", hint: "Open a rig: a rig's folder on this PC" },
  { id: "new", icon: "plus", label: "New rig", hint: "New rig: a rig on one of the game's pictures" },
  { id: "import", icon: "import", label: "Import a rig", hint: "Import a rig: a rig's folder copied in" },
  { id: "spine", icon: "spine", label: "Import Spine", hint: "Import Spine: a Spine skeleton (.json) made a rig" },
  { id: "export", icon: "export", label: "Export", hint: "Export: the rig's saved files copied to a folder (in your mod, for example)" },
  { id: "check", icon: "check", label: "Check", hint: "Check: what the kit says about this rig" },
];

export const PLAY: RigTool = { id: "play", icon: "play", label: "Play", hint: "Play: the stroke, over and over" };
export const PAUSE: RigTool = { id: "pause", icon: "pause", label: "Pause", hint: "Pause: stop at this moment" };
export const FIT: RigTool = {
  id: "fit", icon: "fit", label: "Fit",
  hint: "Fit: the whole picture (the mouse wheel zooms; a middle-button drag, or Space and a drag, moves the view)",
};
