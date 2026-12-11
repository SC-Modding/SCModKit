// Moving the zoomed view with Space held (1.3.1): only when Space isn't typing into something.
import { describe, expect, it } from "vitest";
import { panKeyFrom, spaceKey, wheelNotches } from "./zoompan";

const key = (k: string, target: object | null) => ({ key: k, target }) as unknown as KeyboardEvent;

describe("panKeyFrom", () => {
  it("is Space on the canvas", () => {
    expect(panKeyFrom(key(" ", { tagName: "DIV", isContentEditable: false }))).toBe(true);
    expect(panKeyFrom(key(" ", null))).toBe(true);
  });

  it("isn't Space typed into a bone's name, a key's time, a list or an editable text", () => {
    for (const tagName of ["INPUT", "TEXTAREA", "SELECT"]) {
      expect(panKeyFrom(key(" ", { tagName, isContentEditable: false })), tagName).toBe(false);
    }
    expect(panKeyFrom(key(" ", { tagName: "DIV", isContentEditable: true }))).toBe(false);
  });

  it("isn't another key", () => {
    expect(panKeyFrom(key("a", { tagName: "DIV", isContentEditable: false }))).toBe(false);
  });
});

// the final review: a held Space repeats its keydown, and an unprevented one presses the focused button on release
describe("spaceKey", () => {
  const ev = (type: "keydown" | "keyup", repeat = false, tagName = "BUTTON") =>
    ({ type, key: " ", repeat, target: { tagName, isContentEditable: false } }) as unknown as KeyboardEvent;

  it("starts panning over the picture, holding the key from the button that has the focus", () => {
    expect(spaceKey(ev("keydown"), false, true)).toEqual({ panning: true, prevent: true });
  });

  it("keeps holding every repeat while panning, and the release", () => {
    expect(spaceKey(ev("keydown", true), true, true)).toEqual({ panning: true, prevent: true });
    expect(spaceKey(ev("keydown", true), true, false)).toEqual({ panning: true, prevent: true });
    expect(spaceKey(ev("keyup"), true, true)).toEqual({ panning: false, prevent: true });
  });

  it("leaves Space alone away from the picture, or typing in a text box", () => {
    expect(spaceKey(ev("keydown"), false, false)).toEqual({ panning: false, prevent: false });
    expect(spaceKey(ev("keydown", false, "INPUT"), false, true)).toEqual({ panning: false, prevent: false });
    expect(spaceKey(ev("keyup"), false, true)).toEqual({ panning: false, prevent: false });
  });
});

describe("panKeyFrom on other inputs", () => {
  it("is Space when a slider, a checkbox or a button has the focus (they don't type)", () => {
    for (const type of ["range", "checkbox", "radio", "button"]) {
      expect(panKeyFrom(key(" ", { tagName: "INPUT", type, isContentEditable: false })), type).toBe(true);
    }
    for (const type of ["text", "number", "search", ""]) {
      expect(panKeyFrom(key(" ", { tagName: "INPUT", type, isContentEditable: false })), type || "no type").toBe(false);
    }
  });
});

describe("wheelNotches", () => {
  it("is one step a mouse notch, whatever pixels a scaled display reports for it", () => {
    for (const dy of [100, 120, 125, 150, 200]) expect(wheelNotches(dy, 0)).toBe(-1);
    expect(wheelNotches(-125, 0)).toBe(1);
  });
  it("follows a touchpad's small moves, and counts lines and pages as one step each event", () => {
    expect(wheelNotches(30, 0)).toBeCloseTo(-0.3, 9);
    expect(wheelNotches(3, 1)).toBe(-1);
    expect(wheelNotches(-1, 2)).toBe(1);
    expect(wheelNotches(0, 0)).toBe(0);
  });
});
