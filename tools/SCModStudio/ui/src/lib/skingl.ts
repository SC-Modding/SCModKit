// The Preview's drawing: the kit's own skin shader (its GLSL text, from the sidecar's rig.preview) in the frame
// Ren'Py runs it in (renpy.geometry and renpy.texture, renpy/common/_shaders.rpym), on a grid mesh of the quality tier's
// size, the picture stretched over the rig's size and drawn with premultiplied alpha, as the kit's SCMKRigLayer does.
import { type KitRig, type Pose } from "./kitrig";
import { fit } from "./rig";
import type { View } from "./view";

export interface Shader { variables: string; code: string }

/** The kit's variables and vertex code, unchanged, between Ren'Py's geometry (vertex_0, vertex_100) and texture
 *  (vertex_200) parts: the skin's code is Ren'Py's vertex_50. */
export function vertexSource(sh: Shader): string {
  return "precision highp float;\nuniform mat4 u_transform;\nattribute vec2 a_tex_coord;\nvarying vec2 v_tex_coord;\n" +
    sh.variables + "\nvoid main() {\ngl_Position = a_position;\n" + sh.code +
    "\ngl_Position = u_transform * gl_Position;\nv_tex_coord = a_tex_coord;\n}\n";
}

/** renpy.texture's fragment. */
export const FRAGMENT = "precision mediump float;\nuniform sampler2D tex0;\nuniform float u_alpha;\nvarying vec2 v_tex_coord;\n" +
  "void main() {\ngl_FragColor = texture2D(tex0, v_tex_coord) * u_alpha;\n}\n";

/** Ren'Py's grid_mesh(cols, rows) over a w x h picture: cols x rows points, evenly spaced, two triangles a cell;
 *  positions in the picture's pixels (y down), texture coordinates 0 to 1. */
export function gridMesh(w: number, h: number, cols: number, rows: number): { pos: Float32Array; uv: Float32Array; index: Uint16Array } {
  const pos = new Float32Array(cols * rows * 2), uv = new Float32Array(cols * rows * 2);
  for (let j = 0; j < rows; j++) {
    for (let i = 0; i < cols; i++) {
      const k = (j * cols + i) * 2;
      pos[k] = (i * w) / (cols - 1);
      pos[k + 1] = (j * h) / (rows - 1);
      uv[k] = i / (cols - 1);
      uv[k + 1] = j / (rows - 1);
    }
  }
  const index = new Uint16Array((cols - 1) * (rows - 1) * 6);
  let n = 0;
  for (let j = 0; j < rows - 1; j++) {
    for (let i = 0; i < cols - 1; i++) {
      const a = j * cols + i, b = a + 1, c = a + cols, d = c + 1;
      index.set([a, b, c, b, d, c], n);
      n += 6;
    }
  }
  return { pos, uv, index };
}

/** The skin shader's uniforms for a pose, as SCMKRigLayer writes them: the floor, the pinned edges, the size, and per
 *  drawn bone (in the drawn list's order, the kit's) its circle and strength, its matrix as (a, c, b, d) and its move. */
export function skinUniforms(rig: KitRig, drawn: string[], pose: Pose, mapped: number[] = []): Record<string, number[]> {
  const u: Record<string, number[]> = { u_floor: [rig.floor], u_pin: [...rig.pin], u_size: [rig.size[0], rig.size[1]] };
  let j = 0;
  drawn.forEach((bone, i) => {
    const [a, b, c, d, tx, ty] = pose[bone];
    if (!mapped.includes(i)) {                                             // 1.3 D: a mapped bone's pull is its map
      for (const dab of rig.dabs[bone] ?? []) u[`u_d${j++}`] = [...dab];   // 1.3 C: its dabs, counted over the bones
      const [cx, cy, r] = rig.circle[bone];
      u[`u_c${i}`] = [cx, cy, r, rig.strength[bone]];
    }
    u[`u_m${i}`] = [a, c, b, d];
    u[`u_t${i}`] = [tx, ty];
  });
  return u;
}

/** Ren'Py's u_transform here: the picture's pixels (y down) to clip space, fitted into the canvas (column-major). */
export function fitTransform(w: number, h: number, boxW: number, boxH: number): Float32Array {
  return viewTransform({ x: 0, y: 0, w, h }, boxW, boxH);
}

/** The same for a view of the picture (1.3.1's zoom): the view's rectangle fitted into the canvas, its centre at the
 *  canvas's centre. */
export function viewTransform(v: View, boxW: number, boxH: number): Float32Array {
  const f = fit(v.w, v.h, boxW, boxH);
  const scale = f.scale, dx = f.dx - v.x * f.scale, dy = f.dy - v.y * f.scale;
  return new Float32Array([(2 * scale) / boxW, 0, 0, 0, 0, (-2 * scale) / boxH, 0, 0, 0, 0, 1, 0,
                           (2 * dx) / boxW - 1, 1 - (2 * dy) / boxH, 0, 1]);
}

/** A plain grid of the rig's size, bent when there is no picture: the motion still shows. */
export function plainGrid(w: number, h: number): HTMLCanvasElement {
  const c = document.createElement("canvas");
  c.width = w;
  c.height = h;
  const g = c.getContext("2d");
  if (g) {
    g.fillStyle = "rgba(148, 163, 184, 0.25)";
    g.fillRect(0, 0, w, h);
    g.strokeStyle = "rgba(100, 116, 139, 0.9)";
    g.lineWidth = Math.max(1, Math.round(Math.min(w, h) / 400));
    const step = Math.max(20, Math.round(Math.min(w, h) / 12));
    g.beginPath();
    for (let x = 0; x <= w; x += step) {
      g.moveTo(x, 0);
      g.lineTo(x, h);
    }
    for (let y = 0; y <= h; y += step) {
      g.moveTo(0, y);
      g.lineTo(w, y);
    }
    g.stroke();
  }
  return c;
}

const NO_WEBGL = "This PC can't draw the preview (WebGL is off). Editing still works.";
const LOST = "The graphics card stopped drawing the preview (its context was lost). Leave Preview and come back.";

/** One canvas drawing the kit's skin: error is "" while it can draw, else why not, in plain words; onerror hears it
 *  too when it comes later (the graphics card lost the context). */
export class SkinDrawer {
  error = "";
  private gl: WebGLRenderingContext | null;
  private prog: WebGLProgram | null = null;
  private shaderKey = "";
  private pos: WebGLBuffer | null = null;
  private uv: WebGLBuffer | null = null;
  private index: WebGLBuffer | null = null;
  private count = 0;
  private indexType = 0x1403;                 // UNSIGNED_SHORT; UNSIGNED_INT for a mesh of more points (the mesh step)
  private tex: WebGLTexture | null = null;
  private maps: WebGLBuffer[] = [];          // 1.3 D: a_m0 to a_m3, the mapped bones' values at each point
  private wpos: WebGLBuffer | null = null;   // 1.4.5 part 2: a_wpos, each point's spread point (a spread part's pass)
  private enabled: number[] = [];            // the attribute arrays the last draw turned on
  // stage 2: a cut picture draws in passes (its base, then each part), each its own shader, picture and mapped values
  // over the one mesh; the fields above are the pass in use, the others wait here
  private passes = new Map<string, { prog: WebGLProgram | null; shaderKey: string; tex: WebGLTexture | null; maps: WebGLBuffer[];
                                      wpos: WebGLBuffer | null }>();
  private pass = "main";
  private readonly lost = (e: Event) => {
    e.preventDefault();
    this.fail(LOST);
  };

  constructor(private readonly canvas: HTMLCanvasElement, private readonly onerror?: (message: string) => void) {
    // the drawing is kept after it's shown, so a check (or a screenshot) can read it back
    this.gl = canvas.getContext("webgl", { alpha: true, premultipliedAlpha: true, preserveDrawingBuffer: true }) as WebGLRenderingContext | null;
    if (!this.gl) {
      this.fail(NO_WEBGL);
      return;
    }
    canvas.addEventListener("webglcontextlost", this.lost);
  }

  private fail(message: string): void {
    this.error = message;
    this.onerror?.(message);
  }

  private compile(type: number, src: string): WebGLShader | null {
    const gl = this.gl!;
    const s = gl.createShader(type)!;
    gl.shaderSource(s, src);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
      this.fail(`The graphics card refused the kit's shader: ${gl.getShaderInfoLog(s) ?? ""}`.trim());
      gl.deleteShader(s);
      return null;
    }
    return s;
  }

  /** Stage 2: the pass the next calls set and draw (made on first use; "main" at the start): its own shader, picture
   *  and mapped values, over the mesh all passes share. */
  usePass(key: string): void {
    if (key === this.pass) return;
    this.passes.set(this.pass, { prog: this.prog, shaderKey: this.shaderKey, tex: this.tex, maps: this.maps, wpos: this.wpos });
    const next = this.passes.get(key) ?? { prog: null, shaderKey: "", tex: null, maps: [], wpos: null };
    this.passes.delete(key);
    ({ prog: this.prog, shaderKey: this.shaderKey, tex: this.tex, maps: this.maps, wpos: this.wpos } = next);
    this.pass = key;
  }

  /** Stage 2: the passes not in `keep` let go (a cut taken away, another bone cut): their shader and picture. */
  keepPasses(keep: string[]): void {
    const gl = this.gl;
    for (const [key, p] of [...this.passes]) {
      if (keep.includes(key)) continue;
      if (gl) {
        for (const b of p.maps) gl.deleteBuffer(b);
        if (p.wpos) gl.deleteBuffer(p.wpos);
        if (p.tex) gl.deleteTexture(p.tex);
        if (p.prog) gl.deleteProgram(p.prog);
      }
      this.passes.delete(key);
    }
  }

  /** The kit's shader for this many drawn bones; false (and error says why) when the card refuses it. */
  setShader(sh: Shader): boolean {
    const gl = this.gl;
    if (!gl || this.error) return false;
    const key = sh.variables + sh.code;
    if (key === this.shaderKey && this.prog) return true;
    const v = this.compile(gl.VERTEX_SHADER, vertexSource(sh));
    const f = v && this.compile(gl.FRAGMENT_SHADER, FRAGMENT);
    if (!v || !f) return false;
    const p = gl.createProgram()!;
    gl.attachShader(p, v);
    gl.attachShader(p, f);
    gl.linkProgram(p);
    gl.deleteShader(v);
    gl.deleteShader(f);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) {
      this.fail(`The graphics card couldn't link the kit's shader: ${gl.getProgramInfoLog(p) ?? ""}`.trim());
      gl.deleteProgram(p);
      return false;
    }
    if (this.prog) gl.deleteProgram(this.prog);
    this.prog = p;
    this.shaderKey = key;
    return true;
  }

  /** The mesh: cols x rows points over the rig's w x h. */
  setGrid(w: number, h: number, cols: number, rows: number): void {
    const gl = this.gl;
    if (!gl) return;
    const m = gridMesh(w, h, cols, rows);
    const put = (old: WebGLBuffer | null, target: number, data: ArrayBufferView) => {
      if (old) gl.deleteBuffer(old);
      const b = gl.createBuffer();
      gl.bindBuffer(target, b);
      gl.bufferData(target, data, gl.STATIC_DRAW);
      return b;
    };
    this.pos = put(this.pos, gl.ARRAY_BUFFER, m.pos);
    this.uv = put(this.uv, gl.ARRAY_BUFFER, m.uv);
    this.index = put(this.index, gl.ELEMENT_ARRAY_BUFFER, m.index);
    this.count = m.index.length;
    this.indexType = gl.UNSIGNED_SHORT;
  }

  /** The mesh step: a tier's mesh (meshBuffers: positions, texture places, indices) instead of a grid. */
  setMesh(m: { pos: Float32Array; uv: Float32Array; index: Uint16Array | Uint32Array }): void {
    const gl = this.gl;
    if (!gl) return;
    if (m.index instanceof Uint32Array && !gl.getExtension("OES_element_index_uint")) {
      this.error = "This graphics card can't draw a mesh this big here; the game still can.";
      return;
    }
    const put = (old: WebGLBuffer | null, target: number, data: ArrayBufferView) => {
      if (old) gl.deleteBuffer(old);
      const b = gl.createBuffer();
      gl.bindBuffer(target, b);
      gl.bufferData(target, data, gl.STATIC_DRAW);
      return b;
    };
    this.pos = put(this.pos, gl.ARRAY_BUFFER, m.pos);
    this.uv = put(this.uv, gl.ARRAY_BUFFER, m.uv);
    this.index = put(this.index, gl.ELEMENT_ARRAY_BUFFER, m.index);
    this.count = m.index.length;
    this.indexType = m.index instanceof Uint32Array ? gl.UNSIGNED_INT : gl.UNSIGNED_SHORT;
  }

  /** The mapped bones' values (1.3 D, mapAttributes: one vec4 buffer per a_m{k}, a point each), or null for none. */
  setMaps(bufs: Float32Array[] | null): void {
    const gl = this.gl;
    if (!gl) return;
    for (const b of this.maps) gl.deleteBuffer(b);
    this.maps = (bufs ?? []).map((data) => {
      const b = gl.createBuffer()!;
      gl.bindBuffer(gl.ARRAY_BUFFER, b);
      gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
      return b;
    });
  }

  /** 1.4.5 part 2: this pass's spread points (spreadPositions: x y a point of the mesh), or null for none. */
  setWpos(data: Float32Array | null): void {
    const gl = this.gl;
    if (!gl) return;
    if (this.wpos) gl.deleteBuffer(this.wpos);
    this.wpos = null;
    if (!data) return;
    const b = gl.createBuffer()!;
    gl.bindBuffer(gl.ARRAY_BUFFER, b);
    gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
    this.wpos = b;
  }

  /** The picture (stretched over the rig's size, as the kit does), or null for a plain grid. */
  setPicture(source: TexImageSource | null, w: number, h: number): void {
    const gl = this.gl;
    if (!gl) return;
    if (this.tex) gl.deleteTexture(this.tex);
    this.tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, this.tex);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, source ?? plainGrid(w, h));
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  }

  /** One frame: the uniforms (skinUniforms) and the picture-to-screen matrix (fitTransform); `clear` false draws over
   *  what's there, `alpha` under 1 draws it faint (step 1.3 B: the pose's ghosts). */
  draw(uniforms: Record<string, number[]>, transform: Float32Array, opts: { clear?: boolean; alpha?: number } = {}): void {
    const gl = this.gl;
    if (!gl || this.error || !this.prog || !this.tex || !this.count) return;
    gl.viewport(0, 0, this.canvas.width, this.canvas.height);
    if (opts.clear !== false) {
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT);
    }
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.useProgram(this.prog);
    for (const at of this.enabled) gl.disableVertexAttribArray(at);     // another shader's arrays left on: off
    this.enabled = [];
    const attr = (name: string, buf: WebGLBuffer | null, size = 2) => {
      const at = gl.getAttribLocation(this.prog!, name);
      if (at < 0 || !buf) return;
      gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      gl.enableVertexAttribArray(at);
      gl.vertexAttribPointer(at, size, gl.FLOAT, false, 0, 0);
      this.enabled.push(at);
    };
    attr("a_position", this.pos);
    attr("a_tex_coord", this.uv);
    this.maps.forEach((b, k) => attr(`a_m${k}`, b, 4));
    attr("a_wpos", this.wpos, 2);
    gl.uniformMatrix4fv(gl.getUniformLocation(this.prog, "u_transform"), false, transform);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, this.tex);
    gl.uniform1i(gl.getUniformLocation(this.prog, "tex0"), 0);
    gl.uniform1f(gl.getUniformLocation(this.prog, "u_alpha"), opts.alpha ?? 1);
    for (const [name, v] of Object.entries(uniforms)) {
      const at = gl.getUniformLocation(this.prog, name);
      if (v.length === 1) gl.uniform1f(at, v[0]);
      else if (v.length === 2) gl.uniform2fv(at, v);
      else gl.uniform4fv(at, v);
    }
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, this.index);
    gl.drawElements(gl.TRIANGLES, this.count, this.indexType, 0);
  }

  /** Lets the graphics card go: its buffers, picture and shader, and the context itself. */
  dispose(): void {
    const gl = this.gl;
    this.canvas.removeEventListener?.("webglcontextlost", this.lost);
    if (!gl) return;
    for (const b of [this.pos, this.uv, this.index, this.wpos, ...this.maps]) if (b) gl.deleteBuffer(b);
    this.maps = [];
    if (this.tex) gl.deleteTexture(this.tex);
    if (this.prog) gl.deleteProgram(this.prog);
    for (const p of this.passes.values()) {
      for (const b of p.maps) gl.deleteBuffer(b);
      if (p.wpos) gl.deleteBuffer(p.wpos);
      if (p.tex) gl.deleteTexture(p.tex);
      if (p.prog) gl.deleteProgram(p.prog);
    }
    this.passes.clear();
    this.pos = this.uv = this.index = this.tex = this.prog = this.wpos = null;
    (gl.getExtension("WEBGL_lose_context") as { loseContext(): void } | null)?.loseContext();
    this.gl = null;
  }
}
