<script lang="ts">
  // Convert, guided: a copy of a mod made with code but without SC Mod Kit that runs on the kit, in three steps.
  // 1 the mod's folder and Preview: each change in plain words, its code before and after, a tick each; what's left by
  // hand with a How link to its page of the docs. 2 Make the copy (unticked changes left as they were). 3 Try it in
  // the game on the copy. The mod itself is never changed.
  import { open } from "@tauri-apps/plugin-dialog";
  import Card from "../lib/Card.svelte";
  import type { Change, Converted, ManualItem } from "../lib/api";
  import { afterMake, convertView, diffLines, fresh, groupChanges, LEFT_FOR_YOU, skipList, type Answer, type Made,
           type Progress } from "../lib/convert";

  let { onrun, ontry, ondoc, gameName }: {
    onrun: (src: string, out: string, modId: string, write: boolean, skip: string[]) => Promise<Answer>;
    ontry: (copy: string, original: string, originalName: string) => Promise<string | null>;
    ondoc: (rel: string) => void;
    gameName: string | null;
  } = $props();

  let src = $state("");
  let modId = $state("");
  let out = $state("");
  let previewFor = $state<string | null>(null);   // the folder and id the preview's ids belong to
  let step = $state<1 | 2 | 3>(1);
  let line = $state("Choose the mod's folder (the one with mod.json and its .rpy files), then Preview.");
  let changes = $state<Change[]>([]);
  let manual = $state<ManualItem[]>([]);
  let ticked = $state(new Set<string>());
  let open_ = $state(new Set<string>());          // changes whose code is shown
  let copy = $state<string | null>(null);
  let made = $state<Made | null>(null);
  let bad = $state(false);
  let report = $state("");
  let tried = $state("");
  let busy = $state(false);

  const groups = $derived(groupChanges(changes));

  function base(path: string) {
    return path.replace(/[\\/]+$/, "").split(/[\\/]/).pop() || "mod";
  }

  function now(): Progress {
    return { step, changes, manual, ticked, open: open_, copy, made, tried, previewFor, report };
  }

  function apply(p: Progress) {
    step = p.step;
    changes = p.changes;
    manual = p.manual;
    ticked = p.ticked;
    open_ = p.open;
    copy = p.copy;
    made = p.made;
    tried = p.tried;
    previewFor = p.previewFor;
    report = p.report;
  }

  function reset() {
    apply(fresh());          // the report too: never the mod before's
  }

  async function chooseSrc() {
    const d = await open({ directory: true, title: "The mod's folder (the one with mod.json)" });
    if (typeof d === "string") {
      src = d;
      out = "";
      modId = "";
      reset();
      line = "Now Preview: nothing is written yet.";
      bad = false;
    }
  }

  async function chooseOut() {
    const d = await open({ directory: true, title: "Where to put the converted copy (a new folder is made in it)" });
    if (typeof d === "string") out = `${d.replace(/[\\/]+$/, "")}\\${base(src)}_kit`;
  }

  function key() {
    return `${src.trim()}|${modId.trim()}`;
  }

  async function preview() {
    if (!src.trim()) {
      line = "Choose the mod's folder first.";
      bad = true;
      return;
    }
    busy = true;
    const r = await onrun(src.trim(), "", modId.trim(), false, []);
    busy = false;
    reset();
    const v = convertView(r);
    line = v.line;
    bad = v.bad;
    if (!r.ok) return;
    if (!modId.trim()) modId = r.value.mod_id;
    changes = r.value.changes;
    manual = r.value.manual;
    ticked = new Set(changes.map((c) => c.id));      // every change ticked at first
    report = r.value.report;
    previewFor = key();
    step = v.step;
  }

  async function makeCopy() {
    if (previewFor !== key()) {
      line = "The folder or the id changed since the preview: Preview again first.";
      bad = true;
      reset();
      return;
    }
    busy = true;
    const r: Answer = await onrun(src.trim(), out.trim(), modId.trim(), true, skipList(changes, ticked));
    busy = false;
    const v = convertView(r);
    line = v.line;
    bad = v.bad;
    apply(afterMake(now(), r, src));      // a refusal keeps all; Try it uses the made copy, whatever the field says later
  }

  async function tryIt() {
    if (!made) return;
    busy = true;
    const said = await ontry(made.copy, made.original, made.originalName);
    busy = false;
    if (said !== null) tried = said;
  }

  function toggle(set: Set<string>, id: string) {
    const next = new Set(set);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    return next;
  }
</script>

<div class="head"><h1>Convert a mod to SC Mod Kit</h1></div>
<p class="help">For a mod made with code but without SC Mod Kit. It makes a copy that runs on the kit, and shows each change
  first: tick the ones you want. The mod itself is never changed.</p>

<Card>
  <h2><span class="num">1</span> The mod</h2>
  <div class="form">
    <span class="name">The mod's folder</span>
    <div class="row"><input bind:value={src} disabled={step === 3} /><button onclick={chooseSrc}>Choose…</button></div>
    <span class="name">Id for the kit</span>
    <div class="row"><input bind:value={modId} placeholder="empty: from the mod's name" /></div>
  </div>
  <div class="actions">
    <button class:primary={step === 1} disabled={busy} onclick={preview}>Preview</button>
  </div>
  <p class="line" class:bad>{line}</p>
</Card>

{#if step >= 2}
  {#each groups as g (g.kind)}
    <Card>
      <h3>{g.title}</h3>
      <p class="muted">{g.about}</p>
      {#each g.items as c (c.id)}
        <div class="change">
          <label class="tick">
            <input type="checkbox" checked={ticked.has(c.id)} disabled={step === 3}
                   onchange={() => (ticked = toggle(ticked, c.id))} />
            <span class="plain">{c.plain}</span>
          </label>
          <span class="where">{c.where}</span>
          <button class="link" onclick={() => (open_ = toggle(open_, c.id))}>
            {open_.has(c.id) ? "Hide the code" : "Show the code"}</button>
          {#if open_.has(c.id)}
            {@const d = diffLines(c.before, c.after)}
            <div class="code">
              <div><span class="cap">Before</span><pre>{#each d.before as l}<span class:minus={l.changed}>{l.text}</span>
{/each}</pre></div>
              <div><span class="cap">After</span><pre>{#each d.after as l}<span class:plus={l.changed}>{l.text}</span>
{/each}</pre></div>
            </div>
          {/if}
        </div>
      {/each}
    </Card>
  {/each}

  <Card>
    <h3>Left for you</h3>
    {#if manual.length === 0}
      <p class="muted">Nothing: the converter took care of everything it found.</p>
    {:else}
      <p class="muted">{LEFT_FOR_YOU}</p>
      {#each manual as m}
        <div class="manual">
          <span class="plain">{m.what}</span>
          <span class="where">{m.where}</span>
          <button class="link" onclick={() => ondoc(m.doc)}>How</button>
        </div>
      {/each}
    {/if}
  </Card>

  <Card>
    <h2><span class="num">2</span> The copy</h2>
    <div class="form">
      <span class="name">Put the copy in</span>
      <div class="row"><input bind:value={out} placeholder="empty: next to the mod, in <folder>_kit" disabled={step === 3} />
        <button onclick={chooseOut} disabled={step === 3}>Choose…</button></div>
    </div>
    <div class="actions">
      <button class:primary={step === 2} disabled={busy || step === 3} onclick={makeCopy}>
        Make the copy ({ticked.size} of {changes.length} changes)</button>
    </div>
  </Card>
{/if}

{#if step === 3 && copy}
  <Card>
    <h2><span class="num">3</span> Try it</h2>
    <p>The copy: <code>{copy}</code>. The report is next to it (CONVERT_REPORT.txt).</p>
    <div class="actions">
      <button class="primary" disabled={busy || !gameName} onclick={tryIt}>Try it in the game</button>
      <span class="muted">{gameName ? `in ${gameName}: the copy goes in its mods folder, the old mod is switched off there`
                                    : "Choose a game at the top first."}</span>
    </div>
    {#if tried}<p class="line">{tried}</p>{/if}
  </Card>
{/if}

{#if report}
  <details class="full"><summary>The whole report</summary><pre class="report">{report}</pre></details>
{/if}

<style>
  .head h1 {
    margin: 0 0 var(--space-2);
    font-size: 20px;
    font-weight: 600;
  }
  h2, h3 {
    margin: 0 0 var(--space-2);
    font-size: 15px;
    font-weight: 600;
  }
  .num {
    display: inline-block;
    width: 22px;
    height: 22px;
    line-height: 22px;
    text-align: center;
    border-radius: 50%;
    background: var(--accent, #3b6fd8);
    color: white;
    font-size: 12px;
    margin-right: var(--space-2);
  }
  .help, .muted {
    color: var(--muted);
  }
  .help {
    margin: 0 0 var(--space-4);
    max-width: 760px;
  }
  .muted {
    font-size: var(--size-small);
    margin: 0 0 var(--space-2);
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
  .actions {
    display: flex;
    gap: var(--space-3);
    align-items: center;
    margin: var(--space-3) 0 var(--space-2);
  }
  .line {
    margin: 0;
  }
  .line.bad {
    color: var(--danger, #b3261e);
  }
  .change, .manual {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto auto;
    gap: var(--space-1) var(--space-3);
    align-items: center;
    padding: var(--space-2) 0;
    border-top: 1px solid var(--line, #e3e5ea);
  }
  .tick {
    display: flex;
    gap: var(--space-2);
    align-items: baseline;
  }
  .where {
    color: var(--muted);
    font-family: var(--font-mono);
    font-size: 12px;
  }
  .link {
    background: none;
    border: none;
    color: var(--accent, #3b6fd8);
    cursor: pointer;
    padding: 0;
  }
  .code {
    grid-column: 1 / -1;
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    gap: var(--space-2);
  }
  .code > div {
    min-width: 0;             /* a long line scrolls inside its pane instead of pushing the other out */
  }
  .cap {
    color: var(--muted);
    font-size: var(--size-small);
  }
  .code pre, .report {
    margin: 0;
    max-height: 320px;
    overflow: auto;
    background: var(--sunken);
    border-radius: var(--radius);
    padding: var(--space-2);
    font-family: var(--font-mono);
    font-size: 12px;
    white-space: pre;
  }
  .minus {
    background: rgba(214, 69, 65, 0.16);
  }
  .plus {
    background: rgba(46, 160, 67, 0.18);
  }
  .full {
    margin-top: var(--space-3);
  }
  .report {
    white-space: pre-wrap;
    max-height: 420px;
  }
</style>
