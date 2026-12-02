// The Studio's interface without a window: its sections, its state, the commands' errors, and the design tokens.
import { readFileSync } from "node:fs";
import { get } from "svelte/store";
import { describe, expect, it, vi } from "vitest";

import { makeApi } from "./api";
import { guarded, mayClose } from "./flow";
import { counts } from "./counts";
import { ICONS, TOOLBAR_ICONS } from "./icons";
import { GROUPS, SECTIONS } from "./sections";
import { createState } from "./state";

function memoryStorage(): { getItem(k: string): string | null; setItem(k: string, v: string): void } {
  const m = new Map<string, string>();
  return { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => void m.set(k, v) };
}

describe("sections", () => {
  it("sections_in_order", () => {
    expect(SECTIONS.map((s) => s.label)).toEqual(["Mod", "Settings", "Rules", "Statuses", "Skills", "Numbers", "Texts",
      "Pictures", "scmk.json", "Translate", "Convert", "Rigs"]);
    expect(SECTIONS[0].comes).toBe("now");
    expect(SECTIONS.find((s) => s.label === "Texts")!.comes).toBe("0.9.9");
    expect(SECTIONS.find((s) => s.label === "Rigs")!.comes).toBe("0.9.10");
  });

  it("sections_grouped_with_icons", () => {
    expect(GROUPS.map((g) => g.label)).toEqual(["Mod", "Tools", "Scenes"]);
    expect(GROUPS.flatMap((g) => g.sections.map((s) => s.label))).toEqual(SECTIONS.map((s) => s.label));
    for (const s of SECTIONS) expect(s.icon, s.label).toMatch(/^[a-z-]+$/);
  });
});

describe("icons", () => {
  it("icons_all_drawn", () => {
    for (const name of [...SECTIONS.map((s) => s.icon), ...TOOLBAR_ICONS]) {
      expect(ICONS[name], name).toBeDefined();
      expect(ICONS[name].d || ICONS[name].c?.length, name).toBeTruthy();
    }
  });
});

describe("state", () => {
  it("theme_persists_and_survives_no_storage", () => {
    const storage = memoryStorage();
    const a = createState(storage);
    expect(get(a.theme)).toBe("dark");                 // the Studio starts dark, as the game and the Mod Maker
    a.setTheme("dark");
    expect(get(createState(storage).theme)).toBe("dark");
    const broken = { getItem: () => { throw new Error("blocked"); }, setItem: () => { throw new Error("blocked"); } };
    const b = createState(broken);                       // a private window: no storage, no error
    expect(get(b.theme)).toBe("dark");
    expect(() => b.setTheme("light")).not.toThrow();
    expect(get(b.theme)).toBe("light");
  });

  it("a_message_can_be_closed", () => {
    const s = createState(memoryStorage());
    s.push("info", "a");
    s.push("error", "b");
    s.dismiss(get(s.messages)[0].id);
    expect(get(s.messages).map((m) => m.text)).toEqual(["a"]);
  });

  it("recent_mods_newest_first_no_doubles", () => {
    const storage = memoryStorage();
    const s = createState(storage);
    for (const f of ["C:/m/A", "C:/m/B", "C:/m/A", "C:/m/C", "C:/m/D", "C:/m/E", "C:/m/F", "C:/m/G"]) s.addRecent(f);
    expect(get(s.recent)).toEqual(["C:/m/G", "C:/m/F", "C:/m/E", "C:/m/D", "C:/m/C", "C:/m/A"]);
    expect(get(createState(storage).recent)).toEqual(get(s.recent));
    const broken = { getItem: () => { throw new Error("blocked"); }, setItem: () => { throw new Error("blocked"); } };
    const b = createState(broken);
    expect(() => b.addRecent("C:/m/A")).not.toThrow();
    expect(get(b.recent)).toEqual(["C:/m/A"]);
  });

  it("messages_keep_five_newest", () => {
    const s = createState(memoryStorage());
    for (let i = 1; i <= 7; i++) s.push("info", "m" + i);
    expect(get(s.messages).map((m) => m.text)).toEqual(["m7", "m6", "m5", "m4", "m3"]);
  });
});

describe("api", () => {
  it("api_error_becomes_a_message", async () => {
    const push = vi.fn();
    const api = makeApi(async () => { throw { message: "the helper stopped" }; }, push);
    await expect(api.modOpen("C:/x")).resolves.toBeNull();
    expect(push).toHaveBeenCalledWith("error", "the helper stopped");
    const ok = makeApi(async (cmd: string) => ({ cmd }), push);
    await expect(ok.projectState()).resolves.toEqual({ cmd: "project_state" });
  });
});

describe("counts", () => {
  it("counts_of_a_mods_parts", () => {
    expect(counts({ rules: [{}, {}], statuses: [{}], settings: [{ toggle: "x" }], texts: { en: { a: "b" }, ru: {} } }))
      .toEqual({ settings: 1, rules: 2, statuses: 1, skills: 0, numbers: 0, texts: 1, pictures: 0 });
    expect(counts({ numbers: { a: 1, b: 2, switch: "s" }, pictures: { link: { a: "b" }, edit: { c: {} } } }))
      .toEqual({ settings: 0, rules: 0, statuses: 0, skills: 0, numbers: 2, texts: 0, pictures: 2 });
    expect(counts(null)).toEqual({ settings: 0, rules: 0, statuses: 0, skills: 0, numbers: 0, texts: 0, pictures: 0 });
  });
});

describe("closing", () => {
  it("closing_with_changes_asks", async () => {
    expect(await mayClose(false, async () => { throw new Error("not asked"); })).toBe(true);
    expect(await mayClose(true, async () => false)).toBe(false);
    expect(await mayClose(true, async () => true)).toBe(true);
  });
});

describe("flow", () => {
  it("open_while_dirty_asks", async () => {
    const act = vi.fn(async () => {});
    expect(await guarded(true, async () => false, act)).toBe(false);
    expect(act).not.toHaveBeenCalled();
    expect(await guarded(true, async () => true, act)).toBe(true);
    expect(await guarded(false, async () => { throw new Error("not asked"); }, act)).toBe(true);
    expect(act).toHaveBeenCalledTimes(2);
  });
});

describe("tokens", () => {
  it("tokens_cover_both_themes", () => {
    const css = readFileSync(new URL("../tokens.css", import.meta.url), "utf-8");
    const block = (marker: string) => {
      const start = css.indexOf(marker);
      expect(start, marker).toBeGreaterThan(-1);
      const body = css.slice(css.indexOf("{", start) + 1, css.indexOf("}", start));
      return new Set([...body.matchAll(/(--[\w-]+)\s*:/g)].map((m) => m[1]));
    };
    const light = block("/* light */");
    const dark = block("/* dark */");
    expect(light.size).toBeGreaterThan(8);
    expect([...light].sort()).toEqual([...dark].sort());
  });
});
