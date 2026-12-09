import { describe, expect, it } from "vitest";
import { browseList, comboRows, folderTree, iconName, STATUS_ICONS } from "./pictures";

// 1.2.1 (the user's round with the Studio): a list you can type in shows every choice, the ones that match first;
// a Browse window of the game's pictures, by folder, in place of a browser list that stopped after about 500

describe("comboRows", () => {
  const all = ["debuff", "defence", "stun", "arousal"];

  it("shows every choice when nothing is typed", () => {
    expect(comboRows(all, "")).toEqual({ matches: [], others: all });
  });

  it("still shows the other choices when the field holds one of them", () => {
    expect(comboRows(all, "debuff")).toEqual({ matches: [], others: all });
  });

  it("puts what matches first, then the rest", () => {
    expect(comboRows(all, "de")).toEqual({ matches: ["debuff", "defence"], others: ["stun", "arousal"] });
    expect(comboRows(all, "UN")).toEqual({ matches: ["stun"], others: ["debuff", "defence", "arousal"] });
  });

  it("has no cap: a long list comes whole", () => {
    const many = Array.from({ length: 1300 }, (_, i) => `images/scenes/p${i}.png`);
    const rows = comboRows(many, "");
    expect(rows.others.length).toBe(1300);
  });
});

describe("folderTree", () => {
  const names = ["images/scenes/a/1.png", "images/scenes/a/2.png", "images/scenes/b.png", "images/interface/x.png",
                 "images/extra/f/c.png"];

  it("lists each folder once, in order, with how many pictures are in it and under it", () => {
    expect(folderTree(names)).toEqual([
      { path: "images", name: "images", depth: 0, count: 5 },
      { path: "images/extra", name: "extra", depth: 1, count: 1 },
      { path: "images/extra/f", name: "f", depth: 2, count: 1 },
      { path: "images/interface", name: "interface", depth: 1, count: 1 },
      { path: "images/scenes", name: "scenes", depth: 1, count: 3 },
      { path: "images/scenes/a", name: "a", depth: 2, count: 2 },
    ]);
  });
});

describe("browseList", () => {
  const names = ["images/scenes/a/1.png", "images/scenes/a/2.png", "images/scenes/b.png", "images/interface/x.png"];

  it("gives the pictures in a folder and under it", () => {
    expect(browseList(names, "images/scenes", "")).toEqual(["images/scenes/a/1.png", "images/scenes/a/2.png",
                                                            "images/scenes/b.png"]);
    expect(browseList(names, "", "")).toEqual(names.slice().sort());
  });

  it("narrows by what is typed, anywhere in the path, any case", () => {
    expect(browseList(names, "", "A/2")).toEqual(["images/scenes/a/2.png"]);
    expect(browseList(names, "images/interface", "b")).toEqual([]);
  });

  it("never takes a folder that only starts the same", () => {
    expect(browseList(["images/scenes2/z.png", "images/scenes/y.png"], "images/scenes", "")).toEqual(
      ["images/scenes/y.png"]);
  });
});

describe("iconName", () => {
  it("turns a status icon's file into the name a status uses", () => {
    expect(iconName(STATUS_ICONS + "debuff.png")).toBe("debuff");
    expect(iconName("images/scenes/b.png")).toBe(null);
  });
});
