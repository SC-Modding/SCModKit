<script lang="ts">
  import { ICONS } from "./icons";

  let { name, size = 16 }: { name: string; size?: number } = $props();
  const shape = $derived(ICONS[name] ?? {});
</script>

<svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
     stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  {#if shape.d}<path d={shape.d} />{/if}
  {#each shape.c ?? [] as [cx, cy, r], i (i)}<circle {cx} {cy} {r} />{/each}
</svg>

<style>
  svg {
    flex: none;
    display: block;
  }
</style>
