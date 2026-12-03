<script lang="ts">
  // Pictures, as the Mod Maker's tab: the switch, where the pictures go, the links and edits, and (new here) a
  // preview of the selected one with the game's picture read by reference.
  import ListPanel from "../lib/ListPanel.svelte";
  import { unique, type Row, type Rows } from "../lib/lists";
  import type { Edit } from "../lib/preview";
  import Preview from "../lib/Preview.svelte";

  let { rows, folder, edits, hasGame, onpictures, onadd, onedit, onremove, loadGame, loadMine }: {
    rows: Rows | null;
    folder: string;
    edits: Record<string, Edit>;
    hasGame: boolean;
    onpictures: (on: boolean, sw: string) => void;
    onadd: (kind: string) => void;
    onedit: (row: Row) => void;
    onremove: (row: Row) => Promise<void>;
    loadGame: (name: string) => Promise<string | null>;
    loadMine: (name: string) => Promise<string | null>;
  } = $props();

  let chosen = $state<Row | null>(null);
  const st = $derived(rows?.pictures_state);
  const files = $derived(st?.files ?? []);
  const shown = $derived(chosen && rows?.pictures.find((r) => r.form === chosen!.form && r.at === chosen!.at) ? chosen : null);
</script>

<div class="head"><h1>Pictures</h1></div>
{#if rows && st}
  <div class="switch">
    <label class="check">
      <input type="checkbox" checked={st.on} onchange={(e) => onpictures((e.currentTarget as HTMLInputElement).checked, st.switch)} />
      This mod replaces some of the game's pictures
    </label>
    <label class="by">
      Switched on and off by
      <select value={st.switch} onchange={(e) => onpictures(st.on, (e.currentTarget as HTMLSelectElement).value)}>
        {#each unique(st.switches) as s (s)}<option value={s}>{s || "(always on)"}</option>{/each}
      </select>
      <span class="muted">(a switch from Settings)</span>
    </label>
  </div>
  <p class="where">Pictures go in: <code>{folder}\{st.folder.replaceAll("/", "\\")}</code>, at the same path as the
    game's picture they replace. {files.length} picture(s) there now{files.length ? ":" : "."}
    {#if files.length}<span class="files">{files.slice(0, 8).join(", ")}{files.length > 8 ? ", …" : ""}</span>{/if}</p>
  <p class="help">Links and edits: a picture of yours in place of one of the game's, or the game's own picture changed while
    it loads. Only names and settings are saved, never the game's art.</p>
  <ListPanel columns={["Kind", "The game's picture", "Yours"]} rows={rows.pictures}
             adds={[["Link", "link"], ["Edit", "edit"]]} movable={false} {onadd} {onedit} {onremove}
             onmove={async () => false} onselect={(r) => (chosen = r)} />
  {#if shown}
    <div class="gap"></div>
    <Preview kind={shown.form === "link" ? "link" : "edit"} game={String(shown.at)} mine={String(shown.cells[2] ?? "")}
             edit={shown.form === "edit" ? (edits[String(shown.at)] ?? {}) : null} {hasGame} {loadGame} {loadMine} />
  {/if}
{:else}
  <p class="help">Open a mod or make one first.</p>
{/if}

<style>
  .head h1 {
    margin: 0 0 var(--space-3);
    font-size: 20px;
    font-weight: 600;
  }
  .switch {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-4);
    align-items: center;
    margin-bottom: var(--space-3);
  }
  .check, .by {
    display: inline-flex;
    align-items: center;
    gap: var(--space-2);
  }
  .muted, .help, .where {
    color: var(--muted);
  }
  .where code {
    font-family: var(--font-mono);
    color: var(--text);
  }
  .files {
    color: var(--text);
  }
  .help {
    margin: 0 0 var(--space-4);
  }
  .gap {
    height: var(--space-4);
  }
</style>
