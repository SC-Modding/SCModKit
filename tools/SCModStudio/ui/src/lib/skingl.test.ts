// The preview's drawing without a graphics card: the kit's shader in Ren'Py's frame, the grid mesh, the uniforms as
// the kit writes them, the picture-to-screen matrix, and what it says when it can't draw.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

import { KitRig } from "./kitrig";
import { fitTransform, gridMesh, SkinDrawer, skinUniforms, vertexSource } from "./skingl";

const fx = JSON.parse(readFileSync(new URL("./fixtures/kitrig.json", import.meta.url), "utf-8"));

// a WebGL context that does nothing; `over` replaces what a test needs
function fakeGl(over: Record<string, unknown>): unknown {
  return new Proxy({}, {
    get: (_, p) => (typeof p === "string" && p in over ? over[p] : typeof p === "string" && /^[A-Z0-9_]+$/.test(p) ? p : () => ({})),
  });
}

function fakeCanvas(gl: unknown): HTMLCanvasElement & { fire(name: string): void } {
  const on: Record<string, (e: Event) => void> = {};
  return { getContext: () => gl, addEventListener: (n: string, f: (e: Event) => void) => (on[n] = f), removeEventListener() {},
           width: 100, height: 100, fire: (n: string) => on[n]?.({ preventDefault() {} } as Event) } as unknown as
    HTMLCanvasElement & { fire(name: string): void };
}

describe("skin drawing", () => {
  it("prelude_wraps_the_kit_text", () => {
    const src = vertexSource(fx.shader3);
    const lines = src.split("\n");
    expect(lines.slice(0, 4)).toEqual(["precision highp float;", "uniform mat4 u_transform;", "attribute vec2 a_tex_coord;",
                                       "varying vec2 v_tex_coord;"]);
    const v = src.indexOf(fx.shader3.variables), main = src.indexOf("void main() {\ngl_Position = a_position;\n");
    const c = src.indexOf(fx.shader3.code), end = src.indexOf("gl_Position = u_transform * gl_Position;\nv_tex_coord = a_tex_coord;\n}");
    expect(v).toBeGreaterThan(0);
    expect(main).toBeGreaterThan(v);
    expect(c).toBeGreaterThan(main);
    expect(end).toBeGreaterThan(c);
  });

  it("grid_mesh", () => {
    const m = gridMesh(800, 600, 3, 2);
    expect(m.pos.length / 2).toBe(6);
    expect(m.index.length / 3).toBe(4);
    expect([m.pos[0], m.pos[1]]).toEqual([0, 0]);
    expect([m.pos[10], m.pos[11]]).toEqual([800, 600]);
    expect([m.pos[2], m.pos[3], m.uv[2], m.uv[3]]).toEqual([400, 0, 0.5, 0]);
    expect([m.uv[10], m.uv[11]]).toEqual([1, 1]);
    expect(Math.max(...m.index)).toBe(5);
  });

  it("uniforms_order", () => {
    const rig = new KitRig(fx.skeleton, fx.skin);
    const pose = rig.pose(0, "thrust");
    pose.root = [1, 2, 3, 4, 5, 6];
    const u = skinUniforms(rig, ["root", "hip"], pose);
    expect(u.u_m0).toEqual([1, 3, 2, 4]);                                      // the kit's (a, c, b, d)
    expect(u.u_t0).toEqual([5, 6]);
    expect(u.u_c0).toEqual([400, 300, 500, 1]);
    expect(u.u_c1).toEqual([500, 350, 120, 2]);                                // its strength
    expect(u.u_c2).toBeUndefined();
    expect(u.u_floor).toEqual([0.03]);
    expect(u.u_pin).toEqual([0, 40, 0, 30]);
    expect(u.u_size).toEqual([800, 600]);
  });

  it("fit_transform", () => {
    const m = fitTransform(800, 600, 400, 400);                                // scale 0.5, 50 px above and below
    const clip = (x: number, y: number) =>
      [m[0] * x + m[4] * y + m[12], m[1] * x + m[5] * y + m[13]].map((v) => Math.round(v * 1e6) / 1e6);
    expect(clip(0, 0)).toEqual([-1, 0.75]);                                    // a mat4 is float32: 6 places
    expect(clip(800, 600)).toEqual([1, -0.75]);
    expect([m[10], m[15]]).toEqual([1, 1]);
  });

  it("no_webgl_says_so", () => {
    const d = new SkinDrawer(fakeCanvas(null));
    expect(d.error).toBe("This PC can't draw the preview (WebGL is off). Editing still works.");
    d.dispose();
  });

  it("a_lost_context_says_so", () => {
    // the graphics card resets: the canvas must say so, not go blank
    const said: string[] = [];
    const c = fakeCanvas(fakeGl({}));
    const d = new SkinDrawer(c, (m) => said.push(m));
    c.fire("webglcontextlost");
    expect(d.error).toBe("The graphics card stopped drawing the preview (its context was lost). Leave Preview and come back.");
    expect(said).toEqual([d.error]);
  });

  it("a_refused_shader_says_so", () => {
    const gl = fakeGl({ getShaderParameter: () => false, getShaderInfoLog: () => "ERROR: 0:3: 'u_c9' : bad" });
    const d = new SkinDrawer(fakeCanvas(gl));
    expect(d.error).toBe("");
    expect(d.setShader(fx.shader3)).toBe(false);
    expect(d.error).toBe("The graphics card refused the kit's shader: ERROR: 0:3: 'u_c9' : bad");
  });

  it("keeps a program and texture per pass (stage 2: a cut picture's base and parts)", () => {
    let programs = 0, textures = 0;
    const used: unknown[] = [], bound: unknown[] = [];
    const gl = fakeGl({
      getShaderParameter: () => true, getProgramParameter: () => true,
      createProgram: () => ({ program: ++programs }), createTexture: () => ({ texture: ++textures }),
      useProgram: (p: unknown) => used.push(p), bindTexture: (_: unknown, t: unknown) => bound.push(t),
      getAttribLocation: () => -1, getExtension: () => ({}),
    });
    const d = new SkinDrawer(fakeCanvas(gl));
    d.setGrid(10, 10, 2, 2);
    d.setShader(fx.shader3);
    d.setPicture({} as TexImageSource, 10, 10);
    d.usePass("base");
    d.setShader(fx.shader3);
    d.setPicture({} as TexImageSource, 10, 10);
    expect([programs, textures]).toEqual([2, 2]);
    d.usePass("main");
    used.length = bound.length = 0;
    d.draw({}, fitTransform(10, 10, 100, 100));
    d.usePass("base");
    d.draw({}, fitTransform(10, 10, 100, 100), { clear: false });
    expect(used).toEqual([{ program: 1 }, { program: 2 }]);
    expect(bound.filter((t) => t)).toEqual([{ texture: 1 }, { texture: 2 }]);
    d.usePass("base");
    expect([programs, textures]).toEqual([2, 2]);           // made once
  });

  it("lets go of the passes it no longer draws", () => {
    const gone: unknown[] = [];
    let n = 0;
    const gl = fakeGl({
      getShaderParameter: () => true, getProgramParameter: () => true,
      createProgram: () => ({ program: ++n }), createTexture: () => ({ texture: n }),
      deleteProgram: (p: unknown) => gone.push(p), deleteTexture: (t: unknown) => gone.push(t), getExtension: () => ({}),
    });
    const d = new SkinDrawer(fakeCanvas(gl));
    for (const pass of ["base", "part:arm", "part:leg"]) {
      d.usePass(pass);
      d.setShader(fx.shader3);
      d.setPicture({} as TexImageSource, 10, 10);
    }
    d.usePass("main");
    d.keepPasses(["main", "base", "part:arm"]);
    expect(gone).toEqual(expect.arrayContaining([{ program: 3 }, { texture: 3 }]));  // part:leg's
    expect(gone).toHaveLength(2);
    d.usePass("part:leg");                                     // made again if wanted
    expect(d.setShader(fx.shader3)).toBe(true);
  });

  it("spread shader reads weights at a_wpos", () => {
    // 1.4.5 part 2: the kit's "_w" shader (kitmath's, in the fixture) reads the weights at a_wpos; the drawer gives a
    // part's pass its spread points there
    const w = fx.shader3_w;
    expect(w.variables).toContain("attribute vec2 a_wpos;");
    expect(w.code).toContain("vec2 q = a_wpos;");
    expect(w.code).toContain("d = q - u_c0.xy;");
    expect(w.code).toContain("mat2(u_m0.xy, u_m0.zw) * p + u_t0");
    expect(vertexSource(w)).toContain(w.variables);
    const bound: [string, unknown][] = [], data: unknown[] = [];
    let buffers = 0;
    const gl = fakeGl({
      getShaderParameter: () => true, getProgramParameter: () => true, getExtension: () => ({}),
      createProgram: () => ({}), createTexture: () => ({}), createBuffer: () => ({ buffer: ++buffers }),
      getAttribLocation: (_: unknown, name: string) => (["a_position", "a_tex_coord", "a_wpos"].indexOf(name)),
      bindBuffer: (_: unknown, b: unknown) => bound.push(["bind", b]),
      vertexAttribPointer: (at: number, size: number) => bound.push(["attr", [at, size]]),
      bufferData: (_: unknown, d: unknown) => data.push(d),
    });
    const d = new SkinDrawer(fakeCanvas(gl));
    d.setGrid(10, 10, 2, 2);
    d.usePass("part:arm");
    d.setShader(w);
    d.setPicture({} as TexImageSource, 10, 10);
    const wpos = new Float32Array([1, 2, 3, 4, 5, 6, 7, 8]);
    d.setWpos(wpos);
    expect(data).toContain(wpos);
    bound.length = 0;
    d.draw({}, fitTransform(10, 10, 100, 100));
    expect(bound).toContainEqual(["attr", [2, 2]]);                     // a_wpos, two floats a point
    d.usePass("main");
    d.setShader(fx.shader3);
    d.setPicture({} as TexImageSource, 10, 10);
    bound.length = 0;
    d.draw({}, fitTransform(10, 10, 100, 100));
    expect(bound).not.toContainEqual(["attr", [2, 2]]);                 // the main pass has none
  });
});
