// The live link without a window (1.1): what the window says for each of the watch's events, and when a rig saved in
// the Rigs section doesn't go to the game.
import { describe, expect, it } from "vitest";

import { liveText, outsideLink, type LiveEvent } from "./live";

const answer = (state: "applied" | "waiting" | "failed", files: Record<string, string>, said: string[] = []): LiveEvent =>
  ({ state: "linked", n: 3, answer: { n: 3, state, files, said } } as LiveEvent);

describe("the live link's words", () => {
  it("the link itself", () => {
    expect(liveText({ state: "linked" })).toEqual({ state: "linked", line: "Linked to the game" });
    expect(liveText({ state: "waiting" })).toEqual({ state: "waiting", line: "Waiting for the game" });
    expect(liveText({ state: "not linked" })).toEqual({ state: "not linked", line: "Not linked: the game was closed" });
  });

  it("a rig changed, a picture changed, a reload", () => {
    expect(liveText(answer("applied", { "rigs/bandit/skin.json": "rig" })).line)
      .toBe("In the game: the rig changed (rigs/bandit/skin.json)");
    expect(liveText(answer("applied", { "rigs/bandit/skin.json": "rig", "rigs/bandit/scene.json": "rig" })).line)
      .toBe("In the game: the rig changed (rigs/bandit/skin.json and 1 more)");
    expect(liveText(answer("applied", { "img/a.webp": "picture" })).line).toBe("In the game: the picture changed (img/a.webp)");
    expect(liveText(answer("applied", { "scmk.json": "reload", "img/a.webp": "picture" })).line)
      .toBe("In the game: reloaded");
  });

  it("waiting in the gallery", () => {
    const v = liveText(answer("waiting", { "scmk.json": "reload" }, ["waiting: leave the gallery and it reloads"]));
    expect(v).toEqual({ state: "linked", line: "Waiting: leave the gallery and it reloads" });
  });

  it("not applied: the kit's own line", () => {
    const why = "the rig rigs/bandit/scene.json stays as it was: rigs/bandit/skin.json is not valid JSON";
    expect(liveText(answer("failed", { "rigs/bandit/skin.json": "failed" }, [why])).line).toBe(`Not applied: ${why}`);
  });

  it("held back while it has mistakes", () => {
    const ev: LiveEvent = { state: "linked", sent: [], held: ["scmk.json"], mistake: "rules 1: no such event" };
    expect(liveText(ev).line).toBe("Not sent: scmk.json has mistakes (rules 1: no such event)");
    const two: LiveEvent = { state: "linked", n: 4, sent: ["img/a.png"], held: ["scmk.json", "mod.json"], mistake: "x" };
    expect(liveText(two).line).toBe("Not sent: scmk.json and mod.json have mistakes (x)");
  });

  it("sent, before its answer", () => {
    expect(liveText({ state: "linked", n: 4, sent: ["img/a.png", "rigs/x/skin.json"] }).line)
      .toBe("Sent to the game: img/a.png, rigs/x/skin.json");
  });

  it("no answer: the game didn't answer, not linked (Review Focus 5)", () => {
    expect(liveText({ state: "not linked", n: 4, answer: null })).toEqual({ state: "not linked", line: "The game didn't answer" });
  });

  it("a copy that failed", () => {
    expect(liveText({ state: "linked", error: "couldn't copy into the game: denied" }).line)
      .toBe("Not sent: couldn't copy into the game: denied");
  });
});

// 1.1: a game whose kit is older than 1.1.0 never links; the window says what the link needs
describe("a game that doesn't link (the minors swept, 2026-12-13)", () => {
  it("says the game's SC Mod Kit must be 1.1.0 or later while it hasn't linked, and when it closes without linking", () => {
    expect(liveText({ state: "waiting" }, false))
      .toEqual({ state: "waiting", line: "The game's SC Mod Kit must be 1.1.0 or later to link" });
    expect(liveText({ state: "not linked" }, false))
      .toEqual({ state: "not linked", line: "Never linked: the game's SC Mod Kit must be 1.1.0 or later" });
    // it had linked: waiting is a reload, not linked is the game closed
    expect(liveText({ state: "waiting" }, true).line).toBe("Waiting for the game");
    expect(liveText({ state: "not linked" }, true).line).toBe("Not linked: the game was closed");
  });
});

describe("a rig outside the linked mod", () => {
  it("says so only for a folder outside the linked mod, any case, either slash", () => {
    expect(outsideLink("C:\\work\\OtherRig", "C:\\mods\\MyMod")).toBe(true);
    expect(outsideLink("C:\\mods\\MyMod\\rigs\\bandit", "C:\\mods\\MyMod")).toBe(false);
    expect(outsideLink("c:/MODS/mymod/rigs/bandit", "C:\\mods\\MyMod")).toBe(false);
    expect(outsideLink("C:\\mods\\MyModToo\\rigs\\x", "C:\\mods\\MyMod")).toBe(true);
    expect(outsideLink("C:\\work\\OtherRig", null)).toBe(false);                    // no link: nothing to say
  });
});
