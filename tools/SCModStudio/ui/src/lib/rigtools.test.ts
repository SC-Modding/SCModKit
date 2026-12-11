// The Rigs page's rows as icons (1.3.1): each button's icon, its name (what screen readers and scripts find it by) and
// its hover text.
import { describe, expect, it } from "vitest";
import { ICONS } from "./icons";
import { FIT, PAUSE, PLAY, RIG_FILES, RIG_TOOLS } from "./rigtools";

const all = [...RIG_TOOLS, ...RIG_FILES, PLAY, PAUSE, FIT];

describe("the Rigs page's icon buttons", () => {
  it("are the tools and the file buttons, in their order", () => {
    expect(RIG_TOOLS.map((t) => t.label)).toEqual(["Move", "Add bone", "Circle", "Mask", "Paint", "What moves", "Mesh", "Motion", "Preview"]);
    expect(RIG_FILES.map((t) => t.label)).toEqual(["Open a rig", "New rig", "Import a rig", "Import Spine", "Export", "Check"]);
    expect([PLAY.label, PAUSE.label, FIT.label]).toEqual(["Play", "Pause", "Fit"]);
  });

  it("each have a drawn icon, a name and a hover text that starts with it", () => {
    for (const t of all) {
      expect(ICONS[t.icon], t.label).toBeTruthy();
      expect(t.label.trim()).not.toBe("");
      expect(t.hint.startsWith(t.label), t.label).toBe(true);
    }
  });

  it("never share an icon", () => {
    expect(new Set(all.map((t) => t.icon)).size).toBe(all.length);
  });
});
