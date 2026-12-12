// SC Mod Kit 1.4.5: the pictures of a scene a rig bends, as SC Mod Studio can see them (from the game's files)
import { describe, expect, it } from "vitest";

import { pickedUrl, scenePictures, uncaughtWarnings, unmatchedWarnings } from "./scenepics";

const RITE = {
  images: "image_underdecks_rite_", files: "images/scenes/underdecks_rite/",
  layers: [
    { for: { image: "body" }, draw: { skin: "self" } },
    { for: { image_prefix: "legs_" }, draw: { skin: "self" } },
    { for: { image: "red" }, draw: { group: [{ skin: "self" }, { frames: "x" }] } },
    { for: { image_prefix: "eyes_" }, draw: { ride: "neck" } },
    { for: { file: "body.png" }, draw: { skin: "self" } },
    { for: { file_prefix: "legs" }, draw: { skin: "self" } },
    { for: { file: "hand_2.png" }, draw: { ride: "glove", bend: true } },
  ],
};
const D = "images/scenes/underdecks_rite/";
const FILES = [D + "background.png", D + "body.png", D + "eyes_main.png", D + "hand_2.png", D + "legs_1.png", D + "legs_2.png",
               D + "red.png", "images/scenes/other/body.png", D + "sub/legs_9.png"];

describe("scenePictures", () => {
  it("lists the game's files a skinned layer catches, the rig's own first", () => {
    expect(scenePictures(RITE, FILES, D + "legs_1.png")).toEqual(
      [D + "legs_1.png", D + "body.png", D + "hand_2.png", D + "legs_2.png", D + "red.png"]);
  });

  it("a scene without layers: the rig's own picture only", () => {
    expect(scenePictures(null, FILES, D + "body.png")).toEqual([D + "body.png"]);
    expect(scenePictures({ layers: [] }, FILES, "pic.png")).toEqual(["pic.png"]);
  });

  it("an image-only scene: matched by file name in the rig picture's folder", () => {
    const scene = { images: "x_", layers: [{ for: { image_prefix: "body_" }, draw: { skin: "self" } }] };
    expect(scenePictures(scene, ["images/x/body_1.png", "images/x/body_2.png", "images/x/head.png", "images/y/body_3.png"],
                         "images/x/body_1.png")).toEqual(["images/x/body_1.png", "images/x/body_2.png"]);
  });
});

describe("uncaughtWarnings (Check the rig, with cuts on)", () => {
  it("names a game file of the scene's folder, named like its pictures, that no layer catches", () => {
    const scene = { files: D, layers: [{ for: { file: "slap_1.png" }, draw: { skin: "self" } },
                                       { for: { file: "body.png" }, draw: { skin: "self" } }] };
    const files = [D + "slap_1.png", D + "slap_2.png", D + "body.png", D + "background.png"];
    expect(uncaughtWarnings(scene, files, D + "body.png")).toEqual([
      { kind: "uncaught", bones: [], fix: null,
        text: "slap_2.png isn't caught by the scene but is named like its pictures: it would show above the rig's parts. Catch it with a layer." },
    ]);
    expect(uncaughtWarnings(null, files, D + "body.png")).toEqual([]);
    expect(uncaughtWarnings(RITE, FILES, D + "legs_1.png")).toEqual([]);           // background: named like none of them
  });
});

describe("pickedUrl (the final review: a fill is only made from the picture it is for)", () => {
  it("the rig's own picture, or the picked one once it is loaded, else none", () => {
    expect(pickedUrl("own.png", "own.png", "blob:own", null)).toBe("blob:own");
    expect(pickedUrl("b.png", "own.png", "blob:own", { name: "b.png", url: "blob:b" })).toBe("blob:b");
    expect(pickedUrl("c.png", "own.png", "blob:own", { name: "b.png", url: "blob:b" })).toBeNull();   // c still loading
    expect(pickedUrl("c.png", "own.png", "blob:own", { name: "c.png", url: null })).toBeNull();       // c couldn't be read
    expect(pickedUrl(null, null, null, null)).toBeNull();
  });
});

describe("unmatchedWarnings (Check the rig: a fill or skip for no picture the rig bends)", () => {
  it("warns about a picture in fills or skip that isn't one of the scene's", () => {
    const pictures = [D + "body.png", D + "legs_1.png"];
    const cuts = { pieces: [{ name: "arm", bone: "arm" }], skip: [D + "legs_9.png"],
                   fills: { [D + "body.png"]: { arm: { fill: "fill/body/arm.png", at: [1, 2] as [number, number] } },
                            [D + "bdy.png"]: { arm: { fill: "fill/bdy/arm.png", at: [1, 2] as [number, number] } } } };
    const w = unmatchedWarnings(cuts, pictures);
    expect(w.map((x) => x.kind)).toEqual(["unmatched", "unmatched"]);
    expect(w[0].text).toContain("bdy.png");
    expect(w[0].text).toContain('"fills"');
    expect(w[1].text).toContain("legs_9.png");
    expect(w[1].text).toContain('"skip"');
    expect(unmatchedWarnings(cuts, [])).toEqual([]);                    // the game's pictures not known: nothing said
    expect(unmatchedWarnings(null, pictures)).toEqual([]);
  });
});
