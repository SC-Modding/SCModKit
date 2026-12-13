<script lang="ts">
  // The rig on its picture: the bones as dots joined to their parents, each reach circle dashed with a handle at its
  // centre and one on its edge, the pinned edges as shaded bands. Move drags a bone or a circle's handles; Add bone
  // is a drag from the joint to the tip of the part (1.3: the page makes the bone, or places one again); Circle drags
  // a reach circle out from the selected bone.
  import type { MaskDraw, Point } from "./masks";
  import { boneColour } from "./reach";
  import type { View } from "./view";
  import { addEnded, dragStarted, hit, moveBone, setCircle, type Hit, type RigModel } from "./rig";

  let { model, url, selected, tool, placing = null, onadd, onchange, onselect, onerror, mask = null, overlay = null,
        onmask, tint = null, onpoint, brush = null, onpaint, paintOverlay = null, view = null, meshLines = null }: {
    model: RigModel;
    /** the zoomed view of the picture (1.3.1), null for all of it */
    view?: View | null;
    /** the mesh step: the Mesh view's edges (meshPath), drawn over the picture; null when off */
    meshLines?: string | null;
    url: string | null;
    selected: string | null;
    tool: "move" | "add" | "circle" | "mask" | "paint";
    /** a bone being placed again (its warning's fix): the Add drag places it instead of adding one */
    placing?: string | null;
    onadd: (from: [number, number], to: [number, number]) => void;
    onchange: (m: RigModel) => void;
    onselect: (name: string | null) => void;
    onerror: (message: string) => void;
    mask?: MaskDraw | null;
    overlay?: string | null;       // the chosen mask's picture, shown over the rig at half strength
    onmask?: (m: MaskDraw) => void;
    /** What moves (1.3): the picture tinted by the bones' shares, and where the pointer is on the picture */
    tint?: string | null;
    onpoint?: (x: number, y: number) => void;
    /** Paint (1.3 C): the brush's size (picture px); each move's points (picture px), and done on release */
    brush?: { size: number } | null;
    onpaint?: (points: [number, number][], done: boolean) => void;
    /** the selected bone's painting over the picture (its pixels a quarter of the picture's: w x h picture px) */
    paintOverlay?: { url: string; w: number; h: number } | null;
  } = $props();
  let painting: [number, number] | null = null;           // where the brush was last, while a stroke runs
  let hover = $state<[number, number] | null>(null);       // where the brush is, for its ring
  let maskDrag: { kind: "point"; i: number } | { kind: "box"; from: Point } | null = null;
  let adding = $state<{ from: [number, number]; to: [number, number]; on: string | null } | null>(null);  // the Add drag
  const addLen = $derived(adding ? Math.hypot(adding.to[0] - adding.from[0], adding.to[1] - adding.from[1]) : 0);

  function maskDown(e: PointerEvent): void {
    if (!mask || !onmask) return;
    const p = toPicture(e);
    if (mask.mode === "box") {
      maskDrag = { kind: "box", from: [p.x, p.y] };
      onmask({ ...mask, box: [Math.round(p.x), Math.round(p.y), Math.round(p.x), Math.round(p.y)] });
    } else {
      const i = mask.points.findIndex(([x, y]) => Math.hypot(x - p.x, y - p.y) <= 8 / scale);
      if (i >= 0) maskDrag = { kind: "point", i };
      else onmask({ ...mask, points: [...mask.points, [Math.round(p.x), Math.round(p.y)]] });
    }
    svg!.setPointerCapture(e.pointerId);
  }

  function maskMove(e: PointerEvent): void {
    if (!mask || !onmask || !maskDrag) return;
    const p = toPicture(e);
    const d = maskDrag;
    if (d.kind === "point") {
      onmask({ ...mask, points: mask.points.map((q, j) => (j === d.i ? [Math.round(p.x), Math.round(p.y)] : q)) });
    } else {
      const [ax, ay] = d.from;
      onmask({ ...mask, box: [Math.round(Math.min(ax, p.x)), Math.round(Math.min(ay, p.y)),
                              Math.round(Math.max(ax, p.x)), Math.round(Math.max(ay, p.y))] });
    }
  }

  function maskRemove(e: MouseEvent): void {
    if (tool !== "mask" || !mask || !onmask || mask.mode !== "polygon") return;
    e.preventDefault();
    const p = toPicture(e as PointerEvent);
    const i = mask.points.findIndex(([x, y]) => Math.hypot(x - p.x, y - p.y) <= 8 / scale);
    if (i >= 0) onmask({ ...mask, points: mask.points.filter((_, j) => j !== i) });
  }

  let svg = $state<SVGSVGElement | null>(null);
  let scale = $state(1);
  let drag: Hit | { kind: "radius"; bone: string } | null = null;
  let start: [number, number] | null = null;      // where a press began: it moves things only once it is a drag

  const W = $derived(model.size[0]);
  const H = $derived(model.size[1]);
  const vb = $derived(view ?? { x: 0, y: 0, w: W, h: H });
  const at = $derived(Object.fromEntries(model.bones.map((b) => [b.name, b])));

  function toPicture(e: PointerEvent): { x: number; y: number } {
    const m = svg!.getScreenCTM()!;
    scale = m.a;
    const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(m.inverse());
    return { x: p.x, y: p.y };
  }

  function attempt(f: () => RigModel): boolean {
    try {
      onchange(f());
      return true;
    } catch (err) {
      onerror(err instanceof Error ? err.message : String(err));
      drag = null;
      return false;
    }
  }

  function down(e: PointerEvent) {
    if (tool === "mask") {
      if (e.button === 0) maskDown(e);
      return;
    }
    if (tool === "paint") {
      if (e.button !== 0 || !onpaint) return;
      if (!selected) return onerror("Select a bone, then paint where it moves the picture.");
      const p = toPicture(e);
      painting = [p.x, p.y];
      onpaint([[p.x, p.y]], false);
      svg!.setPointerCapture(e.pointerId);
      return;
    }
    const p = toPicture(e);
    if (tool === "add") {
      // a click on a bone picks it (as before); a drag, even from a bone (the root sits on the figure), adds
      const h = placing ? null : hit(model, p.x, p.y, scale);
      adding = { from: [p.x, p.y], to: [p.x, p.y], on: h?.kind === "bone" ? h.name : null };
      svg!.setPointerCapture(e.pointerId);
      return;
    }
    if (tool === "circle") {
      if (!selected) return onerror("Choose a bone first: its reach circle is drawn out from it.");
      // a new circle is drawn out from the bone; one it has keeps its centre and takes the new radius
      const b = at[selected];
      const old = model.skin.find((c) => c.bone === selected);
      const cx = old?.x ?? b.px, cy = old?.y ?? b.py;
      if (attempt(() => setCircle(model, selected!, { x: cx, y: cy, r: Math.hypot(p.x - cx, p.y - cy), s: old?.s ?? null }))) {
        drag = { kind: "radius", bone: selected };
        svg!.setPointerCapture(e.pointerId);
      }
      return;
    }
    drag = hit(model, p.x, p.y, scale);
    start = [e.clientX, e.clientY];
    if (drag?.kind === "bone") onselect(drag.name);
    else if (drag) onselect(drag.bone);
    else onselect(null);
    if (drag) svg!.setPointerCapture(e.pointerId);
  }

  function move(e: PointerEvent) {
    if (tint && onpoint) {
      const p = toPicture(e);
      onpoint(p.x, p.y);
    }
    if (tool === "mask") return maskMove(e);
    if (tool === "paint") {
      const p = toPicture(e);
      hover = [p.x, p.y];
      if (painting && onpaint) {
        onpaint([painting, [p.x, p.y]], false);
        painting = [p.x, p.y];
      }
      return;
    }
    if (adding) {
      const p = toPicture(e);
      adding = { ...adding, to: [p.x, p.y] };
      return;
    }
    if (!drag) return;
    if (start) {
      if (!dragStarted(e.clientX - start[0], e.clientY - start[1])) return;
      start = null;
    }
    const p = toPicture(e);
    const d = drag;
    if (d.kind === "bone") attempt(() => moveBone(model, d.name, p.x, p.y));
    else {
      const c = model.skin.find((x) => x.bone === d.bone)!;
      if (d.kind === "centre") attempt(() => setCircle(model, d.bone, { ...c, x: p.x, y: p.y }));
      else attempt(() => setCircle(model, d.bone, { ...c, r: Math.hypot(p.x - c.x, p.y - c.y) }));
    }
  }

  // a release, or a cancelled pointer (the system took it): a cancelled Add drag adds nothing
  function up(e: PointerEvent) {
    if (painting) {
      painting = null;
      onpaint?.([], true);
    }
    if (adding) {
      const a = adding;
      adding = null;
      const did = addEnded(a.from, a.to, a.on, e.type === "pointercancel");
      if (did === "select") onselect(a.on);
      else if (did === "add") onadd(a.from, a.to);
    }
    drag = null;
    start = null;
    maskDrag = null;
  }

  $effect(() => {
    void W;
    void vb;                       // 1.3.1: zoomed, the handles keep their size on screen
    if (svg) scale = svg.getScreenCTM()?.a ?? 1;
  });
  const dot = $derived(4.5 / scale);
</script>

<svg bind:this={svg} viewBox="{vb.x} {vb.y} {vb.w} {vb.h}" preserveAspectRatio="xMidYMid meet" role="application"
     aria-label="The rig on its picture" class:add={tool === "add" || tool === "mask" || tool === "paint"} onpointerdown={down}
     onpointermove={move} onpointerup={up} onpointercancel={up} oncontextmenu={maskRemove}
     onpointerleave={() => (hover = null)}>
  <rect class="blank" x="0" y="0" width={W} height={H} />
  {#if url}<image href={url} x="0" y="0" width={W} height={H} />{/if}
  {#if overlay}<image class="overlay" href={overlay} x="0" y="0" width={W} height={H} />{/if}
  {#if tint}<image href={tint} x="0" y="0" width={W} height={H} preserveAspectRatio="none" />{/if}
  {#if paintOverlay}<image class="paint" href={paintOverlay.url} x="0" y="0" width={paintOverlay.w} height={paintOverlay.h}
                           preserveAspectRatio="none" />{/if}
  {#if meshLines}<path class="mesh" d={meshLines} vector-effect="non-scaling-stroke" />{/if}
  {#if model.pin.left}<rect class="pin" x="0" y="0" width={model.pin.left} height={H} />{/if}
  {#if model.pin.right}<rect class="pin" x={W - model.pin.right} y="0" width={model.pin.right} height={H} />{/if}
  {#if model.pin.top}<rect class="pin" x="0" y="0" width={W} height={model.pin.top} />{/if}
  {#if model.pin.bottom}<rect class="pin" x="0" y={H - model.pin.bottom} width={W} height={model.pin.bottom} />{/if}
  {#each model.skin as c (c.bone)}
    <circle class="reach" class:on={c.bone === selected} cx={c.x} cy={c.y} r={c.r} />
    <rect class="handle" x={c.x - dot} y={c.y - dot} width={dot * 2} height={dot * 2} />
    <circle class="handle" cx={c.x + c.r} cy={c.y} r={dot} />
  {/each}
  {#each model.bones as b (b.name)}
    {#if b.parent && at[b.parent]}
      <line class="limb" x1={at[b.parent].px} y1={at[b.parent].py} x2={b.px} y2={b.py} />
    {/if}
  {/each}
  {#each model.bones as b, i (b.name)}
    <circle class="bone" class:on={b.name === selected} cx={b.px} cy={b.py} r={dot * 1.2} style="fill: {boneColour(i)}" />
    <text class="name" x={b.px + dot * 2} y={b.py - dot * 2} font-size={dot * 2.2}>{b.name}</text>
  {/each}
  {#if adding}
    <line class="adding" x1={adding.from[0]} y1={adding.from[1]} x2={adding.to[0]} y2={adding.to[1]} />
    <circle class="adding" cx={addLen < 8 ? adding.from[0] : (adding.from[0] + adding.to[0]) / 2}
            cy={addLen < 8 ? adding.from[1] : (adding.from[1] + adding.to[1]) / 2}
            r={addLen < 8 ? 40 : Math.max(20, addLen / 2)} />
    <circle class="bone" cx={adding.from[0]} cy={adding.from[1]} r={dot * 1.2} />
  {/if}
  {#if tool === "mask" && mask}
    {#if mask.mode === "polygon"}
      <polygon class="draft" points={mask.points.map((p) => p.join(",")).join(" ")} />
      {#each mask.points as [x, y], i (i)}<rect class="handle" x={x - dot} y={y - dot} width={dot * 2} height={dot * 2} />{/each}
    {:else if mask.box}
      <rect class="draft" x={mask.box[0]} y={mask.box[1]} width={mask.box[2] - mask.box[0]} height={mask.box[3] - mask.box[1]} />
    {/if}
  {/if}
  {#if tool === "paint" && brush && hover}<circle class="brush" cx={hover[0]} cy={hover[1]} r={brush.size / 2} />{/if}
</svg>

<style>
  svg {
    width: 100%;
    height: 100%;
    display: block;
    touch-action: none;
    user-select: none;
    cursor: default;
  }
  svg.add {
    cursor: crosshair;
  }
  .blank {
    fill: var(--sunken);
  }
  .adding {
    fill: color-mix(in srgb, var(--accent) 12%, transparent);
    stroke: var(--accent);
    stroke-width: 2;
    stroke-dasharray: 6 4;
    vector-effect: non-scaling-stroke;
  }
  .pin {
    fill: color-mix(in srgb, var(--warn) 22%, transparent);
  }
  .reach {
    fill: color-mix(in srgb, var(--accent) 6%, transparent);
    stroke: var(--accent);
    stroke-width: 1.5;
    stroke-dasharray: 6 5;
    vector-effect: non-scaling-stroke;
  }
  .reach.on {
    stroke-width: 2.5;
    fill: color-mix(in srgb, var(--accent) 14%, transparent);
  }
  .handle {
    fill: var(--panel);
    stroke: var(--accent);
    stroke-width: 1.5;
    vector-effect: non-scaling-stroke;
  }
  .limb {
    stroke: var(--text);
    stroke-width: 2;
    opacity: 0.8;
    vector-effect: non-scaling-stroke;
  }
  .bone {
    fill: var(--primary);
    stroke: var(--panel);
    stroke-width: 1.5;
    vector-effect: non-scaling-stroke;
  }
  .bone.on {
    stroke: var(--accent);                 /* a ring: each dot keeps its bone's colour (What moves) */
    stroke-width: 4;
    vector-effect: non-scaling-stroke;
  }
  .overlay {
    opacity: 0.5;
    pointer-events: none;
  }
  .paint {
    opacity: 0.6;
    pointer-events: none;
  }
  .mesh {
    fill: none;
    stroke: rgba(80, 200, 255, 0.55);
    stroke-width: 1;
    pointer-events: none;
  }
  .brush {
    fill: none;
    stroke: var(--accent);
    stroke-width: 1.5;
    vector-effect: non-scaling-stroke;
    pointer-events: none;
  }
  .draft {
    fill: color-mix(in srgb, var(--accent) 25%, transparent);
    stroke: var(--accent);
    stroke-width: 2;
    vector-effect: non-scaling-stroke;
  }
  .name {
    fill: var(--text);
    paint-order: stroke;
    stroke: var(--panel);
    stroke-width: 3;
    vector-effect: non-scaling-stroke;
    pointer-events: none;
  }
</style>
