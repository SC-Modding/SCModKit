<script lang="ts">
  import type { Counts } from "./counts";
  import Icon from "./Icon.svelte";
  import { GROUPS } from "./sections";
  import type { Theme } from "./state";

  let { current, theme, counts, onselect, ontheme }: {
    current: string;
    theme: Theme;
    counts: Counts | null;
    onselect: (id: string) => void;
    ontheme: (t: Theme) => void;
  } = $props();

  let filter = $state("");
  let closed = $state<Record<string, boolean>>({});
  const shown = $derived(GROUPS.map((g) => ({
    ...g,
    sections: g.sections.filter((s) => s.label.toLowerCase().includes(filter.trim().toLowerCase())),
  })).filter((g) => g.sections.length));
</script>

<nav class="sidebar">
  <label class="search">
    <Icon name="search" size={14} />
    <input bind:value={filter} placeholder="Find a section" />
  </label>

  <div class="groups">
    {#each shown as g (g.label)}
      <button class="group" onclick={() => (closed[g.label] = !closed[g.label])}>
        <Icon name={closed[g.label] ? "chevron-right" : "chevron-down"} size={12} />
        <span class="label">{g.label}</span>
      </button>
      {#if !closed[g.label]}
        <ul>
          {#each g.sections as s (s.id)}
            <li>
              <button class="item" class:on={s.id === current} class:later={s.comes !== "now"} onclick={() => onselect(s.id)}>
                <Icon name={s.icon} />
                <span class="text">{s.label}</span>
                {#if s.count && counts && counts[s.count]}<span class="count">{counts[s.count]}</span>{/if}
              </button>
            </li>
          {/each}
        </ul>
      {/if}
    {/each}
  </div>

  <label class="theme">
    <span class="field-label">Look</span>
    <select value={theme} onchange={(e) => ontheme((e.currentTarget as HTMLSelectElement).value as Theme)}>
      <option value="dark">Dark</option>
      <option value="light">Light</option>
      <option value="system">Like the PC</option>
    </select>
  </label>
</nav>

<style>
  .sidebar {
    grid-area: sidebar;
    display: flex;
    flex-direction: column;
    background: var(--panel);
    border-right: 1px solid var(--border);
    padding: var(--space-3) var(--space-2);
    min-height: 0;
  }
  .search {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    background: var(--sunken);
    border-radius: 18px;
    padding: 0 var(--space-3);
    color: var(--faint);
    margin: 0 var(--space-1) var(--space-3);
  }
  .search input {
    background: transparent;
    padding: 7px 0;
    width: 100%;
    border: none;
  }
  .groups {
    flex: 1;
    overflow-y: auto;
  }
  .group {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    width: 100%;
    background: none;
    padding: var(--space-2);
    color: var(--accent);
  }
  ul {
    list-style: none;
    margin: 0 0 var(--space-2);
    padding: 0;
  }
  .item {
    display: flex;
    align-items: center;
    gap: var(--space-3);
    width: 100%;
    background: none;
    padding: 7px var(--space-3);
    border-radius: var(--radius);
    color: var(--text);
  }
  .item:hover {
    background: var(--surface);
  }
  .item.later:not(.on) {
    color: var(--muted);
  }
  .item.on {
    background: var(--sunken);
    color: var(--text);
    box-shadow: inset 3px 0 0 var(--accent);
  }
  .text {
    flex: 1;
    text-align: left;
  }
  .count {
    font-size: var(--size-small);
    color: var(--warn);
  }
  .theme {
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
    padding: var(--space-3) var(--space-2) 0;
    border-top: 1px solid var(--border);
  }
</style>
