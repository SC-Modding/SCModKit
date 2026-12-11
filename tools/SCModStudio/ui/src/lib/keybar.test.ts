// The key bar's Delete key (1.3.1): it removes the selected key only when no text box has the focus.
import { describe, expect, it } from "vitest";
import { deletesKey, keyStillThere } from "./keybar";
import type { MotionAnim } from "./motion";

describe("deletesKey", () => {
  it("is false while a text box, a list or an editable text has the focus", () => {
    for (const tagName of ["INPUT", "TEXTAREA", "SELECT"]) expect(deletesKey({ tagName, isContentEditable: false } as never), tagName).toBe(false);
    expect(deletesKey({ tagName: "DIV", isContentEditable: true } as never)).toBe(false);
  });

  it("is true on the bar or nothing", () => {
    expect(deletesKey({ tagName: "DIV", isContentEditable: false } as never)).toBe(true);
    expect(deletesKey(null)).toBe(true);
  });
});

// the final review: a key picked on the bar, then undone or in another animation, must not be the one Delete takes
describe("keyStillThere", () => {
  const a = (name: string, times: number[]): MotionAnim => ({
    name, length: 0.8, made: "keys", per_stroke: null, used: [], generators: null,
    keys: { chest: { rotate: times.map((time) => ({ time, turn: 0, stepped: false })) } },
  });

  it("is true for the picked key of this animation", () => {
    expect(keyStillThere(a("idle", [0, 0.3, 0.8]), { anim: "idle", bone: "chest", time: 0.3 })).toBe(true);
  });

  it("is false once the key is gone (an undo), in another animation, or with nothing picked", () => {
    expect(keyStillThere(a("idle", [0, 0.8]), { anim: "idle", bone: "chest", time: 0.3 })).toBe(false);
    expect(keyStillThere(a("wave", [0, 0.3, 0.8]), { anim: "idle", bone: "chest", time: 0.3 })).toBe(false);
    expect(keyStillThere(a("idle", [0, 0.3, 0.8]), null)).toBe(false);
  });
});

describe("deletesKey on other inputs", () => {
  it("is true when a slider or a checkbox has the focus (they don't type)", () => {
    for (const type of ["range", "checkbox"]) expect(deletesKey({ tagName: "INPUT", type, isContentEditable: false } as never), type).toBe(true);
    expect(deletesKey({ tagName: "INPUT", type: "number", isContentEditable: false } as never)).toBe(false);
  });
});
