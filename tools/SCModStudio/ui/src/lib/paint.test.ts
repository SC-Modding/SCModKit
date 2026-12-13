// Painting what a bone moves (paint.ts, 1.3 C): the brush on a quarter-size painting, a circle turned into paint,
// the fit to soft dabs the kit draws, the cap of 32, one stroke as one model, and what saving writes and removes.
import { describe, expect, it } from "vitest";
import { capDabs, circleToPaint, fitDabs, fromBase64, paintChanges, paintSize, paintStroke, shownPaint, startPaint, stroke, toBase64,
         withoutPaint, savedAfter } from "./paint";
import type { Dab, RigModel } from "./rig";

function rig(): RigModel {
  return {
    size: [1920, 1080], root_floor: null, pin: {}, locked: null,
    bones: [{ name: "root", parent: null, px: 960, py: 540, used: [] },
            { name: "arm", parent: "root", px: 700, py: 400, used: [] },
            { name: "sleeve", parent: "arm", px: 600, py: 450, used: [] }],
    skin: [{ bone: "root", x: 960, y: 540, r: 900, s: null }, { bone: "arm", x: 600, y: 420, r: 120, s: null }],
  };
}

// the dabs' pull at a picture point
const pull = (ds: Dab[], x: number, y: number) =>
  ds.reduce((t, [dx, dy, r, s]) => t + Math.exp(-((x - dx) ** 2 + (y - dy) ** 2) / (r * r)) * s, 0);

describe("paintSize and the brush", () => {
  it("is a quarter of the picture, rounded up", () => {
    expect(paintSize(1920, 1080)).toEqual([480, 270]);
    expect(paintSize(1366, 768)).toEqual([342, 192]);
  });

  it("reaches the last column and row of a picture not divisible by 4", () => {
    const [pw, ph] = paintSize(1366, 768);
    const a = new Uint8Array(pw * ph);
    stroke(a, pw, ph, [[1365, 767]], 20, false);
    expect(a[ph * pw - 1]).toBeGreaterThan(200);
  });

  it("paints soft toward full, and erases back to nothing", () => {
    const [pw, ph] = paintSize(400, 400);
    const a = new Uint8Array(pw * ph);
    stroke(a, pw, ph, [[100, 100], [300, 100]], 80, false);
    expect(a[Math.floor(100 / 4) * pw + 50]).toBeGreaterThan(240);      // on the line between the points
    expect(a[Math.floor(160 / 4) * pw + 50]).toBe(0);                    // past the brush's edge
    stroke(a, pw, ph, [[200, 100]], 80, true);
    expect(a[Math.floor(100 / 4) * pw + 50]).toBeLessThan(15);
  });
});

// 1.3.1: one stroke of Erase clears the middle half of the brush, whatever pull was there (1.3.0 only cleared where
// the brush was above 95%, so a faint pull stayed)
describe("the eraser", () => {
  const W = 480, H = 320;
  const LINE: [number, number][] = [[40, 160], [440, 160]];
  const dist = (x: number, y: number) => {
    const t = Math.max(0, Math.min(1, (x - 40) / 400));
    return Math.hypot(x - (40 + 400 * t), y - 160);
  };
  const erased = (value: number) => {
    const [pw, ph] = paintSize(W, H);
    const a = new Uint8Array(pw * ph).fill(value);
    stroke(a, pw, ph, LINE, 160, true);
    return { a, pw, ph };
  };
  const cells = (pw: number, ph: number) =>
    Array.from({ length: pw * ph }, (_, k) => ({ k, d: dist((k % pw) * 4 + 2, Math.floor(k / pw) * 4 + 2) }));

  for (const value of [1, 13]) {
    it(`clears a pull of ${value} in the brush's middle half and leaves it beyond the brush`, () => {
      const { a, pw, ph } = erased(value);
      for (const { k, d } of cells(pw, ph)) {
        if (d <= 40) expect(a[k]).toBe(0);
        if (d > 80) expect(a[k]).toBe(value);
      }
    });
  }

  it("fades between, never rising with nearness", () => {
    const { a, pw, ph } = erased(13);
    const ring = cells(pw, ph).filter(({ d }) => d > 40 && d <= 80).sort((p, q) => p.d - q.d);
    for (const { k } of ring) expect(a[k]).toBeLessThanOrEqual(13);
    for (let i = 1; i < ring.length; i++) {
      if (ring[i].d - ring[i - 1].d > 4) expect(a[ring[i].k]).toBeGreaterThanOrEqual(a[ring[i - 1].k]);
    }
  });

  it("never raises a pixel", () => {
    const [pw, ph] = paintSize(W, H);
    const a = Uint8Array.from({ length: pw * ph }, (_, k) => (k * 37) % 256);
    const before = Uint8Array.from(a);
    stroke(a, pw, ph, [[100, 50], [380, 290]], 120, true);
    a.forEach((v, k) => expect(v).toBeLessThanOrEqual(before[k]));
  });
});

// a brush's Hardness (0 soft, today's; 100 hard: full strength to 8 px from its rim)
describe("hardness", () => {
  const W = 480, H = 320;
  const dab = (value: number, erase: boolean, hardness?: number) => {
    const [pw, ph] = paintSize(W, H);
    const a = new Uint8Array(pw * ph).fill(value);
    if (hardness === undefined) stroke(a, pw, ph, [[240, 160]], 160, erase);
    else stroke(a, pw, ph, [[240, 160]], 160, erase, hardness);
    return { a, pw, ph };
  };
  const cells = (pw: number, ph: number) =>
    Array.from({ length: pw * ph }, (_, k) => ({ k, d: Math.hypot((k % pw) * 4 + 2 - 240, Math.floor(k / pw) * 4 + 2 - 160) }));

  it("a hard brush paints full strength almost to its rim", () => {
    const { a, pw, ph } = dab(0, false, 100);
    for (const { k, d } of cells(pw, ph)) {
      if (d <= 72) expect(a[k]).toBe(255);
      if (d > 80) expect(a[k]).toBe(0);
    }
  });

  it("hardness 0 is today's brush", () => {
    expect(Array.from(dab(0, false, 0).a)).toEqual(Array.from(dab(0, false).a));
    expect(Array.from(dab(13, true, 0).a)).toEqual(Array.from(dab(13, true).a));
  });

  it("a hard eraser clears almost to its rim", () => {
    const { a, pw, ph } = dab(13, true, 100);
    for (const { k, d } of cells(pw, ph)) {
      if (d <= 72) expect(a[k]).toBe(0);
      if (d > 80) expect(a[k]).toBe(13);
    }
  });
});

describe("circleToPaint", () => {
  it("is the circle's soft shape, full paint being strength 20", () => {
    const [pw, ph] = paintSize(800, 800);
    const full = circleToPaint({ bone: "a", x: 402, y: 402, r: 100, s: 20 }, pw, ph);
    expect(full[100 * pw + 100]).toBe(255);
    expect(full[100 * pw + 125]).toBeGreaterThan(90);                    // 100 px out: e^-1 of full
    expect(full[100 * pw + 125]).toBeLessThan(98);
    const plain = circleToPaint({ bone: "a", x: 402, y: 402, r: 100, s: null }, pw, ph);
    expect(plain[100 * pw + 100]).toBe(13);                               // strength 1: a twentieth of full
    expect(circleToPaint({ bone: "a", x: 402, y: 402, r: 100, s: 40 }, pw, ph)[100 * pw + 100]).toBe(255);
  });
});

describe("fitDabs", () => {
  it("fits a soft blob: about full at its middle, nearly nothing well outside", () => {
    const [pw, ph] = paintSize(1920, 1080);
    const a = new Uint8Array(pw * ph);
    stroke(a, pw, ph, [[900, 500]], 240, false);
    const ds = fitDabs(a, pw, ph);
    expect(ds.length).toBeGreaterThan(0);
    expect(ds.length).toBeLessThanOrEqual(8);
    expect(Math.abs(pull(ds, 900, 500) - 20)).toBeLessThan(2);
    expect(pull(ds, 900 + 250, 500)).toBeLessThan(2);
  });

  it("keeps a plain circle turned into paint (its pull about 1)", () => {
    const [pw, ph] = paintSize(1920, 1080);
    const ds = fitDabs(circleToPaint({ bone: "a", x: 600, y: 420, r: 120, s: null }, pw, ph), pw, ph);
    expect(pull(ds, 600, 420)).toBeGreaterThan(0.85);
    expect(pull(ds, 600, 420)).toBeLessThan(1.15);
  });

  it("gives nothing for nothing painted", () => {
    expect(fitDabs(new Uint8Array(480 * 270), 480, 270)).toEqual([]);
  });

  it("takes under 100 ms for a 1920 x 1080 picture's bone", () => {
    const [pw, ph] = paintSize(1920, 1080);
    const a = new Uint8Array(pw * ph);
    stroke(a, pw, ph, [[300, 300], [600, 380]], 120, false);
    stroke(a, pw, ph, [[1200, 700]], 300, false);
    stroke(a, pw, ph, [[1600, 200], [1650, 400]], 60, false);
    fitDabs(a, pw, ph);                                                   // warm up the JIT
    const t = performance.now();
    fitDabs(a, pw, ph);
    expect(performance.now() - t).toBeLessThan(100);
  });
});

describe("capDabs", () => {
  it("keeps 32, the weakest gone first, naming their bones", () => {
    const dabs: Record<string, Dab[]> = {};
    for (let b = 0; b < 5; b++) dabs[`b${b}`] = Array.from({ length: 8 }, (_, i): Dab => [i, b, 10, b === 4 ? 0.5 + i * 0.01 : 5 + i]);
    const { dabs: kept, cut } = capDabs(dabs);
    expect(Object.values(kept).flat().length).toBe(32);
    expect(kept.b4 ?? []).toEqual([]);
    expect(cut).toEqual(["b4"]);
    expect(capDabs({ a: [[1, 1, 1, 1]] })).toEqual({ dabs: { a: [[1, 1, 1, 1]] }, cut: [] });
  });
});

describe("paintStroke", () => {
  it("turns a bone's circle into paint on its first stroke, in one model, the old one untouched (undo)", () => {
    const m = rig();
    const a = startPaint(m, "arm");
    const [pw, ph] = paintSize(1920, 1080);
    expect(a[Math.round((420 - 2) / 4) * pw + Math.round((600 - 2) / 4)]).toBe(13);   // the circle, as paint
    stroke(a, pw, ph, [[640, 500]], 60, false);
    const { model } = paintStroke(m, "arm", a);
    expect(model.paint?.arm).toBe(toBase64(a));
    expect(model.dabs?.arm?.length).toBeGreaterThan(0);
    expect(model.skin.find((c) => c.bone === "arm")).toMatchObject({ x: 600, y: 420, r: 120, s: 0.001 });
    expect(m.skin.find((c) => c.bone === "arm")?.s).toBeNull();          // the model before: as it was
    expect(m.paint).toBeUndefined();
    expect(startPaint(model, "arm")).toEqual(a);                         // the next stroke starts from the painting
  });

  it("gives a bone with no circle a token one at its pivot", () => {
    const a = startPaint(rig(), "sleeve");
    expect(a.every((v) => v === 0)).toBe(true);
    stroke(a, 480, 270, [[560, 520]], 80, false);
    const { model } = paintStroke(rig(), "sleeve", a);
    expect(model.skin.find((c) => c.bone === "sleeve")).toEqual({ bone: "sleeve", x: 600, y: 450, r: 20, s: 0.001 });
  });

  it("drops the painting and dabs when everything is erased, the token circle kept", () => {
    const a = startPaint(rig(), "arm");
    stroke(a, 480, 270, [[600, 500]], 80, false);
    const painted = paintStroke(rig(), "arm", a).model;
    const { model } = paintStroke(painted, "arm", new Uint8Array(480 * 270));
    expect(model.paint?.arm).toBeUndefined();
    expect(model.dabs?.arm).toBeUndefined();
    expect(model.skin.find((c) => c.bone === "arm")?.s).toBe(0.001);
  });

  it("says when the cap left dabs out", () => {
    let m: RigModel = { ...rig(), dabs: Object.fromEntries(Array.from({ length: 4 }, (_, b) =>
      [`x${b}`, Array.from({ length: 8 }, (): Dab => [1, 1, 10, 50])])) };
    m = { ...m, bones: [...m.bones, ...[0, 1, 2, 3].map((b) => ({ name: `x${b}`, parent: "root", px: 0, py: 0, used: [] }))] };
    const a = startPaint(m, "arm");
    stroke(a, 480, 270, [[600, 500]], 200, false);
    const { model, note } = paintStroke(m, "arm", a);
    expect(Object.values(model.dabs ?? {}).flat().length).toBe(32);
    expect(note).toContain("arm");
    expect(note).toContain("32");
  });
});

describe("paintChanges and base64", () => {
  it("writes what changed or is new, removes what went", () => {
    expect(paintChanges({ a: "x", b: "y" }, { b: "z", c: "w" })).toEqual({ write: ["b", "c"], remove: ["a"] });
    expect(paintChanges({ a: "x" }, { a: "x" })).toEqual({ write: [], remove: [] });
  });

  it("round-trips bytes", () => {
    const a = new Uint8Array([0, 1, 254, 255, 13]);
    expect(fromBase64(toBase64(a))).toEqual(a);
  });
});

describe("the window's helpers", () => {
  it("sends the sidecar the model without its paintings (the kit reads only dabs)", () => {
    const m = { ...rig(), paint: { arm: "AAAA" }, dabs: { arm: [[1, 1, 5, 1]] as Dab[] } };
    const k = withoutPaint(m);
    expect("paint" in k).toBe(false);
    expect(k.dabs).toEqual(m.dabs);
    expect(m.paint).toEqual({ arm: "AAAA" });
  });

  it("shows faint paint brighter, full paint as full, nothing as nothing", () => {
    expect(shownPaint(0)).toBe(0);
    expect(shownPaint(255)).toBe(255);
    expect(shownPaint(13)).toBeGreaterThan(50);
  });
});

describe("review fixes (1.3 C)", () => {
  it("removes what is on disk and gone from the model, even when the window forgot what it wrote", () => {
    // the Rigs section left and came back: nothing remembered, but the sidecar's list of paintings on disk is kept
    expect(paintChanges({}, { b: "z" }, ["a", "b"])).toEqual({ write: ["b"], remove: ["a"] });
    expect(paintChanges({ a: "x" }, {}, [])).toEqual({ write: [], remove: ["a"] });
  });

  it("counts a painting that couldn't be written as not saved", () => {
    const reopened = { ...rig(), painted: ["arm"] };
    const { model, saved } = savedAfter(reopened, { arm: "A", sleeve: "B" }, { arm: "A" });
    expect(model.paint).toEqual({ arm: "A", sleeve: "B" });
    expect(JSON.parse(saved).paint).toEqual({ arm: "A" });            // the sleeve's still to save: the rig stays dirty
    expect(savedAfter(reopened, undefined, {}).model).toBe(reopened);
  });

  // 1.3C (the minors swept, 2026-12-13): a stroke released during a save's awaits kept its painting, lost its dabs
  it("keeps a stroke made while the save ran, its dabs too, and the rig still to save", () => {
    const reopened = { ...rig(), painted: [] };                       // read back: the stroke wasn't in what was sent
    const meanwhile: RigModel = { ...rig(), paint: { arm: "A" }, dabs: { arm: [[600, 420, 50, 1]] } };
    const { model, saved } = savedAfter(reopened, meanwhile.paint, {}, meanwhile);
    expect(model.paint).toEqual({ arm: "A" });
    expect(model.dabs).toEqual({ arm: [[600, 420, 50, 1]] });
    expect(JSON.stringify(model)).not.toBe(saved);                     // the stroke is still to save
    expect(savedAfter(reopened, { arm: "A" }, { arm: "A" }, null).model).toEqual({ ...reopened, paint: { arm: "A" } });
  });

  it("refuses to paint a bone whose name can't be a painting's file", () => {
    const m: RigModel = { ...rig(), bones: [...rig().bones, { name: "Arm-2", parent: "root", px: 1, py: 1, used: [] }] };
    expect(() => paintStroke(m, "Arm-2", new Uint8Array(480 * 270).fill(9))).toThrow(/a to z/);
  });
});

describe("dabs without a painting (1.3 C review)", () => {
  it("start the next stroke from the dabs, so painting more keeps them", () => {
    const m: RigModel = { ...rig(), skin: [rig().skin[0], { bone: "arm", x: 600, y: 420, r: 120, s: 0.001 }],
                          dabs: { arm: [[602, 422, 60, 20]] } };
    const a = startPaint(m, "arm");
    expect(a[105 * 480 + 150]).toBeGreaterThan(240);                  // the dab's middle: full paint
    stroke(a, 480, 270, [[900, 800]], 40, false);                      // a stroke somewhere else
    const { model } = paintStroke(m, "arm", a);
    expect(Math.abs(pull(model.dabs!.arm, 602, 422) - 20)).toBeLessThan(2);
  });
});

describe("a filled region (1.3 C review)", () => {
  it("keeps its pull inside: under 1 from 40 px past the painted edge, owned in the middle", () => {
    const [pw, ph] = paintSize(1920, 1080);
    const a = new Uint8Array(pw * ph);
    for (let y = 460; y <= 640; y += 20) stroke(a, pw, ph, [[810, y], [1110, y]], 100, false);
    const ds = fitDabs(a, pw, ph);
    const row = Math.floor(550 / 4), col = Math.floor(960 / 4);
    let left = pw, right = 0, top = ph, bottom = 0;
    for (let i = 0; i < pw; i++) if (a[row * pw + i] > 0) { left = Math.min(left, i); right = Math.max(right, i); }
    for (let j = 0; j < ph; j++) if (a[j * pw + col] > 0) { top = Math.min(top, j); bottom = Math.max(bottom, j); }
    for (const d of [40, 80, 160]) {
      expect(pull(ds, right * 4 + 4 + d, 550), `right +${d}`).toBeLessThan(1);
      expect(pull(ds, left * 4 - d, 550), `left -${d}`).toBeLessThan(1);
      expect(pull(ds, 960, bottom * 4 + 4 + d), `bottom +${d}`).toBeLessThan(1);
      expect(pull(ds, 960, top * 4 - d), `top -${d}`).toBeLessThan(1);
    }
    for (const [x, y] of [[960, 550], [820, 470], [1100, 630]]) expect(pull(ds, x, y), `${x},${y}`).toBeGreaterThan(5);
  });
});
