<script lang="ts">
  // A list you can also type in (1.2.1): every choice shows, what matches the typed text first; no cap, unlike the
  // WebView's own list, which hid the rest once something was typed and stopped after about 500 choices. It opens on
  // a click, the arrow, typing or the down key; never on focus alone (a form puts the cursor in its first field).
  import { comboRows } from "./pictures";

  let { value = $bindable(""), options, placeholder = "", label = "" }: {
    value?: string;
    options: string[];
    placeholder?: string;
    label?: string;
  } = $props();

  const id = "combo-" + Math.random().toString(36).slice(2, 8);
  let open = $state(false);
  let at = $state(-1);
  let listEl: HTMLDivElement | undefined = $state();
  const rows = $derived(comboRows(options, String(value ?? "")));
  const flat = $derived([...rows.matches, ...rows.others]);

  function show() {
    if (!options.length) return;
    open = true;
    at = flat.indexOf(String(value ?? ""));
  }

  function choose(o: string) {
    value = o;
    open = false;
  }

  function keys(e: KeyboardEvent) {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (!open) return show();
      at = Math.max(0, Math.min(flat.length - 1, at + (e.key === "ArrowDown" ? 1 : -1)));
      listEl?.querySelector<HTMLElement>(`[data-i="${at}"]`)?.scrollIntoView({ block: "nearest" });
    } else if (e.key === "Enter" && open && at >= 0) {
      e.preventDefault();
      e.stopPropagation();                      // the form's Enter (OK) waits until the list is closed
      choose(flat[at]);
    } else if (e.key === "Escape" && open) {
      e.preventDefault();
      e.stopPropagation();                      // Escape closes the list first, the form after
      open = false;
    }
  }

  function typed() {
    open = options.length > 0;
    at = -1;
  }
</script>

<div class="combo">
  <input bind:value {placeholder} aria-label={label || undefined} autocomplete="off" role="combobox"
         aria-expanded={open} aria-controls={id} onkeydown={keys} oninput={typed} onclick={show}
         onblur={() => setTimeout(() => (open = false), 150)} />
  <button type="button" class="arrow" tabindex="-1" aria-label="Show the choices"
          onmousedown={(e) => { e.preventDefault(); if (open) open = false; else show(); }}>▾</button>
  {#if open}
    <div class="list" role="listbox" id={id} bind:this={listEl}>
      {#each rows.matches as o, i (o)}
        <div class="row" class:on={at === i} role="option" aria-selected={at === i} data-i={i} tabindex="-1"
             onmousedown={(e) => { e.preventDefault(); choose(o); }}>{o}</div>
      {/each}
      {#if rows.matches.length && rows.others.length}<div class="gap">Other choices</div>{/if}
      {#each rows.others as o, j (o)}
        {@const i = rows.matches.length + j}
        <div class="row" class:on={at === i} class:current={o === value} role="option" aria-selected={at === i}
             data-i={i} tabindex="-1" onmousedown={(e) => { e.preventDefault(); choose(o); }}>{o === "" ? "(none)" : o}</div>
      {/each}
    </div>
  {/if}
</div>

<style>
  .combo {
    position: relative;
    display: flex;
    flex: 1;
    min-width: 0;
  }
  input {
    flex: 1;
    min-width: 0;
    padding-right: 26px;
  }
  .arrow {
    position: absolute;
    right: 2px;
    top: 50%;
    transform: translateY(-50%);
    padding: 0 6px;
    background: none;
    border: none;
    color: var(--muted);
  }
  .list {
    position: absolute;
    top: calc(100% + 2px);
    left: 0;
    right: 0;
    max-height: 320px;
    overflow-y: auto;
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    box-shadow: 0 8px 24px var(--shadow);
    z-index: 30;
  }
  .row {
    padding: 4px 10px;
    cursor: pointer;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .row:hover, .row.on {
    background: color-mix(in srgb, var(--accent) 22%, transparent);
  }
  .row.current {
    font-weight: 600;
  }
  .gap {
    padding: 4px 10px;
    font-size: var(--size-small);
    color: var(--muted);
    border-top: 1px solid var(--border);
  }
</style>
