<script lang="ts">
  // The scmk.json tab: the file as it will be saved. It can be edited here: Use this text takes any text that reads
  // as JSON, mistakes or not (they are shown), as the Mod Maker does.
  import Card from "../lib/Card.svelte";

  let { text, hasMod, onuse, oncheck }: {
    text: string;
    hasMod: boolean;
    onuse: (text: string) => void;
    oncheck: () => void;
  } = $props();

  // svelte-ignore state_referenced_locally
  let typed = $state(text);
  $effect(() => {
    typed = text;                 // a new text from the mod (an edit elsewhere) replaces what is shown
  });
</script>

<div class="head"><h1>scmk.json</h1></div>
<p class="help">The file as it will be saved. You can also edit it here and press Use this text.</p>
{#if hasMod}
  <Card>
    <textarea bind:value={typed} spellcheck="false"></textarea>
    <div class="actions">
      <button onclick={oncheck}>Check</button>
      <button class="primary" onclick={() => onuse(typed)}>Use this text</button>
    </div>
  </Card>
{:else}
  <p class="help">Open a mod or make one first.</p>
{/if}

<style>
  .head h1 {
    margin: 0 0 var(--space-2);
    font-size: 20px;
    font-weight: 600;
  }
  .help {
    margin: 0 0 var(--space-4);
    color: var(--muted);
  }
  textarea {
    width: 100%;
    min-height: 420px;
    font-family: var(--font-mono);
    font-size: 12.5px;
    line-height: 1.5;
    white-space: pre;
    resize: vertical;
  }
  .actions {
    display: flex;
    justify-content: flex-end;
    gap: var(--space-2);
    margin-top: var(--space-3);
  }
</style>
