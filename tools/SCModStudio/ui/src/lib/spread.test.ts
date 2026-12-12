// The spread (rigs 1.4.5 part 2) against the kit's own (fixtures/cuts.json's "spread", written by
// sidecar/cuts_fixture.py from scrig_core.kitmath): each point's spread point, ties and all; and the values read there.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

import { mapValueAt, meshValueAt, spreadNeed, spreadPoint, spreadPositions, spreadValues } from "./spread";
import { gridMesh } from "./skingl";
import type { TierMesh } from "./mesh";

const fx = JSON.parse(readFileSync(new URL("./fixtures/cuts.json", import.meta.url), "utf-8"));
const bytes = (s: string) => new Uint8Array(Buffer.from(s, "base64"));

describe("the spread", () => {
  for (const c of fx.spread) {
    it(`spread points equal the kit's: ${c.name}`, () => {
      const paint = bytes(c.paint);
      c.points.forEach(([x, y]: [number, number], i: number) => {
        expect(spreadPoint(paint, c.pw, c.ph, x, y), `${x}, ${y}`).toEqual(c.spread[i]);
      });
    });
  }

  it("works out only the points over the part's box", () => {
    const m = gridMesh(40, 40, 5, 5);                                  // points every 10 px
    const need = spreadNeed(m.pos, m.index, [12, 12, 18, 18]);         // inside the cell (10, 10)-(20, 20)
    expect([...need].sort((a, b) => a - b)).toEqual([6, 7, 11, 12]);
    const paint = new Uint8Array(100);
    paint[2 * 10 + 9] = 255;                                           // one cell painted, (9, 2): centre (37.5, 9.5)
    const wpos = spreadPositions(paint, 10, 10, m.pos, need);
    expect([wpos[12], wpos[13]]).toEqual([37.5, 9.5]);                  // point 6 at (10, 10)
    expect([wpos[0], wpos[1]]).toEqual([0, 0]);                         // point 0: not needed, itself
  });

  it("reads the mapped values at the spread point", () => {
    const pos = new Float32Array([0, 0, 10, 0, 0, 10]);
    const wpos = new Float32Array([0, 0, 2, 2, 0, 10]);
    const bufs = [new Float32Array(12).fill(0.5)];
    const out = spreadValues(bufs, ["arm"], pos, wpos, new Set([0, 1, 2]), (bone, x, y) => x * 10 + y);
    expect(Array.from(out[0].filter((_, k) => k % 4 === 0))).toEqual([0.5, Math.fround(22 / 255), 0.5]);
    expect(bufs[0][4]).toBe(0.5);                                       // the given buffers untouched
  });

  it("a mesh's value and a map's value between their points, as the kit's", () => {
    const mesh: TierMesh = { points: new Float32Array([0, 0, 10, 0, 0, 10, 10, 10]), triangles: new Uint32Array([0, 1, 2, 1, 3, 2]),
                             bones: ["arm"], values: { arm: new Uint8Array([0, 100, 200, 255]) } };
    expect(meshValueAt(mesh, "arm", 0, 0)).toBe(0);
    expect(meshValueAt(mesh, "arm", 2.5, 2.5)).toBeCloseTo(75, 9);       // 0.5 a + 0.25 b + 0.25 c
    expect(mapValueAt(new Uint8Array([0, 100, 200, 255]), 2, 2, 10, 10, 5, 5)).toBeCloseTo(138.75, 9);
  });
});
