<script lang="ts">
  // One of the game's pictures, for a rig (1.2.1): typed or chosen from every name (no cap), from the Browse window,
  // and shown below once it names a picture of the game's, read by reference, never copied.
  import Combo from "./Combo.svelte";
  import PictureBrowser from "./PictureBrowser.svelte";

  let { value = $bindable(""), names, load, placeholder = "images/scenes/.../body.png" }: {
    value?: string;
    names: string[];
    load: (name: string) => Promise<string | null>;
    placeholder?: string;
  } = $props();

  let browsing = $state(false);
  let shown = $state<string | null>(null);
  let note = $state("");

  // the preview follows what is typed, a moment after typing stops (not a load per key)
  $effect(() => {
    const name = String(value ?? "").trim();
    const known = names.includes(name);
    let url: string | null = null;
    let gone = false;
    const t = setTimeout(async () => {
      if (!name) {
        note = "";
        return;
      }
      if (!known) {
        note = "Not one of the game's pictures (yet).";
        return;
      }
      url = await load(name);
      if (gone) {
        if (url) URL.revokeObjectURL(url);
        return;
      }
      shown = url;
      note = url ? "" : "Can't show it.";
    }, 300);
    return () => {
      gone = true;
      clearTimeout(t);
      if (shown) URL.revokeObjectURL(shown);
      shown = null;
    };
  });

  function folderOf(n: string): string {
    const i = n.lastIndexOf("/");
    return i > 0 ? n.slice(0, i) : "";
  }
</script>

<div class="field">
  <div class="row">
    <Combo bind:value options={names} {placeholder} label="The game's picture" />
    <button type="button" onclick={() => (browsing = true)} disabled={!names.length}>Browse…</button>
  </div>
  {#if shown}
    <img class="shown" src={shown} alt={value} />
  {:else if note}
    <p class="note">{note}</p>
  {/if}
</div>
{#if browsing}
  <PictureBrowser {names} {load} chosen={value} start={folderOf(value) || "images/scenes"}
                  onpick={(n) => { value = n; browsing = false; }} oncancel={() => (browsing = false)} />
{/if}

<style>
  .field {
    display: grid;
    gap: 6px;
    min-width: 0;
  }
  .row {
    display: flex;
    gap: 8px;
    min-width: 0;
  }
  .shown {
    max-width: 100%;
    max-height: 220px;
    object-fit: contain;
    justify-self: start;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: repeating-conic-gradient(#0000 0 25%, #8882 0 50%) 0 0 / 16px 16px;
  }
  .note {
    margin: 0;
    color: var(--muted);
    font-size: var(--size-small);
  }
</style>
