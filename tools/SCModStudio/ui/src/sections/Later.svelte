<script lang="ts">
  import Icon from "../lib/Icon.svelte";
  import type { Section } from "../lib/sections";

  let { section }: { section: Section } = $props();
</script>

<div class="later">
  <div class="tile"><Icon name={section.icon} size={26} /></div>
  <h2>{section.label}</h2>
  <p>{section.about}</p>
  <span class="badge">Comes in {section.comes}</span>
  {#if section.id !== "rigs"}<p class="hint">Until then the Mod Maker (tools\SCModMaker) does it.</p>{/if}
</div>

<style>
  .later {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    gap: var(--space-2);
    margin: 80px auto 0;
    max-width: 380px;
  }
  .tile {
    display: grid;
    place-items: center;
    width: 56px;
    height: 56px;
    border-radius: 14px;
    background: color-mix(in srgb, var(--tile-3) 25%, var(--surface));
    color: var(--tile-3);
  }
  h2 {
    margin: var(--space-2) 0 0;
    font-size: 18px;
  }
  p {
    margin: 0;
    color: var(--muted);
  }
  .badge {
    margin: var(--space-2) 0;
    padding: 3px var(--space-3);
    border-radius: 12px;
    background: var(--surface);
    color: var(--accent);
    font-size: var(--size-small);
    font-weight: 600;
  }
  .hint {
    font-size: var(--size-small);
    color: var(--faint);
  }
</style>
