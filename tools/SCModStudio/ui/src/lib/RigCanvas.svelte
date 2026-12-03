<script lang="ts">
  // The rig on its picture: the bones as dots joined to their parents, each reach circle dashed with a handle at its
  // centre and one on its edge, the pinned edges as shaded bands. Move drags a bone or a circle's handles; Add bone
  // puts a new bone under the selected one where you click; Circle drags a reach circle out from the selected bone.
  import type { MaskDraw, Point } from "./masks";
  import { addBone, dragStarted, hit, moveBone, setCircle, type Hit, type RigModel } from "./rig";

  let { model, url, selected, tool, nextName, onchange, onselect, onerror, mask = null, overlay = null, onmask }: {
    model: RigModel;
    url: string | null;
    selected: string | null;
    tool: "move" | "add" | "circle" | "mask";
    nextName: () => string;
    onchange: (m: RigModel) => void;
    onselect: (name: string | null) => void;
    onerror: (message: string) => void;
    mask?: MaskDraw | null;
    overlay?: string | null;       // the chosen mask's picture, shown over the rig at half strength
    onmask?: (m: MaskDraw) => void;
  } = $props();
  let maskDrag: { kind: "point"; i: number } | { kind: "box"; from: Point } | null = null;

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
    const p = toPicture(e);
    if (tool === "add") {
      const name = nextName();
      const parent = selected ?? model.bones[0].name;
      if (attempt(() => addBone(model, name, parent, p.x, p.y))) onselect(name);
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
    if (tool === "mask") return maskMove(e);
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

  function up() {
    drag = null;
    start = null;
    maskDrag = null;
  }

  $effect(() => {
    void W;
    if (svg) scale = svg.getScreenCTM()?.a ?? 1;
  });
  const dot = $derived(4.5 / scale);
</script>

<svg bind:this={svg} viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMid meet" role="application"
     aria-label="The rig on its picture" class:add={tool === "add" || tool === "mask"} onpointerdown={down}
     onpointermove={move} onpointerup={up} onpointercancel={up} oncontextmenu={maskRemove}>
  <rect class="blank" x="0" y="0" width={W} height={H} />
  {#if url}<image href={url} x="0" y="0" width={W} height={H} />{/if}
  {#if overlay}<image class="overlay" href={overlay} x="0" y="0" width={W} height={H} />{/if}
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
  {#each model.bones as b (b.name)}
    <circle class="bone" class:on={b.name === selected} cx={b.px} cy={b.py} r={dot * 1.2} />
    <text class="name" x={b.px + dot * 2} y={b.py - dot * 2} font-size={dot * 2.2}>{b.name}</text>
  {/each}
  {#if tool === "mask" && mask}
    {#if mask.mode === "polygon"}
      <polygon class="draft" points={mask.points.map((p) => p.join(",")).join(" ")} />
      {#each mask.points as [x, y], i (i)}<rect class="handle" x={x - dot} y={y - dot} width={dot * 2} height={dot * 2} />{/each}
    {:else if mask.box}
      <rect class="draft" x={mask.box[0]} y={mask.box[1]} width={mask.box[2] - mask.box[0]} height={mask.box[3] - mask.box[1]} />
    {/if}
  {/if}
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
    fill: var(--accent);
  }
  .overlay {
    opacity: 0.5;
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
