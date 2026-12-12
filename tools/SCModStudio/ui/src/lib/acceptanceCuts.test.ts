// Rigs stage 2's acceptance 1 in numbers (DESIGN.md): the 1.3 video's sleeve, painted hard (the mesh step's
// sleeveHard), cut out of a stand-in for the hero picture (the game's art isn't read here: a blue sleeve where the
// painting is full, her skin to its right, see-through elsewhere, at the picture's size). The pictures are the kit's
// own bytes (cuts.ts matches the kit's maths byte for byte: cuts.test.ts; the preview matches the game's screenshot:
// preview_vs_kit --cut). The part's own edge is the mesh step's measure (acceptanceMesh.test.ts: the part is drawn by
// the same full skin).
import { describe, expect, it } from "vitest";

import { cutAlpha, cutPictures } from "./cuts";
import { skinOf, sleeveHard } from "./fixtures/meshRigs";
import { KitRig } from "./kitrig";
import { meshOf, type TierName } from "./mesh";
import { fromBase64, paintSize } from "./paint";
import { drawnSkin } from "./reach";

const TIERS: TierName[] = ["light", "medium", "high", "ultra", "extreme"];

describe("the hero sleeve cut out", { timeout: 300000 }, () => {
  const r = sleeveHard();
  const [W, H] = r.model.size;
  const [pw, ph] = paintSize(W, H);
  const paint = fromBase64(r.model.paint!.bone3);
  const cut = cutAlpha(paint, pw, ph, [0, 0, W, H]);
  const picture = new Uint8ClampedArray(W * H * 4);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const i = (y * W + x) * 4;
    if (cut[y * W + x] >= 200) picture.set([0, 0, 255, 255], i);              // the sleeve
    else if (x > 640) picture.set([230, 180, 150, 255], i);                    // her side and body
  }
  const { base, parts } = cutPictures(picture, W, H, [{ name: "bone3", shape: { kind: "paint", data: paint, w: pw, h: ph }, fill: null }]);
  const part = parts[0].rgba;

  it("at rest the drawn picture equals the uncut one, but for the cut's soft edge band (no seam)", () => {
    let worst = 0, band = 0;
    for (let k = 0; k < W * H; k++) {
      const c = cut[k];
      if (c > 0 && c < 255) {
        band++;
        continue;
      }
      const i = 4 * k, pa = part[i + 3] / 255, ba = base[i + 3] / 255;
      // the graphics card's "over" on premultiplied pictures: the part, then the base under what it leaves
      for (let ch = 0; ch < 3; ch++) {
        const drawn = part[i + ch] * pa + base[i + ch] * ba * (1 - pa);
        worst = Math.max(worst, Math.abs(drawn - picture[i + ch] * picture[i + 3] / 255));
      }
      worst = Math.max(worst, Math.abs((pa + ba * (1 - pa)) * 255 - picture[i + 3]));
    }
    expect(worst, `the most a channel differs: ${worst.toFixed(2)} (edge band ${band} px left out)`).toBeLessThanOrEqual(1);
    expect(band).toBeGreaterThan(0);
  });

  it("leaves no ghost line: nothing of the sleeve stays on the base", () => {
    let blue = 0, holed = 0;
    for (let k = 0; k < W * H; k++) {
      if (!cut[k]) continue;
      holed++;
      const i = 4 * k;
      if (base[i + 3] > 0 && base[i + 2] > base[i] + 20) blue++;
    }
    expect(holed).toBeGreaterThan(1000);
    expect(blue, `${blue} of ${holed} hole pixels show the sleeve's blue`).toBe(0);
  });

  it("the place it leaves shows the fill: see-through away from her side, her skin beside it", () => {
    const at = (x: number, y: number) => [...base.subarray((y * W + x) * 4, (y * W + x) * 4 + 4)];
    // the sleeve's far side (x 590, out toward the background) and its side by her body (x 660)
    expect(at(590, 290)[3]).toBe(0);
    expect(at(668, 296)[3]).toBe(255);
    expect(at(668, 296).slice(0, 3)).toEqual([230, 180, 150]);
  });

  it("her side doesn't move with the sleeve, at every tier: next to the cut it moves as one piece", () => {
    // the base leaves the sleeve's bone out, so the arm no longer drags her side along through the sleeve's weight:
    // her side's pixels touching the cut move as the ones 3 px further in do (under 0.5 px apart), where the uncut
    // rig stretched them (the control: over 2 px, or this proves nothing)
    const rig = new KitRig(r.skeleton as never, skinOf(r.model));
    rig.setMesh(meshOf(r.model)!);
    const pose = rig.pose(r.peak, r.anim, 1, 240, false, false);
    const rows: [number, number][] = [];
    for (let y = 230; y <= 340; y += 10) {
      let x = 760;
      while (x > 560 && !cut[y * W + x]) x--;
      if (x > 560) rows.push([x + 1, y]);
    }
    expect(rows.length).toBeGreaterThan(8);
    const move = (drawn: string[], t: TierName, x: number, y: number) => {
      const [px, py] = rig.at(pose, x, y, drawn, null, t);
      return [px - x, py - y];
    };
    for (const t of TIERS) {
      const drawn = drawnSkin(r.model, t === "ultra" || t === "extreme" ? "high" : t);
      const without = drawn.filter((b) => b !== "bone3");
      let stretched = 0;
      for (const [x, y] of rows) {
        const [a, b] = [move(without, t, x, y), move(without, t, x + 3, y)];
        const d = Math.hypot(a[0] - b[0], a[1] - b[1]);
        expect(d, `${t} (${x}, ${y}): her side's edge moves ${d.toFixed(3)} px apart from beside it`).toBeLessThan(0.5);
        const [c, e] = [move(drawn, t, x, y), move(drawn, t, x + 3, y)];
        stretched = Math.max(stretched, Math.hypot(c[0] - e[0], c[1] - e[1]));
      }
      expect(stretched, `${t}: uncut, her side's edge is stretched ${stretched.toFixed(2)} px`).toBeGreaterThan(2);
    }
  });
});
