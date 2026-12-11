<script lang="ts">
  // The key bar (1.3.1): under the play bar in Motion, one row a bone the animation moves, its keys along the stroke
  // (0 to its length). Drag a key sideways to change its time (to 0.01 s, never past its neighbours; the keys at the
  // stroke's start and end stay), double-click an empty spot of a row for a key holding the pose there, click a key
  // to select it (Delete or Backspace removes it), click the bar elsewhere to go to that moment. An animation made with
  // moves shows its baked keys greyed: they can't be dragged. Each change is one model, so one undo step.
  import { onDestroy } from "svelte";
  import { deletesKey, keyStillThere } from "./keybar";
  import { insertKey, keyDragRange, keyRows, removeKey, setKey, snapTime, type MotionAnim, type Tracks } from "./motion";
  import type { RigModel } from "./rig";

  let { model, anim, baked, phase, selected, onselect, onseek, onchange, onerror }: {
    model: RigModel;
    anim: MotionAnim;
    /** what the generators bake (the preview's keys): shown for an animation made with moves */
    baked: Record<string, Tracks>;
    phase: number;
    selected: string | null;
    onselect: (bone: string) => void;
    onseek: (phase: number) => void;
    onchange: (m: RigModel) => void;
    onerror: (text: string) => void;
  } = $props();

  const byHand = $derived(anim.made === "keys");
  const length = $derived(Math.max(anim.length, 1e-6));
  const timesOf = (bone: string): number[] => {
    if (byHand) return keyRows(anim, bone).map((r) => r.time);
    const t = baked[bone] ?? {};
    return [...new Set([...(t.translate ?? []), ...(t.rotate ?? [])].map((k) => k.time))].sort((p, q) => p - q);
  };
  // the bones the animation moves, in the rig's order
  const rows = $derived(model.bones.map((b) => b.name).filter((n) => (byHand ? Object.hasOwn(anim.keys, n) : Object.hasOwn(baked, n))));

  let picked = $state<{ anim: string; bone: string; time: number } | null>(null);
  let dragging = $state<{ bone: string; from: number; at: number; range: [number, number]; id: number } | null>(null);

  // a time on the bar under the pointer, measured on the row the event is in (every row's track is the same width;
  // one shared binding went stale when the last row went)
  const timeAt = (clientX: number, on: EventTarget | null) => {
    const r = (on as Element).closest(".track")!.getBoundingClientRect();
    return Math.min(Math.max((clientX - r.left) / Math.max(1, r.width), 0), 1) * length;
  };
  const pinned = (time: number) => Math.abs(time) < 1e-9 ? "The stroke's start: it stays at 0 s."
    : Math.abs(time - anim.length) < 1e-9 ? "The stroke's end: change the length in Stroke length." : "";

  function keyDown(e: PointerEvent, bone: string, time: number) {
    if (!byHand || e.button !== 0) return;
    e.stopPropagation();
    picked = { anim: anim.name, bone, time };
    onselect(bone);
    const range = keyDragRange(anim, bone, time);
    if (!range) return;
    dragging = { bone, from: time, at: time, range, id: e.pointerId };
    (e.currentTarget as Element).setPointerCapture(e.pointerId);
  }
  function keyMove(e: PointerEvent) {
    if (!dragging || e.pointerId !== dragging.id) return;
    const [lo, hi] = dragging.range;
    dragging = { ...dragging, at: Math.min(Math.max(snapTime(timeAt(e.clientX, e.currentTarget)), lo), hi) };
  }
  function keyUp(e: PointerEvent) {
    if (!dragging || e.pointerId !== dragging.id) return;
    const d = dragging;
    dragging = null;
    if (Math.abs(d.at - d.from) < 1e-9) return;
    try {
      onchange(setKey(model, anim.name, d.bone, d.from, "time", d.at));
      picked = { anim: anim.name, bone: d.bone, time: d.at };
    } catch (err) {
      onerror(err instanceof Error ? err.message : String(err));
    }
  }
  function rowDouble(e: MouseEvent, bone: string) {
    if (!byHand || (e.target as Element).classList.contains("key")) return;
    try {
      const time = snapTime(timeAt(e.clientX, e.currentTarget));
      onchange(insertKey(model, anim.name, bone, time));
      picked = { anim: anim.name, bone, time };
    } catch (err) {
      onerror(err instanceof Error ? err.message : String(err));
    }
  }
  function barDown(e: PointerEvent) {
    if (e.button !== 0) return;
    picked = null;
    onseek(timeAt(e.clientX, e.currentTarget) / length);
  }
  function key(e: KeyboardEvent) {
    if (!byHand || (e.key !== "Delete" && e.key !== "Backspace") || !deletesKey(e.target)) return;
    if (!picked || !keyStillThere(anim, picked)) {         // undone, or another animation: nothing to take
      picked = null;
      return;
    }
    if (pinned(picked.time)) return;
    e.preventDefault();
    try {
      onchange(removeKey(model, anim.name, picked.bone, picked.time));
      picked = null;
    } catch (err) {
      onerror(err instanceof Error ? err.message : String(err));
    }
  }
  window.addEventListener("keydown", key);
  onDestroy(() => window.removeEventListener("keydown", key));
</script>

<div class="keybar">
  {#if !byHand}<p class="muted">Made with moves: "Edit its keys by hand" to drag them.</p>{/if}
  {#each rows as bone (bone)}
    <div class="row" class:on={bone === selected}>
      <button class="name" onclick={() => onselect(bone)}>{bone}</button>
      <!-- svelte-ignore a11y_no_static_element_interactions -->
      <div class="track" onpointerdown={barDown} ondblclick={(e) => rowDouble(e, bone)}>
        <span class="now" style="left: {phase * 100}%"></span>
        {#each timesOf(bone) as time (time)}
          {@const shown = dragging && dragging.bone === bone && Math.abs(dragging.from - time) < 1e-9 ? dragging.at : time}
          <span class="key" class:baked={!byHand} class:picked={picked?.anim === anim.name && picked.bone === bone && Math.abs(picked.time - time) < 1e-9}
                class:pinned={byHand && !!pinned(time)} style="left: {(shown / length) * 100}%"
                title={byHand ? pinned(time) || `${shown.toFixed(2)} s: drag to change its time` : `${time.toFixed(2)} s`}
                role="slider" aria-label="{bone}'s key at {shown.toFixed(2)} s" aria-valuenow={shown} tabindex="-1"
                onpointerdown={(e) => keyDown(e, bone, time)} onpointermove={keyMove} onpointerup={keyUp}
                onpointercancel={() => (dragging = null)}></span>
          {#if dragging && dragging.bone === bone && Math.abs(dragging.from - time) < 1e-9}
            <span class="when" style="left: {(shown / length) * 100}%">{shown.toFixed(2)} s</span>
          {/if}
        {/each}
      </div>
    </div>
  {/each}
</div>

<style>
  .keybar {
    margin: 6px 0;
    user-select: none;
  }
  .row {
    display: grid;
    grid-template-columns: 90px 1fr;
    align-items: center;
    height: 22px;
  }
  .row.on .name {
    color: var(--accent);
  }
  .name {
    background: none;
    border: none;
    text-align: left;
    padding: 0 6px;
    font-size: 12px;
    color: var(--muted);
    cursor: pointer;
  }
  .track {
    position: relative;
    height: 16px;
    border-bottom: 1px solid var(--border);
    margin: 0 8px;
    cursor: pointer;
  }
  .now {
    position: absolute;
    top: -3px;
    bottom: -3px;
    width: 1px;
    background: var(--accent);
    pointer-events: none;
  }
  .key {
    position: absolute;
    top: 3px;
    width: 9px;
    height: 9px;
    margin-left: -5px;
    transform: rotate(45deg);
    background: var(--text);
    cursor: ew-resize;
  }
  .key.picked {
    background: var(--accent);
    outline: 2px solid var(--accent);
  }
  .key.pinned {
    cursor: default;
    opacity: 0.7;
  }
  .key.baked {
    background: var(--muted);
    opacity: 0.45;
    cursor: default;
  }
  .when {
    position: absolute;
    top: -16px;
    transform: translateX(-50%);
    font-size: 11px;
    color: var(--text);
    pointer-events: none;
  }
  .muted {
    color: var(--muted);
    font-size: 12px;
    margin: 0 0 4px;
  }
</style>
