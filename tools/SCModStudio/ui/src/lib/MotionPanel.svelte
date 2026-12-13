<script lang="ts">
  // The Motion view's side panel: the animation (which one, its stroke length, how it's made, new and remove), the bone,
  // and that bone's generators: per channel (x, y, turn) a list of moves (push, wobble, points), summed, baked by the
  // sidecar with scrig_core.gen. Each change goes out as a new model; a refusal comes back in plain words.
  import { ask } from "@tauri-apps/plugin-dialog";

  import { addTerm, CHANNELS, newAnimation, removeAnimation, removeTerm, setLength, setPerStroke, setTerm,
           useGenerators, useKeys, type Channel, type Term, type Tracks } from "./motion";
  import { putBack } from "./fields";
  import { addMove, MOVES, type MoveName } from "./moves";
  import type { RigModel } from "./rig";

  let { model, anim, bone, baked, error, onchange, onstep = onchange, onanim, onbone, onerror }: {
    model: RigModel;
    anim: string;
    bone: string | null;
    baked: Record<string, Tracks>;          // the keys the generators bake now (from the preview), for "by hand"
    error: string;                          // why the last change can't be baked (the preview keeps the last good one)
    onchange: (m: RigModel) => void;
    /** a change that is a step of its own in the undo (Add a move), never merged with the edits around it */
    onstep?: (m: RigModel) => void;
    onanim: (name: string) => void;
    onbone: (name: string) => void;
    onerror: (message: string) => void;
  } = $props();

  let naming = $state(false);
  // Add a move (1.3): a move by what it does, made of the terms below
  let moveName = $state<MoveName>("swing_up");
  let moveAmount = $state(15);
  const move = $derived(MOVES.find((x) => x.name === moveName)!);
  let typed = $state("");

  const a = $derived(model.motion?.animations.find((x) => x.name === anim) ?? null);
  const chans = $derived(a?.made === "generators" && bone ? (a.generators?.[bone] ?? {}) : {});
  const UNIT: Record<Channel, string> = { x: "x (px, right)", y: "y (px, down)", turn: "turn (degrees, clockwise)" };
  const LABEL: Record<string, string> = { amount: "Amount", lag: "Lag", shift: "Shift", k: "Stiffness", c: "Damping", gain: "Gain",
                                          up: "Up", down: "Down" };
  const FIELDS: Record<string, string[]> = { push: ["amount", "lag"], wobble: ["amount", "lag", "shift", "k", "c", "gain"],
                                             pose: ["up", "down", "lag"], trail: ["k", "c", "gain"] };
  // a trail's spring in plain words (1.3 C): a stiffer spring follows sooner, more damping sways less
  const TRAIL_LABEL: Record<string, string> = { k: "How late (lower: later)", c: "How much it sways (lower: more)", gain: "Gain" };
  const label = (kind: string, f: string) => (kind === "trail" ? TRAIL_LABEL[f] : LABEL[f]);

  // false when refused: the model unchanged (a field then shows its value again, putBack)
  function change(f: () => RigModel): boolean {
    try {
      onchange(f());
      return true;
    } catch (e) {
      onerror(e instanceof Error ? e.message : String(e));
      return false;
    }
  }

  const num = (e: Event) => Number((e.currentTarget as HTMLInputElement).value);

  function field(ch: Channel, i: number, t: Term, f: string, e: Event) {
    const input = e.currentTarget as HTMLInputElement;
    const raw = input.value.trim();
    putBack(input, String((t as unknown as Record<string, number>)[f]),
            change(() => setTerm(model, anim, bone!, ch, i, { ...t, [f]: raw === "" ? Number.NaN : Number(raw) } as Term)));
  }

  // points as "t value; t value": a stroke's place (0 to 1) and the move there
  const pointsText = (t: Term) => (t.kind === "points" ? t.points.map(([p, v]) => `${p} ${v}`).join("; ") : "");
  function points(ch: Channel, i: number, t: Term, e: Event) {
    const input = e.currentTarget as HTMLInputElement;
    const text = input.value;
    const pts = text.split(";").map((s) => s.trim()).filter(Boolean).map((s) => s.split(/[\s,]+/).map(Number));
    putBack(input, pointsText(t), change(() => setTerm(model, anim, bone!, ch, i, { kind: "points", points: pts as [number, number][] })));
  }

  function make() {
    const name = typed.trim();
    change(() => newAnimation(model, name));
    if (model.motion?.animations.some((x) => x.name === name)) {
      onanim(name);
      naming = false;
    }
  }

  async function toGenerators() {
    if (!(await ask(`Make ${anim} with generators? Its keys are then baked from them: the keys it has now go.`,
                    { title: "SC Mod Studio", kind: "warning" }))) return;
    change(() => useGenerators(model, anim));
  }
</script>

{#if model.motion?.notes.length}
  <section class="notes">
    <h3 class="label">On opening</h3>
    <ul>{#each model.motion.notes as n, i (i)}<li>{n}</li>{/each}</ul>
  </section>
{/if}
<section>
  <h3 class="label">Animation</h3>
  <div class="grid">
    <span class="name">Animation</span>
    <select value={anim} onchange={(e) => onanim((e.currentTarget as HTMLSelectElement).value)}>
      {#each model.motion?.animations ?? [] as x (x.name)}<option value={x.name}>{x.name}</option>{/each}
    </select>
    {#if a}
      <span class="name">Stroke length (s)</span>
      <input type="number" min="0.05" max="30" step="0.05" value={a.length} onchange={(e) => putBack(e.currentTarget, String(a!.length), change(() => setLength(model, anim, num(e))))} />
      {#if a.made === "generators"}
        <span class="name">Keys a stroke</span>
        <input type="number" min="2" max="120" step="1" value={a.per_stroke} onchange={(e) => putBack(e.currentTarget, String(a!.per_stroke ?? ""), change(() => setPerStroke(model, anim, num(e))))} />
      {/if}
    {/if}
  </div>
  {#if a}
    <p class="muted">{a.made === "generators" ? "Made with generators: its keys are baked from them." : "Its keys are edited by hand, in the table."}</p>
    <div class="row">
      {#if a.made === "generators"}
        <button class="small" onclick={() => change(() => useKeys(model, anim, baked))}>Edit its keys by hand</button>
      {:else}
        <button class="small" onclick={toGenerators}>Make it with generators</button>
      {/if}
    </div>
  {/if}
  {#if naming}
    <div class="row">
      <input bind:value={typed} placeholder="a name: a to z, 0 to 9, _" />
      <button class="small" disabled={!typed.trim()} onclick={make}>Make</button>
    </div>
  {:else}
    <div class="row">
      <button class="small" onclick={() => { typed = ""; naming = true; }}>New animation…</button>
      <button class="small" onclick={() => change(() => removeAnimation(model, anim))}>Remove it</button>
    </div>
  {/if}
</section>
<section>
  <h3 class="label">Bone</h3>
  <select value={bone ?? ""} onchange={(e) => onbone((e.currentTarget as HTMLSelectElement).value)}>
    <option value="" disabled>Choose a bone</option>
    {#each model.bones as b (b.name)}<option value={b.name}>{b.name}</option>{/each}
  </select>
</section>
{#if a?.made === "generators" && bone}
  <section>
    <h3 class="label">Add a move</h3>
    <div class="move">
      <select value={moveName} onchange={(e) => { moveName = (e.currentTarget as HTMLSelectElement).value as MoveName;
                                                 moveAmount = move.amount; }}>
        {#each MOVES as m (m.name)}<option value={m.name}>{m.label}</option>{/each}
      </select>
      {#if move.unit !== "none"}
        <input type="number" bind:value={moveAmount} aria-label="How far" />
        <span class="muted">{move.unit}</span>
      {/if}
      <button class="small" onclick={() => { try { onstep(addMove(model, anim, bone!, moveName, Number(moveAmount))); }
                                             catch (e) { onerror(e instanceof Error ? e.message : String(e)); } }}>Add</button>
    </div>
  </section>
{/if}
{#if error}<p class="error">{error}</p>{/if}
{#if a?.made === "generators" && bone}
  <h3 class="label fine">Fine-tune</h3>
  {#each CHANNELS as ch (ch)}
    <section>
      <h3 class="label">{UNIT[ch]}</h3>
      {#each chans[ch] ?? [] as t, i (i)}
        <div class="term">
          <div class="head"><span>{t.kind === "push" ? "Push" : t.kind === "wobble" ? "Wobble" : t.kind === "pose" ? "Pose (dragged)" : t.kind === "trail" ? "Trail" : "Points"}</span>
            <button class="x" title="Remove this move" onclick={() => change(() => removeTerm(model, anim, bone!, ch, i))}>×</button></div>
          {#if t.kind === "points"}
            <input value={pointsText(t)} title="A stroke's place (0 to 1) and the move there: t value; t value"
                   onchange={(e) => points(ch, i, t, e)} />
          {:else}
            <div class="grid">
              {#each FIELDS[t.kind] as f (f)}
                <span class="name">{label(t.kind, f)}</span>
                <input type="number" step={f === "lag" || f === "shift" ? 0.01 : f === "gain" ? 0.1 : 1}
                       value={(t as unknown as Record<string, number>)[f]} onchange={(e) => field(ch, i, t, f, e)} />
              {/each}
            </div>
          {/if}
        </div>
      {/each}
      <div class="row">
        <button class="small" onclick={() => change(() => addTerm(model, anim, bone!, ch, "push"))}>+ Push</button>
        <button class="small" onclick={() => change(() => addTerm(model, anim, bone!, ch, "wobble"))}>+ Wobble</button>
        <button class="small" onclick={() => change(() => addTerm(model, anim, bone!, ch, "points"))}>+ Points</button>
      </div>
    </section>
  {/each}
  <p class="muted">A push is the most at the deepest moment, a lag (a part of a stroke) later; a wobble is a spring's
    swing round the push it follows (stiffness, damping, gain); a trail follows its parent's turn a little late and
    sways; points go straight between and round the loop.</p>
{/if}

<style>
  section {
    background: var(--surface);
    border-radius: var(--radius-big);
    padding: var(--space-3);
  }
  h3 {
    margin: 0 0 var(--space-2);
  }
  .grid {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr);
    gap: var(--space-2);
    align-items: center;
  }
  .grid input, .grid select, section > select, .term > input {
    width: 100%;
    min-width: 0;
  }
  .row {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    margin-top: var(--space-2);
  }
  .row input {
    flex: 1;
    min-width: 0;
  }
  .term {
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: var(--space-2);
    margin-bottom: var(--space-2);
  }
  .term .head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-weight: 600;
    font-size: var(--size-small);
    margin-bottom: var(--space-1);
  }
  .x {
    border: none;
    background: transparent;
    padding: 0 4px;
    font-size: 16px;
    line-height: 1;
  }
  .name, .muted {
    color: var(--muted);
    font-size: var(--size-small);
  }
  .muted {
    margin: var(--space-2) 0 0;
  }
  .small {
    font-size: var(--size-small);
  }
  .error {
    margin: 0;
    color: var(--error);
    font-size: var(--size-small);
  }
  .notes ul {
    margin: 0;
    padding-left: var(--space-4);
    color: var(--warn);
    font-size: var(--size-small);
  }
  .move {
    display: flex;
    gap: 6px;
    align-items: center;
  }
  .move input {
    width: 70px;
  }
  .fine {
    margin-top: 10px;
  }
</style>
