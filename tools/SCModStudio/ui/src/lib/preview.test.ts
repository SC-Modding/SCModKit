// Pictures, Try it, Make the zip and the long jobs without a window: a picture edit as CSS (close to the game's
// result, not its exact maths), the toolbar's buttons with mistakes, and the progress bar from the sidecar's lines.
import { describe, expect, it } from "vitest";

import { progressView, toolState } from "./actions";
import { editAsCss, editFromValues } from "./preview";

describe("preview", () => {
  it("edit_from_values", () => {
    // what the Edit form has typed so far, as the preview's edit: numbers that don't read yet are left out
    expect(editFromValues({ game: "images/a.png", brightness: "0.2", saturation: "1", contrast: "x", tint: "#a8c8ff",
                            flip: "both", crop: "10, 20, 30, 40", layer: "top.png", layer_opacity: "0.5", opacity: "" }))
      .toEqual({ brightness: 0.2, saturation: 1, tint: "#a8c8ff", flip: "both", crop: [10, 20, 30, 40], layer: "top.png",
                 layer_opacity: 0.5 });
    expect(editFromValues({ crop: "1, 2, 3" }).crop).toBeUndefined();
    expect(editFromValues({ crop: "1, 2, x, 4" }).crop).toBeUndefined();
    expect(editFromValues({ layer: "  ", tint: "" })).toEqual({});
  });

  it("edit_as_css", () => {
    const css = editAsCss({ brightness: 0.2, saturation: 0, contrast: 1.5, flip: "both", opacity: 0.5,
                            crop: [10, 20, 30, 40], tint: "#a8c8ff" }, { w: 100, h: 200 });
    expect(css.filter).toBe("brightness(1.2) saturate(0) contrast(1.5)");
    expect(css.transform).toBe("scale(-1, -1)");
    expect(css.opacity).toBe("0.5");
    expect(css.viewBox).toBe("inset(20px 60px 140px 10px)");
    expect(css.tint).toBe("#a8c8ff");
    expect(editAsCss({ flip: "horizontal" }).transform).toBe("scale(-1, 1)");
    expect(editAsCss({ flip: "vertical" }).transform).toBe("scale(1, -1)");
    expect(editAsCss({ crop: [1, 2, 3, 4] }).viewBox).toBe("");           // the picture's size isn't known yet
  });

  it("neutral_edit_is_no_css", () => {
    for (const e of [{}, { brightness: 0, saturation: 1, contrast: 1, opacity: 1, flip: "", tint: "" }]) {
      expect(editAsCss(e, { w: 10, h: 10 })).toEqual({ filter: "", transform: "", opacity: "", viewBox: "", tint: "" });
    }
  });
});

describe("toolbar", () => {
  it("try_and_zip_refuse_with_mistakes", () => {
    const fine = toolState({ hasMod: true, errors: [], game: "sc" });
    expect([fine.tryWhy, fine.zipWhy]).toEqual(["", ""]);
    const bad = toolState({ hasMod: true, errors: ["line 3: x"], game: "sc" });
    expect(bad.tryWhy).toBe("It has mistakes: fix them first (the game would keep it off).");
    expect(bad.zipWhy).toBe(bad.tryWhy);
    expect(toolState({ hasMod: true, errors: [], game: "" }).tryWhy).toBe("Add the game first (the + by the game list).");
    expect(toolState({ hasMod: true, errors: [], game: "" }).zipWhy).toBe("");
    expect(toolState({ hasMod: false, errors: [], game: "sc" }).zipWhy).toBe("Open a mod first, or make a new one.");
  });
});

describe("long jobs", () => {
  it("progress_events_update_the_bar", () => {
    const names = { ru: "Russian", de: "German" };
    expect(progressView({ step: "download", lang: "ru", done: 12.4, total: 196 }, names))
      .toEqual({ value: 12.4, max: 196, text: "Downloading Russian: 12 of 196 MB" });
    expect(progressView({ step: "translate", lang: "de", text: "Translating into German...", done: 1, total: 2 }, names))
      .toEqual({ value: 1, max: 2, text: "Translating into German..." });
    expect(progressView({ step: "say", text: "Loading the Russian model...", done: 0, total: 2 }, names))
      .toEqual({ value: 0, max: 2, text: "Loading the Russian model..." });
    expect(progressView({ step: "download", lang: "ru", done: 0, total: 0 }, names).max).toBe(1);
  });
});

describe("picture bytes", () => {
  it("bytes_arrive_as_a_buffer_or_a_list", async () => {
    const { toBytes } = await import("./api");
    const png = [137, 80, 78, 71];
    expect(Array.from(toBytes(new Uint8Array(png).buffer))).toEqual(png);
    expect(Array.from(toBytes(png))).toEqual(png);                 // Tauri's JSON way: a list of numbers
  });
});
