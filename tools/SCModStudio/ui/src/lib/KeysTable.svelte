<script lang="ts">
  // A bone's keys in one animation: time, x, y (pixels, y down), turn (degrees, clockwise) and stepped, one row per
  // time (its translate and rotate keys merged). Editable for an animation made by hand; for one made with generators
  // it shows what they bake, read only.
  import { addingTime, putBack } from "./fields";
  import type { Channel, KeyRow } from "./motion";

  let { rows, editable, length, onset, onadd, onremove }: {
    rows: KeyRow[];
    editable: boolean;
    length: number;
    /** false when the change was refused (the model unchanged) */
    onset: (time: number, field: "time" | Channel | "stepped", value: number | boolean) => boolean;
    onadd: (time: number) => void;
    onremove: (time: number) => void;
  } = $props();

  let adding = $state<string | number | null>("");
  const addAt = $derived(addingTime(adding));
  const show = (v: number | null) => (v === null ? "" : String(Math.round(v * 1000) / 1000));

  // a refused cell shows the key's value again (Svelte doesn't redraw a value that didn't change)
  function cell(time: number, field: "time" | Channel, shown: number | null, e: Event) {
    const input = e.currentTarget as HTMLInputElement;
    const raw = input.value.trim();
    putBack(input, show(shown), onset(time, field, raw === "" ? Number.NaN : Number(raw)));
  }
</script>

<div class="keys">
  <table>
    <thead><tr><th>Time (s)</th><th>x</th><th>y</th><th>Turn</th><th>Stepped</th>{#if editable}<th></th>{/if}</tr></thead>
    <tbody>
      {#each rows as r (r.time)}
        <tr>
          {#if editable}
            <td><input type="number" step="0.01" value={show(r.time)} onchange={(e) => cell(r.time, "time", r.time, e)} /></td>
            <td><input type="number" value={show(r.x)} placeholder="-" onchange={(e) => cell(r.time, "x", r.x, e)} /></td>
            <td><input type="number" value={show(r.y)} placeholder="-" onchange={(e) => cell(r.time, "y", r.y, e)} /></td>
            <td><input type="number" value={show(r.turn)} placeholder="-" onchange={(e) => cell(r.time, "turn", r.turn, e)} /></td>
            <td><input type="checkbox" checked={r.stepped} onchange={(e) => onset(r.time, "stepped", (e.currentTarget as HTMLInputElement).checked)} /></td>
            <td><button class="x" title="Remove this key" onclick={() => onremove(r.time)}>×</button></td>
          {:else}
            <td>{show(r.time)}</td><td>{show(r.x)}</td><td>{show(r.y)}</td><td>{show(r.turn)}</td><td>{r.stepped ? "yes" : ""}</td>
          {/if}
        </tr>
      {:else}
        <tr><td colspan="6" class="none">No keys: this bone doesn't move in this animation.</td></tr>
      {/each}
    </tbody>
  </table>
  {#if editable}
    <div class="add">
      <input type="number" min="0" max={length} step="0.01" bind:value={adding} placeholder="time (s)" />
      <button class="small" disabled={addAt === null} onclick={() => { if (addAt !== null) onadd(addAt); adding = ""; }}>Add a key</button>
    </div>
  {/if}
</div>

<style>
  .keys {
    max-height: 220px;
    overflow-y: auto;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: var(--size-small);
  }
  th {
    text-align: left;
    color: var(--muted);
    font-weight: 500;
    padding: 2px 6px;
    position: sticky;
    top: 0;
    background: var(--surface);
  }
  td {
    padding: 1px 6px;
    font-family: var(--font-mono);
  }
  td input[type="number"] {
    width: 100%;
    min-width: 0;
    font-family: var(--font-mono);
  }
  .none {
    color: var(--muted);
    font-family: inherit;
  }
  .x {
    border: none;
    background: transparent;
    padding: 0 4px;
    font-size: 16px;
    line-height: 1;
  }
  .add {
    display: flex;
    gap: var(--space-2);
    margin-top: var(--space-2);
  }
  .add input {
    width: 120px;
  }
  .small {
    font-size: var(--size-small);
  }
</style>
