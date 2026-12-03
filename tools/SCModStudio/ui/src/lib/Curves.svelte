<script lang="ts">
  // A bone's three channels over the stroke (x, y, turn), each drawn to its own scale, straight between the keys (as
  // the game plays them below Extreme), with the deepest moment marked.
  import type { Tracks } from "./motion";

  let { keys, length, mark }: { keys: Tracks | undefined; length: number; mark: number | null } = $props();

  const W = 600, H = 70;
  const lines = $derived.by(() => {
    if (!keys || !(length > 0)) return [];
    const chans: [string, string, { time: number; v: number }[]][] = [
      ["x", "var(--primary)", (keys.translate ?? []).map((k) => ({ time: k.time, v: k.x }))],
      ["y", "var(--accent)", (keys.translate ?? []).map((k) => ({ time: k.time, v: k.y }))],
      ["turn", "var(--warn)", (keys.rotate ?? []).map((k) => ({ time: k.time, v: k.turn }))],
    ];
    return chans.filter(([, , pts]) => pts.length).map(([name, colour, pts]) => {
      const most = Math.max(...pts.map((p) => Math.abs(p.v)));
      const at = (v: number) => H / 2 - (most > 0 ? (v / most) * (H / 2 - 4) : 0);
      return { name, colour, most, d: pts.map((p) => `${(p.time / length) * W},${at(p.v)}`).join(" ") };
    });
  });
</script>

<div class="curves">
  <svg viewBox="0 0 {W} {H}" preserveAspectRatio="none" aria-label="The bone's moves over the stroke">
    <line class="mid" x1="0" y1={H / 2} x2={W} y2={H / 2} />
    {#if mark !== null}<line class="deep" x1={mark * W} y1="0" x2={mark * W} y2={H} />{/if}
    {#each lines as l (l.name)}<polyline points={l.d} style="stroke: {l.colour}" />{/each}
  </svg>
  <div class="legend">
    {#each lines as l (l.name)}<span style="color: {l.colour}">{l.name} ±{Math.round(l.most * 100) / 100}</span>{/each}
    {#if !lines.length}<span class="muted">This bone doesn't move in this animation.</span>{/if}
  </div>
</div>

<style>
  .curves {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  svg {
    width: 100%;
    height: 70px;
    background: var(--sunken);
    border-radius: var(--radius);
  }
  polyline {
    fill: none;
    stroke-width: 2;
    vector-effect: non-scaling-stroke;
  }
  .mid {
    stroke: var(--border);
    vector-effect: non-scaling-stroke;
  }
  .deep {
    stroke: var(--accent);
    stroke-dasharray: 4 3;
    vector-effect: non-scaling-stroke;
  }
  .legend {
    display: flex;
    gap: var(--space-3);
    font-size: var(--size-small);
    font-family: var(--font-mono);
  }
  .muted {
    color: var(--muted);
    font-family: inherit;
  }
</style>
