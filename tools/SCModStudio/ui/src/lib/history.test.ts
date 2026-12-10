import { describe, expect, it } from "vitest";
import { History, textBoxOwnsUndo } from "./history";

// 1.2.1 (the user's round with the Studio): undo and redo, for a rig and for the rest of the mod

describe("History", () => {
  it("undoes and redoes in order", () => {
    const h = new History<number>();
    h.record(0);           // 0 -> 1
    h.record(1);           // 1 -> 2
    expect(h.canUndo).toBe(true);
    expect(h.undo(2)).toBe(1);
    expect(h.undo(1)).toBe(0);
    expect(h.undo(0)).toBe(null);
    expect(h.redo(0)).toBe(1);
    expect(h.redo(1)).toBe(2);
    expect(h.redo(2)).toBe(null);
  });

  it("a new change after an undo drops what could be redone", () => {
    const h = new History<number>();
    h.record(0);
    h.record(1);
    h.undo(2);
    h.record(1);           // 1 -> 5
    expect(h.canRedo).toBe(false);
    expect(h.undo(5)).toBe(1);
  });

  it("one drag or one burst of typing in a field is one step", () => {
    let t = 1000;
    const h = new History<number>(100, () => t);
    h.record(0, "bone1");
    for (let i = 1; i < 30; i++) {
      t += 30;             // a drag: 30 changes, 30 ms apart
      h.record(i, "bone1");
    }
    expect(h.undo(30)).toBe(0);
    expect(h.canUndo).toBe(false);
  });

  it("another field, or a pause, starts a new step", () => {
    let t = 0;
    const h = new History<string>(100, () => t);
    h.record("a", "name");
    t += 100;
    h.record("ab", "version");
    t += 2000;
    h.record("abc", "version");
    expect(h.undo("abcd")).toBe("abc");
    expect(h.undo("abc")).toBe("ab");
    expect(h.undo("ab")).toBe("a");
  });

  it("an undo then a change in the same field is a step of its own", () => {
    let t = 0;
    const h = new History<number>(100, () => t);
    h.record(0, "x");
    h.undo(1);
    t += 10;
    h.record(0, "x");      // 0 -> 7
    h.record(7, "x");      // 7 -> 8, same burst
    expect(h.undo(8)).toBe(0);
  });

  it("keeps at most its limit", () => {
    const h = new History<number>(3);
    for (let i = 0; i < 10; i++) h.record(i);
    expect(h.undo(10)).toBe(9);
    expect(h.undo(9)).toBe(8);
    expect(h.undo(8)).toBe(7);
    expect(h.undo(7)).toBe(null);
  });

  it("clear forgets both ways", () => {
    const h = new History<number>();
    h.record(0);
    h.undo(1);
    h.clear();
    expect(h.canUndo || h.canRedo).toBe(false);
  });
});

describe("textBoxOwnsUndo", () => {
  // review: right after a bone is added its Name field has the cursor; an untouched text box leaves Ctrl+Z to the rig
  const box = (tag: string, value: string, def: string) =>
    ({ tagName: tag, value, defaultValue: def, closest: () => ({}) }) as unknown as HTMLElement;
  it("leaves Ctrl+Z to the box only once something was typed in it", () => {
    expect(textBoxOwnsUndo(box("INPUT", "bone3", "bone3"))).toBe(false);
    expect(textBoxOwnsUndo(box("INPUT", "arm", "bone3"))).toBe(true);
    expect(textBoxOwnsUndo(box("TEXTAREA", "x", ""))).toBe(true);
    expect(textBoxOwnsUndo({ closest: () => null } as unknown as HTMLElement)).toBe(false);
    expect(textBoxOwnsUndo(null)).toBe(false);
  });
});
