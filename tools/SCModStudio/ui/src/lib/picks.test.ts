// The Studio's own checks answer the panel's file dialogs through window.__scmkPicks, in a debug build only (the
// minors before the release, M13).
import { describe, expect, it } from "vitest";

import { queuedPick } from "./picks";

describe("queuedPick", () => {
  it("takes a queued path in a debug build only", () => {
    const win = { __scmkPicks: ["a.psd", "b.psd"] };
    expect(queuedPick(win, true)).toBe("a.psd");
    expect(win.__scmkPicks).toEqual(["b.psd"]);
    expect(queuedPick(win, false)).toBeNull();                         // a release build: the dialog, always
    expect(win.__scmkPicks).toEqual(["b.psd"]);
    expect(queuedPick({}, true)).toBeNull();
  });
});
