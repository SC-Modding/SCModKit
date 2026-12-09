<script lang="ts">
  // The game's pictures as thumbnails (1.2.1): folders on the left, a search, click to choose, double-click (or
  // Use it) to take it. Read where the game keeps them, by reference, and never copied: each thumbnail is made
  // small in memory as it scrolls into view, and let go when the window closes.
  import { onDestroy } from "svelte";
  import { browseList, folderTree } from "./pictures";

  let { names, load, title = "The game's pictures", start = "", chosen = "", onpick, oncancel }: {
    names: string[];
    load: (name: string) => Promise<string | null>;
    title?: string;
    start?: string;          // the folder it opens in
    chosen?: string;         // the picture already in the field
    onpick: (name: string) => void;
    oncancel: () => void;
  } = $props();

  // svelte-ignore state_referenced_locally
  let folder = $state(start);
  let query = $state("");
  // svelte-ignore state_referenced_locally
  let picked = $state(chosen);
  const folders = $derived(folderTree(names));
  const shown = $derived(browseList(names, folder, query));

  const thumbs = $state<Record<string, string | null>>({});
  const made = new Set<string>();
  const queue: string[] = [];
  let running = 0;
  let closed = false;

  async function thumb(name: string): Promise<string | null> {
    const full = await load(name);
    if (!full) return null;
    try {
      const img = new Image();
      img.src = full;
      await img.decode();
      const w = 240;
      const h = Math.max(1, Math.round((img.naturalHeight / img.naturalWidth) * w));
      const c = document.createElement("canvas");
      c.width = w;
      c.height = h;
      c.getContext("2d")!.drawImage(img, 0, 0, w, h);
      const blob = await new Promise<Blob | null>((r) => c.toBlob(r, "image/png"));
      return blob ? URL.createObjectURL(blob) : null;
    } catch {
      return null;
    } finally {
      URL.revokeObjectURL(full);
    }
  }

  function pump() {
    while (running < 4 && queue.length && !closed) {
      const name = queue.shift()!;
      running++;
      thumb(name).then((u) => {
        if (closed) {
          if (u) URL.revokeObjectURL(u);
        } else {
          thumbs[name] = u;
        }
      }).finally(() => {
        running--;
        pump();
      });
    }
  }

  // a tile asks for its thumbnail once it scrolls into view
  function lazy(node: HTMLElement, name: string) {
    const io = new IntersectionObserver((seen) => {
      if (seen.some((s) => s.isIntersecting) && !made.has(name)) {
        made.add(name);
        queue.push(name);
        pump();
        io.disconnect();
      }
    }, { rootMargin: "200px" });
    io.observe(node);
    return { destroy: () => io.disconnect() };
  }

  onDestroy(() => {
    closed = true;
    for (const u of Object.values(thumbs)) if (u) URL.revokeObjectURL(u);
  });

  function keys(e: KeyboardEvent) {
    if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      oncancel();
    } else if (e.key === "Enter" && picked) {
      e.preventDefault();
      e.stopPropagation();
      onpick(picked);
    }
  }

  function leaf(n: string) {
    return n.slice(n.lastIndexOf("/") + 1);
  }

  function focusSearch(node: HTMLInputElement) {
    node.focus();
  }
</script>

<div class="veil" role="presentation">
  <div class="browser" role="dialog" aria-modal="true" aria-label={title} tabindex="-1" onkeydown={keys}>
    <header>
      <h2>{title}</h2>
      <input class="search" bind:value={query} placeholder="Search (any part of the name)" use:focusSearch />
    </header>
    <div class="body">
      <nav class="folders">
        <button type="button" class:on={folder === ""} onclick={() => (folder = "")}>All <span>{names.length}</span></button>
        {#each folders as f (f.path)}
          <button type="button" class:on={folder === f.path} style="padding-left: {10 + f.depth * 14}px"
                  title={f.path} onclick={() => (folder = f.path)}>{f.name} <span>{f.count}</span></button>
        {/each}
      </nav>
      <div class="grid">
        {#each shown as n (n)}
          <button type="button" class="tile" class:on={picked === n} title={n} use:lazy={n}
                  onclick={() => (picked = n)} ondblclick={() => onpick(n)}>
            {#if thumbs[n]}<img src={thumbs[n]} alt={leaf(n)} />{:else}<span class="wait">{thumbs[n] === null ? "can't show" : "…"}</span>{/if}
            <span class="leaf">{leaf(n)}</span>
          </button>
        {:else}
          <p class="none">No picture here matches.</p>
        {/each}
      </div>
    </div>
    <footer>
      <span class="picked" title={picked}>{picked || "Click a picture to choose it."}</span>
      <span class="count">{shown.length} shown</span>
      <button type="button" onclick={oncancel}>Cancel</button>
      <button type="button" class="primary" disabled={!picked} onclick={() => onpick(picked)}>Use it</button>
    </footer>
  </div>
</div>

<style>
  .veil {
    position: fixed;
    inset: 0;
    display: grid;
    place-items: center;
    background: color-mix(in srgb, var(--bg) 65%, transparent);
    z-index: 40;
  }
  .browser {
    width: min(1100px, 94vw);
    height: min(760px, 90vh);
    display: grid;
    grid-template-rows: auto minmax(0, 1fr) auto;
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: var(--radius-big);
    box-shadow: 0 8px 32px var(--shadow);
  }
  header {
    display: flex;
    align-items: center;
    gap: var(--space-3, 12px);
    padding: 12px 16px;
    border-bottom: 1px solid var(--border);
  }
  h2 {
    margin: 0;
    font-size: var(--size-title);
    white-space: nowrap;
  }
  .search {
    flex: 1;
  }
  .body {
    display: grid;
    grid-template-columns: 220px minmax(0, 1fr);
    min-height: 0;
  }
  .folders {
    overflow-y: auto;
    border-right: 1px solid var(--border);
    padding: 6px 0;
  }
  .folders button {
    display: flex;
    justify-content: space-between;
    width: 100%;
    padding: 4px 10px;
    background: none;
    border: none;
    border-radius: 0;
    text-align: left;
    color: var(--text);
  }
  .folders button span {
    color: var(--muted);
    font-size: var(--size-small);
  }
  .folders button.on {
    background: color-mix(in srgb, var(--accent) 22%, transparent);
  }
  .grid {
    overflow-y: auto;
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
    grid-auto-rows: 130px;
    gap: 8px;
    padding: 10px;
    align-content: start;
  }
  .tile {
    display: grid;
    grid-template-rows: minmax(0, 1fr) auto;
    padding: 4px;
    background: var(--sunken);
    border: 2px solid transparent;
    border-radius: var(--radius);
    overflow: hidden;
  }
  .tile.on {
    border-color: var(--accent);
  }
  .tile img {
    width: 100%;
    height: 100%;
    object-fit: contain;
    background: repeating-conic-gradient(#0000 0 25%, #8882 0 50%) 0 0 / 16px 16px;
  }
  .wait {
    align-self: center;
    color: var(--muted);
  }
  .leaf {
    font-size: var(--size-small);
    color: var(--muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .none {
    color: var(--muted);
  }
  footer {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 10px 16px;
    border-top: 1px solid var(--border);
  }
  .picked {
    flex: 1;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    color: var(--muted);
  }
  .count {
    color: var(--muted);
    font-size: var(--size-small);
  }
</style>
