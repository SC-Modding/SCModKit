<script lang="ts">
  import Icon from "./Icon.svelte";
  import type { Profile } from "./api";
  import type { LiveState } from "./live";

  let { dirty, hasMod, games, game = $bindable(""), tryWhy, zipWhy, liveState = "not linked", liveLine = "", onnew, onopen,
        onsave, oncheck, onaddgame, ontry, onzip, canUndo = false, canRedo = false, undoWhat = "the mod", onundo = () => {},
        onredo = () => {} }: {
    dirty: boolean;
    /** undo and redo (1.2.1): of the rig on the Rigs page, of the mod elsewhere */
    canUndo?: boolean;
    canRedo?: boolean;
    undoWhat?: string;
    onundo?: () => void;
    onredo?: () => void;
    hasMod: boolean;
    games: Profile[];
    game?: string;
    tryWhy: string;
    zipWhy: string;
    liveState?: LiveState;
    liveLine?: string;
    ontry: () => void;
    onzip: () => void;
    onnew: () => void;
    onopen: () => void;
    onsave: () => void;
    oncheck: () => void;
    onaddgame: () => void;
  } = $props();

  $effect(() => {
    if (!game && games.length) game = games[0].id;
  });
</script>

<header class="toolbar">
  <div class="brand">
    <span class="logo"><Icon name="bone" size={18} /></span>
    <span class="name">SC Mod Studio</span>
  </div>

  <div class="group">
    <button class="tool" onclick={onnew}><Icon name="file-plus" /><span>New</span></button>
    <button class="tool" onclick={onopen}><Icon name="folder-open" /><span>Open</span></button>
  </div>
  <div class="group">
    <button class="tool" onclick={onundo} disabled={!canUndo} title="Undo the last change to {undoWhat} (Ctrl+Z)"><Icon name="undo" /><span>Undo</span></button>
    <button class="tool" onclick={onredo} disabled={!canRedo} title="Redo it (Ctrl+Y or Ctrl+Shift+Z)"><Icon name="redo" /><span>Redo</span></button>
  </div>
  <div class="group">
    <button class="tool" onclick={onsave} disabled={!dirty}><Icon name="save" /><span>Save</span></button>
    <button class="tool" onclick={oncheck} disabled={!hasMod}><Icon name="check-circle" /><span>Check</span></button>
  </div>
  <div class="group">
    <button class="tool" disabled={!!tryWhy} title={tryWhy || "Save, copy into the game's mods folder, switch on, start the game"}
            onclick={ontry}><Icon name="play" /><span>Try it in the game</span></button>
    <button class="tool" disabled={!!zipWhy} title={zipWhy || "Save, then make <id>-<version>.zip to share"}
            onclick={onzip}><Icon name="package" /><span>Make the zip</span></button>
  </div>

  <div class="right">
    <label class="game" title="The game for Try it, the previews and its own words (the Studio never changes its files)">
      <Icon name="gamepad" />
      {#if games.length}
        <select bind:value={game}>
          {#each games as g (g.id)}<option value={g.id}>{g.name}</option>{/each}
        </select>
      {:else}
        <span class="none">No game yet</span>
      {/if}
    </label>
    <button class="add" onclick={onaddgame} title="Add a game folder"><Icon name="plus" size={14} /></button>
    {#if hasMod}
      <span class="live {liveState === 'not linked' ? 'off' : liveState}"
            title={liveLine || "Try it in the game links the game it starts: what you save then shows in it"}>
        <span class="dot"></span>
        <span class="what">{liveState === "linked" ? "Linked" : liveState === "waiting" ? "Waiting for the game" : "Not linked"}</span>
        {#if liveLine}<span class="line">{liveLine}</span>{/if}
      </span>
    {/if}
    <button class="primary" onclick={onsave} disabled={!dirty}>Save</button>
  </div>
</header>

<style>
  .toolbar {
    grid-area: toolbar;
    display: flex;
    align-items: center;
    gap: var(--space-2);
    padding: 0 var(--space-4);
    background: var(--panel);
    border-bottom: 1px solid var(--border);
    min-width: 0;
  }
  .brand {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    width: calc(var(--sidebar) - var(--space-4));
    flex: none;
  }
  .logo {
    display: grid;
    place-items: center;
    width: 30px;
    height: 30px;
    border-radius: 8px;
    border: 2px solid var(--accent);
    color: var(--accent);
  }
  .name {
    font-size: 16px;
    font-weight: 600;
    white-space: nowrap;
  }
  .group {
    display: flex;
    background: var(--sunken);
    border-radius: var(--radius);
    padding: 2px;
    gap: 2px;
  }
  .tool {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 2px;
    background: transparent;
    padding: 5px 10px;
    font-size: var(--size-label);
    color: var(--muted);
    min-width: 56px;
  }
  .tool:hover:not(:disabled) {
    background: var(--surface);
    color: var(--text);
  }
  .tool span {
    white-space: nowrap;
  }
  .right {
    margin-left: auto;
    display: flex;
    align-items: center;
    gap: var(--space-2);
  }
  .game {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    color: var(--muted);
  }
  .game select {
    min-width: 140px;
  }
  .none {
    font-size: var(--size-small);
    color: var(--faint);
  }
  .add {
    padding: 7px;
    background: var(--sunken);
  }
  .live {
    display: flex;
    align-items: center;
    gap: 6px;
    max-width: 380px;
    font-size: var(--size-small);
    color: var(--muted);
    min-width: 0;
  }
  .live .dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    flex: none;
    background: var(--faint);
  }
  .live.linked .dot {
    background: var(--ok);
  }
  .live.waiting .dot {
    background: var(--warn);
  }
  .live .what {
    white-space: nowrap;
  }
  .live .line {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    color: var(--text);
  }
</style>
