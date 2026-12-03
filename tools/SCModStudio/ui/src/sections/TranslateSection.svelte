<script lang="ts">
  // Translate, as the Mod Maker's window: the game's other languages, their models (downloaded once), the game's own
  // words when a game is chosen, a bar while it works. The mod is saved first; nothing is sent anywhere.
  import Card from "../lib/Card.svelte";
  import type { TranslateStatus } from "../lib/api";

  let { status, hasMod, gameName, busy, bar, line, ondownload, ontranslate }: {
    status: TranslateStatus | null;
    hasMod: boolean;
    gameName: string | null;
    busy: boolean;
    bar: { value: number; max: number };
    line: string;
    ondownload: (langs: string[]) => void;
    ontranslate: (langs: string[], useGame: boolean, force: boolean) => void;
  } = $props();

  let picked = $state<Record<string, boolean>>({});
  let useGame = $state(true);
  let force = $state(false);

  const langs = $derived(status ? Object.keys(status.langs) : []);
  const chosen = $derived(langs.filter((l) => picked[l] ?? true));
  const missing = $derived(chosen.filter((l) => !status?.langs[l].ready));
  const why = $derived(status?.engine ? `Machine translation can't run here: ${status.engine}.` : "");
</script>

<div class="head"><h1>Translate</h1></div>
<p class="help">Machine-translates README.txt, your texts and the labels of your settings into the game's other languages,
  on this PC: nothing is sent anywhere. It uses the game's own words for its menus and buttons, marks what it wrote "(ML)"
  like the game's own machine-translated languages, and never changes what someone wrote by hand. Read the result, or ask
  a player who knows the language.</p>

<Card>
  {#if !status}
    <p class="muted">…</p>
  {:else}
    <div class="langs">
      {#each langs as l (l)}
        <label class="lang">
          <input type="checkbox" checked={picked[l] ?? true} disabled={busy} onchange={(e) => (picked[l] = (e.currentTarget as HTMLInputElement).checked)} />
          <span>{status.langs[l].name} ({l})</span>
          <span class="state" class:ready={status.langs[l].ready}>{status.langs[l].ready ? "ready" : `needs a download of ${status.langs[l].mb} MB`}</span>
        </label>
      {/each}
    </div>
    <label class="opt">
      <input type="checkbox" bind:checked={useGame} disabled={!gameName || busy} />
      {gameName ? `The game's own words (from ${gameName})` : "The game's own words: choose a game in the toolbar"}
    </label>
    <label class="opt">
      <input type="checkbox" bind:checked={force} disabled={busy} />
      Make my earlier machine translations again (after changing the English)
    </label>
    <progress max={bar.max} value={bar.value}></progress>
    <p class="line" class:bad={!!why}>{why || line}</p>
    <div class="actions">
      <button disabled={!!why || busy || missing.length === 0} onclick={() => ondownload(missing)}>Download the models…</button>
      <button class="primary" disabled={!!why || busy || !hasMod || chosen.length === 0 || missing.length > 0}
              onclick={() => ontranslate(chosen, useGame && !!gameName, force)}>Translate</button>
    </div>
    {#if !hasMod}<p class="muted">Open a mod first: it is saved, then translated.</p>{/if}
  {/if}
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
  .langs {
    display: grid;
    gap: var(--space-2);
    margin-bottom: var(--space-3);
  }
  .lang, .opt {
    display: flex;
    align-items: center;
    gap: var(--space-2);
  }
  .opt {
    margin-top: var(--space-2);
  }
  .state {
    color: var(--muted);
    font-size: var(--size-small);
  }
  .state.ready {
    color: var(--ok);
  }
  progress {
    width: 100%;
    margin-top: var(--space-4);
    accent-color: var(--accent);
  }
  .line {
    min-height: 1.4em;
    margin: var(--space-2) 0 0;
    white-space: pre-wrap;
  }
  .line.bad {
    color: var(--error);
  }
  .actions {
    display: flex;
    justify-content: flex-end;
    gap: var(--space-2);
    margin-top: var(--space-3);
  }
</style>
