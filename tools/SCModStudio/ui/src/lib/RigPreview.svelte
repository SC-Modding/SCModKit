<script lang="ts">
  // The rig playing on its picture: the kit's skin shader in WebGL (skingl.ts), posed by the kit's maths (kitrig.ts)
  // at the clock's place in the stroke, at the quality tier's mesh, bones drawn, frame rate, samples, smooth keys and
  // springs, as the game draws it. The posed bones' pivots are drawn over it (each dot carries data-x and data-y, the
  // pivot on the picture). Leaving stops the frames and lets the graphics card go.
  import { onDestroy, onMount } from "svelte";

  import type { Clock } from "./clock";
  import { KitRig } from "./kitrig";
  import type { PreviewData } from "./rig";
  import { gridMesh, SkinDrawer, skinUniforms, viewTransform } from "./skingl";
  import type { View } from "./view";
  import { mapAttributes, type Maps } from "./maps";
  import { meshAttributes, meshBuffers, type TierMesh } from "./mesh";
  import { isDrag } from "./posing";
  import type { CutView } from "./cutview";
  import { mapValueAt, meshValueAt, spreadNeed, spreadPositions, spreadValues } from "./spread";

  let { preview, url, note = "", anim, tier, clock, amount, showBones, ontick, posing = null, ghosts = [], pickable = false,
        onpick, ondrag, maps = null, view = null, mesh = null, cut = null }: {
    preview: PreviewData;
    /** stage 2: the cut picture's base and parts (cutview.ts), drawn in passes as the game draws them; null: uncut */
    cut?: CutView | null;
    /** the zoomed view of the picture (1.3.1), null for all of it */
    view?: View | null;
    /** the mesh step: the tier's mesh (built from the model's paintings), drawn instead of the grid; null for none */
    mesh?: TierMesh | null;
    /** the paintings at the grids' points (1.3 D: what maps.json holds), from the model being edited */
    maps?: Maps | null;
    url: string | null;
    note?: string;           // why the picture isn't there (a plain grid bends instead), shown on the canvas
    anim: string;
    tier: string;
    clock: Clock;
    amount: number;
    showBones: boolean;
    ontick?: (phase: number, t: number) => void;
    /** posing by dragging (step 1.3 B): the rig as drawn with this part posed (turn clockwise, dx, dy px) */
    posing?: { bone: string; turn: number; dx: number; dy: number } | null;
    /** the posed part's two sides, drawn faint under it */
    ghosts?: { turn: number; dx: number; dy: number }[];
    /** the bones' dots shown and clickable, and drags on the picture reported */
    pickable?: boolean;
    onpick?: (bone: string) => void;
    ondrag?: (stage: "start" | "move" | "end" | "cancel", at: [number, number], shift: boolean,
              toParent?: (bone: string, dx: number, dy: number) => [number, number]) => void;
  } = $props();
  let overlay = $state<SVGSVGElement | null>(null);
  let dragging = false;
  let pressClient: [number, number] = [0, 0];

  // a pointer on the picture, in the picture's pixels (the overlay has the canvas's fit)
  function toPicture(e: PointerEvent): [number, number] {
    const m = overlay?.getScreenCTM();
    if (!m) return [0, 0];
    const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(m.inverse());
    return [p.x, p.y];
  }

  function down(e: PointerEvent) {
    if (!pickable || e.button !== 0) return;
    const name = (e.target as Element | null)?.getAttribute?.("data-name");
    if (name) return onpick?.(name);
    dragging = true;
    pressClient = [e.clientX, e.clientY];
    (e.currentTarget as Element).setPointerCapture(e.pointerId);
    ondrag?.("start", toPicture(e), e.shiftKey, (bone, dx, dy) => (rig ? rig.toParent(bone, dx, dy) : [dx, dy]));
  }

  function move(e: PointerEvent) {
    if (!dragging) return;
    if ((e.buttons & 1) === 0) return cancel();                // the button came up elsewhere (a switch of window)
    ondrag?.("move", toPicture(e), e.shiftKey);
  }

  function up(e: PointerEvent) {
    if (!dragging) return;
    dragging = false;
    // a press with a shake under 4 screen px is a click: nothing posed
    if (!isDrag(pressClient, [e.clientX, e.clientY])) return ondrag?.("cancel", toPicture(e), e.shiftKey);
    ondrag?.("end", toPicture(e), e.shiftKey);
  }

  function cancel() {
    if (!dragging) return;
    dragging = false;
    ondrag?.("cancel", [0, 0], false);
  }

  let box = $state<HTMLDivElement | null>(null);
  let canvas = $state<HTMLCanvasElement | null>(null);
  let drawer = $state.raw<SkinDrawer | null>(null);
  let message = $state("");
  let pivots = $state<{ name: string; parent: string | null; x: number; y: number }[]>([]);
  let frame = 0;
  let last = 0;
  let gone = false;

  const rig = $derived.by(() => {
    try {
      return preview.skeleton && preview.skin ? new KitRig(preview.skeleton, preview.skin) : null;
    } catch (e) {
      return null;
    }
  });
  const W = $derived(rig?.size[0] ?? 1);
  const H = $derived(rig?.size[1] ?? 1);
  const knobs = $derived(preview.knobs?.[tier]);
  const drawn = $derived(preview.drawn?.[tier] ?? []);
  // the drawn bones drawn by their painting at this tier (1.3 D: the kit's choice, from the preview), their indices
  // painted bones drawn by their values: on the tier's mesh at every tier (the mesh step), else on the grid at High and up
  const mappedNames = $derived(mesh || knobs?.paint_maps ? (preview.mapped?.[tier] ?? []) : []);
  const mapped = $derived(mappedNames.map((n) => drawn.indexOf(n)).filter((i) => i >= 0));
  // stage 2: the base of a cut picture draws the skin without the cut bones (the kit's shader for it from the preview);
  // drawn cut only when the preview's bones left out are the cut's
  const cutOn = $derived(!!cut && !!preview.cut && cut.leaveOut.join() === preview.cut.leave_out.join());
  const baseDrawn = $derived(cutOn ? (preview.cut!.drawn[tier] ?? []) : []);
  const baseMappedNames = $derived(cutOn && (mesh || knobs?.paint_maps) ? (preview.cut!.mapped[tier] ?? []) : []);
  const baseMapped = $derived(baseMappedNames.map((n) => baseDrawn.indexOf(n)).filter((i) => i >= 0));

  onMount(() => {
    // a later failure (the graphics card lost the context) is said on the canvas, and the frozen bones go
    drawer = new SkinDrawer(canvas!, (m) => {
      message = m;
      pivots = [];
    });
    message = drawer.error;
    const sized = () => {
      const r = window.devicePixelRatio || 1;
      canvas!.width = Math.max(1, Math.round(box!.clientWidth * r));
      canvas!.height = Math.max(1, Math.round(box!.clientHeight * r));
    };
    sized();
    const ro = new ResizeObserver(sized);
    ro.observe(box!);
    frame = requestAnimationFrame(tick);
    return () => ro.disconnect();
  });

  onDestroy(() => {
    gone = true;
    cancelAnimationFrame(frame);
    drawer?.dispose();
    drawer = null;
  });

  // the tier's shader (by how many bones it draws, and their dabs: 1.3 C) and mesh
  $effect(() => {
    if (!drawer || !rig || !knobs) return;
    const sh = preview.shaders?.[preview.layouts?.[tier] ?? String(drawn.length)];
    if (!sh) {
      message = `The kit gave no shader for ${drawn.length} bones.`;
      return;
    }
    drawer.usePass("main");
    drawer.setShader(sh);
    const valuesOf = (names: string[]) => (mesh ? (names.length ? meshAttributes(mesh, names) : null)
      : (names.length && maps ? mapAttributes(maps, `${knobs.grid[0]}x${knobs.grid[1]}`, names) : null));
    if (mesh) drawer.setMesh(meshBuffers(mesh, W, H));
    else drawer.setGrid(W, H, knobs.grid[0], knobs.grid[1]);
    drawer.setMaps(valuesOf(mappedNames));
    let said = "";
    if (cutOn) {
      const baseSh = preview.shaders?.[preview.cut!.layouts[tier]];
      if (!baseSh) said = `The kit gave no shader for the cut picture's ${baseDrawn.length} bones.`;
      drawer.usePass("base");
      if (baseSh) drawer.setShader(baseSh);
      drawer.setMaps(valuesOf(baseMappedNames));
      // (1.4.5 part 2) each part as the kit bends it: "base" as the base, "whole" by the whole skin, "spread" by the
      // whole skin read at its spread points (the "_w" shader, a_wpos, the mapped values read there)
      const spreadSh = preview.spread ? preview.shaders?.[preview.spread[tier]] : undefined;
      const geo = mesh ? meshBuffers(mesh, W, H) : gridMesh(W, H, knobs.grid[0], knobs.grid[1]);
      const gridKey = `${knobs.grid[0]}x${knobs.grid[1]}`;
      const valueAt = (bone: string, x: number, y: number) => (mesh ? meshValueAt(mesh, bone, x, y)
        : maps?.grids[gridKey]?.[bone] ? mapValueAt(maps.grids[gridKey][bone], knobs.grid[0], knobs.grid[1], W, H, x, y) : 0);
      for (const p of cut!.parts) {
        drawer.usePass(`part:${p.name}`);
        if (p.how === "base") {
          if (baseSh) drawer.setShader(baseSh);
          drawer.setMaps(valuesOf(baseMappedNames));
          drawer.setWpos(null);
        } else if (p.how === "spread" && spreadSh && p.spread) {
          drawer.setShader(spreadSh);
          const need = spreadNeed(geo.pos, geo.index, p.box);
          const wpos = spreadPositions(p.spread.paint, p.spread.pw, p.spread.ph, geo.pos, need);
          const vals = valuesOf(mappedNames);
          drawer.setMaps(vals ? spreadValues(vals, mappedNames, geo.pos, wpos, need, valueAt) : null);
          drawer.setWpos(wpos);
        } else {
          drawer.setShader(sh);
          drawer.setMaps(valuesOf(mappedNames));
          drawer.setWpos(null);
        }
      }
      drawer.usePass("main");
    }
    message = drawer.error || said;
  });

  // stage 2: the cut picture's base and parts, each its own pass's picture (passes no longer drawn let go)
  $effect(() => {
    const d = drawer, c = cutOn ? cut : null;
    d?.keepPasses(["main", ...(c ? ["base", ...c.parts.map((p) => `part:${p.name}`)] : [])]);
    if (!d || !c) return;
    d.usePass("base");
    d.setPicture(new ImageData(c.base.data as Uint8ClampedArray<ArrayBuffer>, c.base.width, c.base.height), W, H);
    for (const p of c.parts) {
      d.usePass(`part:${p.name}`);
      d.setPicture(new ImageData(p.picture.data as Uint8ClampedArray<ArrayBuffer>, p.picture.width, p.picture.height), W, H);
    }
    d.usePass("main");
  });

  // the picture, stretched over the rig's size as the kit does; a plain grid without one
  $effect(() => {
    const d = drawer, u = url, w = W, h = H;
    if (!d) return;
    if (!u) {
      d.setPicture(null, w, h);
      return;
    }
    let stale = false;
    const img = new Image();
    img.src = u;
    img.decode().then(() => {
      if (!stale && !gone) d.setPicture(img, w, h);
    }, () => {
      if (!stale && !gone) d.setPicture(null, w, h);
    });
    return () => {
      stale = true;
    };
  });

  function tick(now: number) {
    if (gone) return;
    frame = requestAnimationFrame(tick);
    if (!drawer || !rig || !knobs || !canvas || drawer.error) return;
    if (knobs.rate && now - last < 1000 / knobs.rate - 1) return;           // the tier's frame rate (0: every frame)
    last = now;
    const length = rig.durations[anim] ?? 0;
    const phase = clock.phase();
    const t = phase * length;
    const fit = viewTransform(view ?? { x: 0, y: 0, w: W, h: H }, canvas.width, canvas.height);
    let pose;
    // the picture in this pose: as one layer, or (stage 2) a cut picture's base, then its parts over it
    const drawPicture = (d: SkinDrawer, r: KitRig, at: ReturnType<KitRig["pose"]>) => {
      if (!cutOn) return d.draw(skinUniforms(r, drawn, at, mapped), fit);
      d.usePass("base");
      d.draw(skinUniforms(r, baseDrawn, at, baseMapped), fit);
      for (const p of cut!.parts) {
        d.usePass(`part:${p.name}`);
        if (p.how === "base") d.draw(skinUniforms(r, baseDrawn, at, baseMapped), fit, { clear: false });
        else d.draw(skinUniforms(r, drawn, at, mapped), fit, { clear: false });
      }
      d.usePass("main");
    };
    if (posing) {
      // posing: the rig as drawn with the part where the drag has it, then its two sides faint over it (the rest of
      // the rig lines up with itself, so only the part shows doubled; under an opaque picture they'd never show)
      const r = rig, p = posing;
      pose = r.posed(p.bone, p.turn, p.dx, p.dy, amount);
      drawPicture(drawer, r, pose);
      for (const g of ghosts) drawer.draw(skinUniforms(r, drawn, r.posed(p.bone, g.turn, g.dx, g.dy, amount), mapped), fit, { clear: false, alpha: 0.3 });
    } else {
      pose = rig.pose(t, anim, amount, knobs.samples, knobs.smooth_keys, knobs.springs);
      drawPicture(drawer, rig, pose);
    }
    if (drawer.error) message = drawer.error;
    pivots = showBones || pickable ? rig.bones.map((name) => {
      const [x, y] = rig.pivot(pose, name);
      return { name, parent: rig.parent[name], x, y };
    }) : [];
    ontick?.(phase, t);
  }

  const at = $derived(Object.fromEntries(pivots.map((p) => [p.name, p])));
  const dot = $derived(box ? 4.5 * Math.max((view?.w ?? W) / Math.max(1, box.clientWidth), (view?.h ?? H) / Math.max(1, box.clientHeight)) : 4);
</script>

<div class="preview" class:pickable bind:this={box} role="application" aria-label="The rig playing"
     onpointerdown={down} onpointermove={move} onpointerup={up} onpointercancel={cancel} onlostpointercapture={cancel}>
  <canvas bind:this={canvas}></canvas>
  <svg bind:this={overlay} viewBox={view ? `${view.x} ${view.y} ${view.w} ${view.h}` : `0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid meet" aria-hidden="true">
  {#if (showBones || pickable) && pivots.length}
      {#each pivots as p (p.name)}
        {#if p.parent && at[p.parent]}<line class="limb" x1={at[p.parent].x} y1={at[p.parent].y} x2={p.x} y2={p.y} />{/if}
      {/each}
      {#each pivots as p (p.name)}
        <circle class="bone" class:on={posing?.bone === p.name} cx={p.x} cy={p.y} r={dot * (pickable ? 1.6 : 1)}
                data-name={p.name} data-x={p.x} data-y={p.y} />
      {/each}
  {/if}
  </svg>
  {#if message || note}<p class="message">{message || note}</p>{/if}
</div>

<style>
  .preview {
    position: relative;
    width: 100%;
    height: 100%;
    background: var(--sunken);
  }
  canvas,
  svg {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    display: block;
  }
  svg {
    pointer-events: none;
  }
  .pickable {
    cursor: grab;
  }
  .pickable .bone {
    pointer-events: all;
    cursor: pointer;
  }
  .bone.on {
    stroke: var(--accent);
    stroke-width: 4;
  }
  .limb {
    stroke: var(--text);
    stroke-width: 2;
    opacity: 0.7;
    vector-effect: non-scaling-stroke;
  }
  .bone {
    fill: var(--primary);
    stroke: var(--panel);
    stroke-width: 1.5;
    vector-effect: non-scaling-stroke;
  }
  .message {
    position: absolute;
    inset: auto 12px 12px 12px;
    margin: 0;
    padding: 8px 12px;
    border-radius: 8px;
    background: var(--panel);
    color: var(--text);
    border: 1px solid var(--border);
  }
</style>
