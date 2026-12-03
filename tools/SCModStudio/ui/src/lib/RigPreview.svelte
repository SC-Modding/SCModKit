<script lang="ts">
  // The rig playing on its picture: the kit's skin shader in WebGL (skingl.ts), posed by the kit's maths (kitrig.ts)
  // at the clock's place in the stroke, at the quality tier's mesh, bones drawn, frame rate, samples, smooth keys and
  // springs, as the game draws it. The posed bones' pivots are drawn over it (each dot carries data-x and data-y, the
  // pivot on the picture). Leaving stops the frames and lets the graphics card go.
  import { onDestroy, onMount } from "svelte";

  import type { Clock } from "./clock";
  import { KitRig } from "./kitrig";
  import type { PreviewData } from "./rig";
  import { fitTransform, SkinDrawer, skinUniforms } from "./skingl";

  let { preview, url, note = "", anim, tier, clock, amount, showBones, ontick }: {
    preview: PreviewData;
    url: string | null;
    note?: string;           // why the picture isn't there (a plain grid bends instead), shown on the canvas
    anim: string;
    tier: string;
    clock: Clock;
    amount: number;
    showBones: boolean;
    ontick?: (phase: number, t: number) => void;
  } = $props();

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

  // the tier's shader (by how many bones it draws) and mesh
  $effect(() => {
    if (!drawer || !rig || !knobs) return;
    const sh = preview.shaders?.[String(drawn.length)];
    if (!sh) {
      message = `The kit gave no shader for ${drawn.length} bones.`;
      return;
    }
    drawer.setShader(sh);
    drawer.setGrid(W, H, knobs.grid[0], knobs.grid[1]);
    message = drawer.error;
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
    const pose = rig.pose(t, anim, amount, knobs.samples, knobs.smooth_keys, knobs.springs);
    drawer.draw(skinUniforms(rig, drawn, pose), fitTransform(W, H, canvas.width, canvas.height));
    if (drawer.error) message = drawer.error;
    pivots = showBones ? rig.bones.map((name) => {
      const [x, y] = rig.pivot(pose, name);
      return { name, parent: rig.parent[name], x, y };
    }) : [];
    ontick?.(phase, t);
  }

  const at = $derived(Object.fromEntries(pivots.map((p) => [p.name, p])));
  const dot = $derived(box ? 4.5 * Math.max(W / Math.max(1, box.clientWidth), H / Math.max(1, box.clientHeight)) : 4);
</script>

<div class="preview" bind:this={box}>
  <canvas bind:this={canvas} aria-label="The rig playing"></canvas>
  {#if showBones && pivots.length}
    <svg viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMid meet" aria-hidden="true">
      {#each pivots as p (p.name)}
        {#if p.parent && at[p.parent]}<line class="limb" x1={at[p.parent].x} y1={at[p.parent].y} x2={p.x} y2={p.y} />{/if}
      {/each}
      {#each pivots as p (p.name)}
        <circle class="bone" cx={p.x} cy={p.y} r={dot} data-name={p.name} data-x={p.x} data-y={p.y} />
      {/each}
    </svg>
  {/if}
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
