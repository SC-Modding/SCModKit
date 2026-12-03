<script lang="ts">
  import type { Counts } from "./counts";
  import Icon from "./Icon.svelte";
  import type { Project } from "./state";

  let { project, counts, onedit, oncheck }: {
    project: Project | null;
    counts: Counts | null;
    onedit: (part: "info" | "data", key: string, value: string) => void;
    oncheck: () => void;
  } = $props();

  const PARTS: [keyof Counts, string][] = [["settings", "Settings"], ["rules", "Rules"], ["statuses", "Statuses"],
    ["skills", "Skills"], ["numbers", "Numbers"], ["texts", "Languages"], ["pictures", "Pictures"]];

  function val(part: "info" | "data", key: string): string {
    const v = (project?.[part] as Record<string, unknown>)?.[key] ?? "";
    // a text in several languages shows its English
    return v && typeof v === "object" ? String((v as Record<string, unknown>).en ?? "") : String(v);
  }
</script>

<aside class="inspector">
  {#if !project}
    <div class="empty">
      <Icon name="folder" size={28} />
      <p>No mod open</p>
      <p class="hint">Make one or open one: its name, version and check show here.</p>
    </div>
  {:else}
    <section>
      <h3 class="label"><Icon name="chevron-down" size={12} /> The mod</h3>
      <div class="boxes">
        <label class="box wide">
          <span class="field-label">Name</span>
          <input value={val("info", "name")} oninput={(e) => onedit("info", "name", (e.currentTarget as HTMLInputElement).value)} />
        </label>
        <label class="box">
          <span class="field-label">Version</span>
          <input value={val("info", "version")} oninput={(e) => onedit("info", "version", (e.currentTarget as HTMLInputElement).value)} />
        </label>
        <label class="box">
          <span class="field-label">Game</span>
          <input value={val("data", "game")} oninput={(e) => onedit("data", "game", (e.currentTarget as HTMLInputElement).value)} />
        </label>
        <label class="box wide">
          <span class="field-label">Page title</span>
          <input value={val("data", "title")} oninput={(e) => onedit("data", "title", (e.currentTarget as HTMLInputElement).value)} />
        </label>
        <label class="box wide">
          <span class="field-label">Author</span>
          <input value={val("info", "author")} oninput={(e) => onedit("info", "author", (e.currentTarget as HTMLInputElement).value)} />
        </label>
      </div>
    </section>

    <section>
      <h3 class="label"><Icon name="chevron-down" size={12} /> Check</h3>
      {#if project.errors.length === 0}
        <div class="chip ok"><Icon name="check" size={14} /> No mistakes</div>
      {:else}
        <div class="chip error"><Icon name="alert" size={14} /> {project.errors.length} mistake{project.errors.length > 1 ? "s" : ""}</div>
        <ul class="errors">
          {#each project.errors as e, i (i)}<li>{e}</li>{/each}
        </ul>
      {/if}
      <button class="again" onclick={oncheck}>Check again</button>
    </section>

    <section>
      <h3 class="label"><Icon name="chevron-down" size={12} /> What it has</h3>
      <div class="parts">
        {#each PARTS as [key, name] (key)}
          <div class="part" class:none={!counts?.[key]}>
            <span class="n">{counts?.[key] ?? 0}</span>
            <span class="field-label">{name}</span>
          </div>
        {/each}
      </div>
    </section>

    <section>
      <h3 class="label"><Icon name="chevron-down" size={12} /> Files</h3>
      <div class="path">{project.folder}</div>
      <div class="files"><span>mod.json</span><span>scmk.json</span></div>
    </section>
  {/if}
</aside>

<style>
  .inspector {
    grid-area: inspector;
    background: var(--panel);
    border-left: 1px solid var(--border);
    overflow-y: auto;
    padding: var(--space-2) var(--space-3);
    min-height: 0;
  }
  section {
    padding: var(--space-3) 0;
    border-bottom: 1px solid var(--border);
  }
  h3 {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    margin: 0 0 var(--space-3);
  }
  .boxes {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    gap: var(--space-2);
  }
  .box {
    display: flex;
    flex-direction: column;
    gap: 2px;
    background: var(--sunken);
    border-radius: var(--radius);
    padding: 4px var(--space-2) 2px;
  }
  .box.wide {
    grid-column: 1 / -1;
  }
  .box input {
    width: 100%;
    min-width: 0;
    background: transparent;
    padding: 2px 0 4px;
    border: none;
    font-weight: 500;
  }
  .box:focus-within {
    box-shadow: inset 0 0 0 1px var(--accent);
  }
  .chip {
    display: inline-flex;
    align-items: center;
    gap: var(--space-2);
    padding: 4px var(--space-3);
    border-radius: var(--radius);
    font-size: var(--size-small);
    font-weight: 600;
  }
  .chip.ok {
    background: color-mix(in srgb, var(--ok) 20%, transparent);
    color: var(--ok);
  }
  .chip.error {
    background: color-mix(in srgb, var(--error) 20%, transparent);
    color: var(--error);
  }
  .errors {
    margin: var(--space-2) 0 0;
    padding-left: var(--space-4);
    color: var(--error);
    font-size: var(--size-small);
  }
  .again {
    display: block;
    margin-top: var(--space-3);
    font-size: var(--size-small);
    padding: 4px var(--space-3);
  }
  .parts {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: var(--space-2);
  }
  .part {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    background: var(--sunken);
    border-radius: var(--radius);
    padding: 6px var(--space-2);
  }
  .part .n {
    font-size: 16px;
    font-weight: 600;
    color: var(--warn);
  }
  .part.none .n {
    color: var(--faint);
  }
  .path {
    font-family: var(--font-mono);
    font-size: 11px;
    color: var(--muted);
    word-break: break-all;
  }
  .files {
    display: flex;
    gap: var(--space-2);
    margin-top: var(--space-2);
  }
  .files span {
    font-size: var(--size-small);
    background: var(--sunken);
    border-radius: var(--radius);
    padding: 2px var(--space-2);
  }
  .empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    gap: var(--space-2);
    padding: 60px var(--space-3);
    color: var(--faint);
  }
  .empty p {
    margin: 0;
    color: var(--muted);
    font-weight: 600;
  }
  .empty .hint {
    font-weight: 400;
    font-size: var(--size-small);
    color: var(--faint);
  }
</style>
