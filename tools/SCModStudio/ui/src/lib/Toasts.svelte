<script lang="ts">
  import Icon from "./Icon.svelte";
  import type { Message } from "./state";

  let { messages, ondismiss }: { messages: Message[]; ondismiss: (id: number) => void } = $props();
  const ICON = { info: "info", ok: "check", error: "alert" } as const;
</script>

<div class="toasts" aria-live="polite">
  {#each messages.slice(0, 3) as m (m.id)}
    <div class="toast {m.kind}">
      <span class="dot"><Icon name={ICON[m.kind]} size={12} /></span>
      <span class="text">{m.text}</span>
      <button class="close" onclick={() => ondismiss(m.id)} aria-label="Close"><Icon name="x" size={14} /></button>
    </div>
  {/each}
</div>

<style>
  .toasts {
    position: absolute;
    right: var(--space-5);
    bottom: var(--space-4);
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    width: min(440px, calc(100% - 48px));
    pointer-events: none;
  }
  .toast {
    pointer-events: auto;
    display: flex;
    align-items: center;
    gap: var(--space-3);
    padding: 8px var(--space-3);
    border-radius: var(--radius);
    color: #121417;
    box-shadow: 0 4px 14px var(--shadow);
  }
  .toast.info {
    background: var(--info);
  }
  .toast.ok {
    background: var(--ok);
  }
  .toast.error {
    background: var(--error);
  }
  .dot {
    display: grid;
    place-items: center;
    width: 20px;
    height: 20px;
    border-radius: 50%;
    background: rgba(255, 255, 255, 0.85);
    color: #121417;
    flex: none;
  }
  .text {
    flex: 1;
    font-size: var(--size-small);
    font-weight: 500;
  }
  .close {
    background: none;
    padding: 2px;
    color: #121417;
  }
</style>
