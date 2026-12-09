<script lang="ts">
  // A form as the Mod Maker asks it, drawn from the sidecar's description: text, numbers, a check, a list you can
  // also type in, a picture (with Choose...), and a change row (how, what, by). OK or Enter sends; Cancel or Escape
  // closes and changes nothing. A Link or Edit form also shows the pictures named in it (see Preview).
  import { choiceList, unique, type Field, type Spec, type Values } from "./lists";
  import { editFromValues, type FormPreview } from "./preview";
  import { iconName, STATUS_ICONS } from "./pictures";
  import Combo from "./Combo.svelte";
  import PictureBrowser from "./PictureBrowser.svelte";
  import Preview from "./Preview.svelte";

  /** The game's pictures for the Browse window (1.2.1): their names, and one read by reference for a thumbnail. */
  export interface Browse {
    names: () => Promise<string[]>;
    load: (name: string) => Promise<string | null>;
  }

  let { spec, values, problem, onok, oncancel, onpick, preview = null, browse = null }: {
    spec: Spec;
    values: Values;
    problem: string;
    onok: (values: Values) => void;
    oncancel: () => void;
    onpick: () => Promise<string | null>;
    preview?: FormPreview | null;
    browse?: Browse | null;
  } = $props();

  // the Browse window: which field it fills, and the pictures it offers
  let browsing = $state<{ field: Field; names: string[] } | null>(null);

  async function openBrowse(f: Field) {
    if (!browse) return;
    let names = await browse.names();
    if (f.browse === "status_icon") names = names.filter((n) => iconName(n) !== null);
    browsing = { field: f, names };
  }

  function browsed(name: string) {
    const f = browsing!.field;
    v[f.key] = f.browse === "status_icon" ? (iconName(name) ?? name) : name;
    browsing = null;
  }

  function current(f: Field): string {
    const s = String(v[f.key] ?? "");
    return f.browse === "status_icon" && s && !s.includes("/") ? STATUS_ICONS + s + ".png" : s;
  }

  // svelte-ignore state_referenced_locally
  let v = $state<Values>({ ...values });

  // the names the preview shows follow what is typed, a moment after typing stops (not a load per key)
  const nameKey = $derived(preview?.kind === "edit" ? "layer" : "mine");
  // svelte-ignore state_referenced_locally
  let shownGame = $state(String(values.game ?? ""));
  // svelte-ignore state_referenced_locally
  let shownMine = $state(String(values[preview?.kind === "edit" ? "layer" : "mine"] ?? ""));
  $effect(() => {
    const g = String(v.game ?? "").trim();
    const m = String(v[nameKey] ?? "").trim();
    const t = setTimeout(() => {
      shownGame = g;
      shownMine = m;
    }, 300);
    return () => clearTimeout(t);
  });
  const shownEdit = $derived(preview?.kind === "edit" ? { ...editFromValues(v), layer: shownMine } : null);

  function list(f: Field, i = 0): string[] {
    return choiceList(f, i);
  }

  async function pick(key: string) {
    const name = await onpick();
    if (name) v[key] = name;
  }

  function keys(e: KeyboardEvent) {
    if (browsing) return;                       // the Browse window answers its own keys
    if (e.key === "Escape") {
      e.preventDefault();
      oncancel();
    } else if (e.key === "Enter" && !(e.target instanceof HTMLButtonElement)) {
      e.preventDefault();
      onok({ ...v });
    }
  }

  function focusFirst(node: HTMLElement) {
    node.querySelector<HTMLInputElement>("input")?.focus();
  }
</script>

<div class="veil" role="presentation">
  <div class="dialog" role="dialog" aria-modal="true" aria-label={spec.title} tabindex="-1" onkeydown={keys} use:focusFirst>
    <h2>{spec.title}</h2>
    <div class="fields">
      {#each spec.fields as f (f.key)}
        <span class="name" title={f.hint || undefined}>{f.label}{#if f.hint}<span class="hint" aria-hidden="true">?</span>{/if}</span>
        <div class="value">
          {#if f.kind === "check"}
            <input type="checkbox" checked={v[f.key] === true} title={f.hint || undefined}
                   onchange={(e) => (v[f.key] = (e.currentTarget as HTMLInputElement).checked)} />
          {:else if f.kind === "change"}
            <div class="change">
              <div class="how"><Combo bind:value={v["how" + f.key] as string} options={unique(["", ...list(f, 0)])} placeholder="how" label="{f.label}: how" /></div>
              <div class="what"><Combo bind:value={v["what" + f.key] as string} options={list(f, 1)} placeholder="what" label="{f.label}: what" /></div>
              <input class="by" bind:value={v["by" + f.key]} placeholder="by" />
            </div>
          {:else if f.kind === "pic"}
            <div class="pic">
              <Combo bind:value={v[f.key] as string} options={list(f)} label={f.label} />
              {#if f.browse && browse}<button type="button" onclick={() => openBrowse(f)}>Browse…</button>{/if}
              <button type="button" onclick={() => pick(f.key)} title="A picture of yours, from your computer">Choose…</button>
            </div>
          {:else if f.kind === "combo"}
            <div class="pic">
              <Combo bind:value={v[f.key] as string} options={list(f)} label={f.label} />
              {#if f.browse && browse}<button type="button" onclick={() => openBrowse(f)}>Browse…</button>{/if}
            </div>
          {:else if f.browse && browse}
            <div class="pic">
              <input bind:value={v[f.key]} />
              <button type="button" onclick={() => openBrowse(f)}>Browse…</button>
            </div>
          {:else}
            <input bind:value={v[f.key]} inputmode={f.kind === "text" ? "text" : "decimal"} />
          {/if}
        </div>
      {/each}
    </div>
    {#if preview}
      <div class="shown">
        <Preview kind={preview.kind} game={shownGame} mine={shownMine} edit={shownEdit} hasGame={preview.hasGame}
                 loadGame={preview.loadGame} loadMine={preview.loadMine} small />
      </div>
    {/if}
    {#if problem}<p class="problem">{problem}</p>{/if}
    <div class="actions">
      <button type="button" onclick={oncancel}>Cancel</button>
      <button type="button" class="primary" onclick={() => onok({ ...v })}>OK</button>
    </div>
  </div>
</div>
{#if browsing && browse}
  <PictureBrowser names={browsing.names} load={browse.load} chosen={current(browsing.field)}
                  title={browsing.field.browse === "status_icon" ? "The game's status icons" : "The game's pictures"}
                  start={browsing.field.browse === "status_icon" ? STATUS_ICONS.slice(0, -1) : ""}
                  onpick={browsed} oncancel={() => (browsing = null)} />
{/if}

<style>
  .veil {
    position: fixed;
    inset: 0;
    display: grid;
    place-items: center;
    background: color-mix(in srgb, var(--bg) 60%, transparent);
    z-index: 20;
  }
  .dialog {
    width: min(640px, 92vw);
    max-height: 88vh;
    overflow-y: auto;
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: var(--radius-big);
    box-shadow: 0 8px 32px var(--shadow);
    padding: var(--space-4) var(--space-5);
  }
  h2 {
    margin: 0 0 var(--space-4);
    font-size: var(--size-title);
  }
  .fields {
    display: grid;
    grid-template-columns: minmax(150px, 40%) minmax(0, 1fr);
    gap: var(--space-2) var(--space-3);
    align-items: center;
  }
  .name {
    color: var(--muted);
    font-size: var(--size-small);
  }
  .name[title] {
    cursor: help;
  }
  .hint {
    display: inline-block;
    margin-left: 6px;
    width: 14px;
    height: 14px;
    line-height: 14px;
    border-radius: 50%;
    text-align: center;
    font-size: 10px;
    color: var(--panel);
    background: var(--muted);
    opacity: 0.7;
  }
  .value input:not([type="checkbox"]) {
    width: 100%;
    min-width: 0;
  }
  .change, .pic {
    display: flex;
    gap: var(--space-2);
  }
  .change .how {
    flex: 0 0 90px;
    display: flex;
  }
  .change .what {
    flex: 1 1 auto;
    display: flex;
    min-width: 0;
  }
  .change .by {
    flex: 0 0 90px;
  }
  .pic input {
    flex: 1;
  }
  .shown {
    margin-top: var(--space-4);
  }
  .problem {
    margin: var(--space-3) 0 0;
    color: var(--error);
    white-space: pre-wrap;
  }
  .actions {
    display: flex;
    justify-content: flex-end;
    gap: var(--space-2);
    margin-top: var(--space-4);
  }
</style>
