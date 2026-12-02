<script lang="ts">
  import { open } from "@tauri-apps/plugin-dialog";
  import Card from "../lib/Card.svelte";
  import Icon from "../lib/Icon.svelte";
  import type { Template } from "../lib/api";

  let { templates, recent, onmake, onopenfolder, onopen }: {
    templates: Template[];
    recent: string[];
    onmake: (template: string, modId: string, name: string, author: string, out: string) => void;
    onopenfolder: (folder: string) => void;
    onopen: () => void;
  } = $props();

  const LOOK: Record<string, { letter: string; tile: string; title: string }> = {
    NoCodeRules: { letter: "R", tile: "var(--tile-1)", title: "Rules" },
    NoCodeBalance: { letter: "N", tile: "var(--tile-2)", title: "Numbers" },
    NoCodePictures: { letter: "P", tile: "var(--tile-3)", title: "Pictures" },
  };

  let template = $state("NoCodeRules");
  let modId = $state("");
  let name = $state("");
  let author = $state("");
  let out = $state("");

  async function pickOut() {
    const f = await open({ directory: true, title: "Where the new mod's folder goes" });
    if (typeof f === "string") out = f;
  }

  function base(path: string) {
    return path.replace(/[\\/]+$/, "").split(/[\\/]/).pop() ?? path;
  }
</script>

<div class="head">
  <h1>Mods</h1>
  <span class="sub">· Make new</span>
</div>

<div class="kinds">
  {#each templates as t (t.id)}
    {@const look = LOOK[t.id] ?? { letter: t.id[0], tile: "var(--tile-4)", title: t.id }}
    <button class="kind" class:on={template === t.id} onclick={() => (template = t.id)}>
      <span class="tile" style="background:{look.tile}">{look.letter}</span>
      <span class="title">{look.title}</span>
      <span class="about">{t.name.split(": ").slice(1).join(": ") || t.name}</span>
      <span class="pick">{template === t.id ? "Chosen" : "Choose"}</span>
    </button>
  {/each}
</div>

<Card title="New {LOOK[template]?.title ?? ''} mod">
  <div class="form">
    <label><span class="field-label">Folder name</span>
      <input bind:value={modId} placeholder="MyMod (letters and numbers)" /></label>
    <label><span class="field-label">Name</span>
      <input bind:value={name} placeholder="what players see" /></label>
    <label><span class="field-label">Author</span>
      <input bind:value={author} /></label>
    <div class="where">
      <span class="field-label">Goes in</span>
      <div class="row">
        <span class="path">{out || "no folder chosen"}</span>
        <button onclick={pickOut}>Choose…</button>
      </div>
    </div>
  </div>
  <div class="actions">
    <button class="primary" disabled={!modId.trim() || !out}
            onclick={() => onmake(template, modId.trim(), name.trim(), author.trim(), out)}>Make it</button>
  </div>
</Card>

<div class="head small">
  <h2>Recent</h2>
  <button class="link" onclick={onopen}>Open another…</button>
</div>
<div class="recent">
  {#if recent.length === 0}
    <div class="row-item quiet"><Icon name="clock" /> Mods you open or make show here.</div>
  {/if}
  {#each recent as f (f)}
    <button class="row-item" onclick={() => onopenfolder(f)}>
      <Icon name="folder" />
      <span class="title">{base(f)}</span>
      <span class="path">{f}</span>
    </button>
  {/each}
</div>

<style>
  .head {
    display: flex;
    align-items: baseline;
    gap: var(--space-2);
    margin: 0 0 var(--space-3);
  }
  .head h1 {
    margin: 0;
    font-size: 20px;
    font-weight: 600;
  }
  .head .sub {
    color: var(--muted);
    font-size: 20px;
  }
  .head.small {
    justify-content: space-between;
    margin-top: var(--space-5);
  }
  .head.small h2 {
    margin: 0;
    font-size: var(--size-title);
  }
  .kinds {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(190px, 1fr));
    gap: var(--space-3);
    margin-bottom: var(--space-4);
  }
  .kind {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: var(--space-2);
    text-align: left;
    background: var(--surface);
    border-radius: var(--radius-big);
    padding: var(--space-4);
    border: 1px solid transparent;
    box-shadow: 0 1px 2px var(--shadow);
  }
  .kind.on {
    border-color: var(--accent);
  }
  .tile {
    display: grid;
    place-items: center;
    width: 36px;
    height: 36px;
    border-radius: 8px;
    color: #fff;
    font-size: 18px;
    font-weight: 700;
  }
  .kind .title {
    font-weight: 600;
  }
  .kind .about {
    color: var(--muted);
    font-size: var(--size-small);
    min-height: 36px;
  }
  .kind .pick {
    font-size: var(--size-small);
    color: var(--accent);
    font-weight: 600;
  }
  .form {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: var(--space-3);
  }
  .form input {
    width: 100%;
    min-width: 0;
  }
  .form label,
  .where {
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
  }
  .where {
    grid-column: 1 / -1;
  }
  .row {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    background: var(--sunken);
    border-radius: var(--radius);
    padding: 3px 3px 3px var(--space-2);
  }
  .row .path {
    flex: 1;
  }
  .actions {
    display: flex;
    justify-content: flex-end;
    margin-top: var(--space-4);
  }
  .path {
    font-family: var(--font-mono);
    font-size: 11px;
    color: var(--muted);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .link {
    background: none;
    color: var(--accent);
    padding: 0;
  }
  .recent {
    background: var(--surface);
    border-radius: var(--radius-big);
    overflow: hidden;
  }
  .row-item {
    display: flex;
    align-items: center;
    gap: var(--space-3);
    width: 100%;
    background: none;
    border-radius: 0;
    padding: 10px var(--space-4);
    border-bottom: 1px solid var(--border);
    text-align: left;
    color: var(--text);
  }
  .row-item:last-child {
    border-bottom: none;
  }
  .row-item:hover {
    background: var(--surface-2);
  }
  .row-item .title {
    min-width: 120px;
    font-weight: 500;
  }
  .row-item .path {
    flex: 1;
  }
  .quiet {
    color: var(--faint);
    cursor: default;
  }
</style>
