<script lang="ts">
  import type { Snippet } from "svelte";

  let { title = "", children, wide = false }: { title?: string; children: Snippet; wide?: boolean } = $props();
</script>

<section class="card" class:wide>
  {#if title}<h2>{title}</h2>{/if}
  {@render children()}
</section>

<style>
  .card {
    background: var(--surface);
    border-radius: var(--radius-big);
    padding: var(--space-4);
    box-shadow: 0 1px 2px var(--shadow);
  }
  h2 {
    margin: 0 0 var(--space-3);
    font-size: var(--size-title);
    font-weight: 600;
  }
</style>
