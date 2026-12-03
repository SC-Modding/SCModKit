<script lang="ts">
  // Convert, as the Mod Maker's window: a copy of a mod made with code but without SC Mod Kit that runs on the kit.
  // Preview shows what it would do; the mod itself is never changed.
  import { open } from "@tauri-apps/plugin-dialog";
  import Card from "../lib/Card.svelte";
  import type { Converted, Tried } from "../lib/api";

  let { onrun }: { onrun: (src: string, out: string, modId: string, write: boolean) => Promise<Tried<Converted>> } = $props();

  let src = $state("");
  let modId = $state("");
  let out = $state("");
  let idFor = $state<string | null>(null);        // the folder the id was filled in for
  let shown = $state("Choose the mod's folder (the one with mod.json and its .rpy files), then Preview.");
  let busy = $state(false);

  function base(path: string) {
    return path.replace(/[\\/]+$/, "").split(/[\\/]/).pop() || "mod";
  }

  async function chooseSrc() {
    const d = await open({ directory: true, title: "The mod's folder (the one with mod.json)" });
    if (typeof d === "string") {
      src = d;
      out = "";
      modId = "";
    }
  }

  async function chooseOut() {
    const d = await open({ directory: true, title: "Where to put the converted copy (a new folder is made in it)" });
    if (typeof d === "string") out = `${d.replace(/[\\/]+$/, "")}\\${base(src)}_kit`;
  }

  async function go(write: boolean) {
    const s = src.trim();
    if (!s) {
      shown = "Choose the mod's folder first.";
      return;
    }
    if (idFor !== null && idFor !== s) {
      modId = "";                                  // filled in for another mod
      idFor = null;
    }
    busy = true;
    const r = await onrun(s, out.trim(), modId.trim(), write);
    busy = false;
    if (!r.ok) {
      shown = r.error;
      return;
    }
    if (!modId.trim()) {
      modId = r.value.mod_id;
      idFor = s;
    }
    shown = r.value.shown;
  }
</script>

<div class="head"><h1>Convert a mod to SC Mod Kit</h1></div>
<p class="help">For a mod made with code but without SC Mod Kit. It makes a copy that runs on the kit: game functions the mod
  patches become kit hooks (they get along with other mods, and an error switches off only that part), and the numbers and
  switches at the top of its code become settings on its options page. The mod itself is never changed. Preview shows what
  it would do; the report also lists what is left to do by hand.</p>

<Card>
  <div class="form">
    <span class="name">The mod's folder</span>
    <div class="row"><input bind:value={src} /><button onclick={chooseSrc}>Choose…</button></div>
    <span class="name">Id for the kit</span>
    <div class="row"><input bind:value={modId} /></div>
    <span class="name">Put the copy in</span>
    <div class="row"><input bind:value={out} /><button onclick={chooseOut}>Choose…</button></div>
    <span></span>
    <span class="muted">(the id: empty takes the mod's name without spaces; the copy: empty puts it next to the mod, in
      &lt;folder&gt;_kit)</span>
  </div>
  <div class="actions">
    <button disabled={busy} onclick={() => go(false)}>Preview</button>
    <button class="primary" disabled={busy} onclick={() => go(true)}>Convert</button>
  </div>
  <pre class="report">{shown}</pre>
</Card>

<style>
  .head h1 {
    margin: 0 0 var(--space-2);
    font-size: 20px;
    font-weight: 600;
  }
  .help, .muted {
    color: var(--muted);
  }
  .help {
    margin: 0 0 var(--space-4);
    max-width: 760px;
  }
  .form {
    display: grid;
    grid-template-columns: 150px minmax(0, 1fr);
    gap: var(--space-2) var(--space-3);
    align-items: center;
  }
  .name {
    color: var(--muted);
    font-size: var(--size-small);
  }
  .row {
    display: flex;
    gap: var(--space-2);
  }
  .row input {
    flex: 1;
    min-width: 0;
  }
  .muted {
    font-size: var(--size-small);
  }
  .actions {
    display: flex;
    gap: var(--space-2);
    margin: var(--space-3) 0;
  }
  .report {
    margin: 0;
    min-height: 240px;
    max-height: 420px;
    overflow: auto;
    background: var(--sunken);
    border-radius: var(--radius);
    padding: var(--space-3);
    font-family: var(--font-mono);
    font-size: 12px;
    white-space: pre-wrap;
  }
</style>
