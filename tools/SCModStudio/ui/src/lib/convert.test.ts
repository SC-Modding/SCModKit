// The guided Convert without a window: its changes grouped by kind, the ids left unticked, what the window says after
// a preview, a copy or a refusal, and the lines that differ between before and after.
import { describe, expect, it } from "vitest";

import type { Change, Converted } from "./api";
import { convertView, diffLines, groupChanges, KIND_WORDS, madeCopy, skipList } from "./convert";

const ch = (id: string, kind: string, applied = true): Change =>
  ({ id, kind, where: "old.rpy:3", plain: `${id} in words`, before: "a\n", after: "b\n", applied });

const result = (over: Partial<Converted> = {}): Converted => ({
  report: "", mod_id: "SelfOld", converted: 1, settings: 1, manual: [], manual_count: 0,
  changes: [ch("setting-1", "setting"), ch("hook-1", "hook"), ch("mod.json-1", "mod.json")],
  dst: null, shown: "", said: null, ...over,
});

describe("the guided Convert", () => {
  it("groups the changes by kind, in the window's order, without empty kinds", () => {
    const g = groupChanges(result().changes);
    expect(g.map((x) => x.kind)).toEqual(["hook", "setting", "mod.json"]);
    expect(g[0].title).toBe(KIND_WORDS.hook.title);
    expect(g[0].items.map((c) => c.id)).toEqual(["hook-1"]);
  });

  it("an unknown kind still shows, last, under its own name", () => {
    const g = groupChanges([ch("x-1", "x"), ch("hook-1", "hook")]);
    expect(g.map((x) => x.kind)).toEqual(["hook", "x"]);
    expect(g[1].title).toBe("x");
  });

  it("skips exactly the changes not ticked", () => {
    const changes = result().changes;
    expect(skipList(changes, new Set(["hook-1", "setting-1", "mod.json-1"]))).toEqual([]);
    expect(skipList(changes, new Set(["hook-1"]))).toEqual(["setting-1", "mod.json-1"]);
  });

  it("says where the window is after a preview, a copy and a refusal", () => {
    expect(convertView({ ok: true, value: result() }).step).toBe(2);
    const made = convertView({ ok: true, value: result({ dst: "C:\\mods\\SelfOld_kit\\SelfOld", said: "Converted" }) });
    expect(made.step).toBe(3);
    expect(made.line).toBe("Converted");
    const no = convertView({ ok: false, error: "Not converted: the mod is already on the kit" });
    expect(no).toEqual({ step: 1, line: "Not converted: the mod is already on the kit", bad: true });
  });

  it("marks an answer that went wrong, at any step", () => {
    // review of 1.0.6, Minor 9 with Important 5: an error after the preview looked like a plain line
    expect(convertView({ ok: false, error: "The converter stopped on this mod: ValueError: x" }).bad).toBe(true);
    expect(convertView({ ok: true, value: result() }).bad).toBe(false);
  });

  it("remembers the copy and its original as they were when the copy was made", () => {
    // review of 1.0.6, Important 3 and Minor 14: Try it read the folder field as it was at click time
    const made = madeCopy({ ok: true, value: result({ dst: "C:\\out\\CatchBreath" }) }, "  C:\\mods\\CatchBreath-1.0\\ ");
    expect(made).toEqual({ copy: "C:\\out\\CatchBreath", original: "C:\\mods\\CatchBreath-1.0",
                           originalName: "CatchBreath-1.0" });
    expect(madeCopy({ ok: true, value: result() }, "C:\\mods\\x")).toBeNull();
    expect(madeCopy({ ok: false, error: "no" }, "C:\\mods\\x")).toBeNull();
  });

  it("marks the lines that differ between before and after", () => {
    const d = diffLines("keep\nold\nsame\n", "keep\nnew\nsame\nmore\n");
    expect(d.before.map((l) => l.changed)).toEqual([false, true, false]);
    expect(d.after.map((l) => l.changed)).toEqual([false, true, false, true]);
    expect(d.after[1].text).toBe("new");
  });
});
