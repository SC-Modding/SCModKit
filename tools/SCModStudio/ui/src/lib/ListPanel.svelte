<script lang="ts">
  // One of the mod's lists as the Mod Maker shows it: its rows, the Add buttons on the left, Edit, Delete and (for
  // lists with an order) up and down on the right. A double-click edits a row.
  import Icon from "./Icon.svelte";
  import { pyStr, selectAfterMove, selectAfterRemove, type Row } from "./lists";

  let { columns, rows, adds, movable, onadd, onedit, onremove, onmove, onselect, children }: {
    columns: string[];
    rows: Row[];
    adds: [string, string][];
    movable: boolean;
    onadd: (kind: string) => void;
    onedit: (row: Row) => void;
    onremove: (row: Row) => Promise<void>;
    onmove: (row: Row, by: number) => Promise<boolean>;
    onselect?: (row: Row | null) => void;
    children?: import("svelte").Snippet;
  } = $props();

  let selected = $state<number | null>(null);
  const row = $derived(selected !== null && selected < rows.length ? rows[selected] : null);
  $effect(() => onselect?.(row));

  async function remove() {
    if (!row || selected === null) return;
    const i = selected;
    await onremove(row);
    selected = selectAfterRemove(i, rows.length);
  }

  async function move(by: number) {
    if (!row || selected === null) return;
    const i = selected;
    if (await onmove(row, by)) selected = selectAfterMove(i, by, rows.length);
  }
</script>

<div class="panel">
  <div class="table" role="grid">
    <div class="tr head" style="grid-template-columns: repeat({columns.length}, minmax(0, 1fr))">
      {#each columns as c (c)}<span class="th">{c}</span>{/each}
    </div>
    {#each rows as r, i (i)}
      <button class="tr" class:on={selected === i} style="grid-template-columns: repeat({columns.length}, minmax(0, 1fr))"
              onclick={() => (selected = i)} ondblclick={() => onedit(r)}>
        {#each columns as _, j (j)}<span class="td">{pyStr(r.cells[j])}</span>{/each}
      </button>
    {:else}
      <div class="empty">Nothing yet: add one below.</div>
    {/each}
  </div>
  <div class="bar">
    {#each adds as [label, kind] (kind)}
      <button onclick={() => onadd(kind)}><Icon name="plus" size={14} /> {label}</button>
    {/each}
    {@render children?.()}
    <span class="gap"></span>
    {#if movable}
      <button title="Up" aria-label="Up" disabled={!row} onclick={() => move(-1)}>▲</button>
      <button title="Down" aria-label="Down" disabled={!row} onclick={() => move(1)}>▼</button>
    {/if}
    <button disabled={!row} onclick={() => row && onedit(row)}>Edit</button>
    <button disabled={!row} onclick={remove}>Delete</button>
  </div>
</div>

<style>
  .panel {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
  }
  .table {
    background: var(--surface);
    border-radius: var(--radius-big);
    box-shadow: 0 1px 2px var(--shadow);
    overflow: hidden;
  }
  .tr {
    display: grid;
    gap: var(--space-3);
    width: 100%;
    padding: 7px var(--space-4);
    border: none;
    border-radius: 0;
    border-bottom: 1px solid var(--border);
    background: transparent;
    text-align: left;
    font-weight: 400;
  }
  .tr.head {
    background: var(--surface-2);
  }
  .th {
    font-size: var(--size-label);
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--accent);
    font-weight: 600;
  }
  .td {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  button.tr:hover {
    background: var(--surface-2);
  }
  button.tr.on {
    background: color-mix(in srgb, var(--accent) 18%, transparent);
  }
  .empty {
    padding: var(--space-4);
    color: var(--muted);
  }
  .bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
  }
  .bar button {
    display: inline-flex;
    align-items: center;
    gap: 4px;
  }
  .gap {
    flex: 1;
  }
</style>
