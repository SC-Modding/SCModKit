<script lang="ts">
  // Stage 2, under Paint's brush: the selected painted bone cut out of the rig's picture, so it moves as a piece of its
  // own over what was behind it, which is filled: by the built-in fill (made by the game as the rig loads, never
  // written), or by a picture of the person's own (Export the hole for a paint program, then Use a picture). Preview
  // and Motion draw the cut as the game does; the change saves with the rig. Or by AI fill: the person's own ComfyUI
  // draws it (a job that can be stopped; the Studio works on meanwhile), its settings kept in this window's storage.
  import { listen } from "@tauri-apps/api/event";
  import { open } from "@tauri-apps/plugin-dialog";
  import { onDestroy } from "svelte";

  import { aiFillJob } from "./aifill";

  import type { Api } from "./api";
  import { fillStale, holeFiles, softPainting } from "./cutfiles";
  import { cutBox } from "./cuts";
  import { fromBase64, paintSize, toBase64 } from "./paint";
  import { pixelsOf, pixelsOfBytes } from "./pixels";
  import type { Pixels } from "./cutview";
  import { cutEntry, fillPath, setCutEntry, setSkip, type CutEntry, type RigModel } from "./rig";

  let { api, model, bone, folder, url, picture, choices = [], onpick = () => {}, onchange, onentry, push }: {
    api: Api;
    model: RigModel;
    bone: string;
    folder: string;
    url: string | null;                     // the picture whose fill is made, for Export the hole and AI fill
    picture: string;                        // (1.4.5) that picture's name, as the scene names it
    choices?: string[];                     // (1.4.5) the scene's pictures the rig bends, the rig's own first
    onpick?: (picture: string) => void;     // (1.4.5) another of them picked
    onchange: (m: RigModel) => void;
    /** a fill set once a job ends (a picture used, an AI fill): for the rig, picture and bone it started on, which the
     *  section applies to its model as it is then, if that rig is still open */
    onentry: (folder: string, picture: string, bone: string, entry: CutEntry) => void;
    push: (kind: "info" | "ok" | "error", text: string) => void;
  } = $props();

  let busy = $state(false);
  let own = $state(false);                  // "A picture of your own" chosen, no picture used yet
  let ai = $state(false);                   // "AI fill" chosen

  // AI fill's settings, kept for the next time (this window's storage, as the Rigs section's last folder)
  const AI_KEY = "scmk.studio.aifill";
  const kept = (() => {
    try {
      return JSON.parse(localStorage.getItem(AI_KEY) ?? "{}") as { address?: string; checkpoint?: string; words?: string };
    } catch {
      return {};
    }
  })();
  let address = $state(kept.address ?? "http://127.0.0.1:8188");
  let checkpoint = $state(kept.checkpoint ?? "");
  let words = $state(kept.words ?? "");
  let checkpoints = $state<string[]>(kept.checkpoint ? [kept.checkpoint] : []);
  let running = $state(false);
  let line = $state("");
  let lastSeed = $state<number | null>(null);
  $effect(() => {
    localStorage.setItem(AI_KEY, JSON.stringify({ address, checkpoint, words }));
  });
  const unlisten = listen<{ step?: string; text?: string; done?: number }>("studio://ai", (e) => {
    if (running) line = `${e.payload.text ?? "Working..."}${e.payload.step === "draw" ? ` (${e.payload.done} s)` : ""}`;
  });
  onDestroy(() => {
    unlisten.then((f) => f());
  });

  const entry = $derived<CutEntry | null>(cutEntry(model, picture, bone));
  const skipped = $derived((model.cuts?.skip ?? []).includes(picture));
  const short = (p: string) => p.slice(p.lastIndexOf("/") + 1);
  const first = $derived(model.skin[0]?.bone === bone);
  const paint = $derived(model.paint?.[bone] ? fromBase64(model.paint[bone]) : null);
  const box = $derived.by(() => {
    if (!paint) return null;
    const [pw, ph] = paintSize(model.size[0], model.size[1]);
    return cutBox(paint, pw, ph, model.size[0], model.size[1]);
  });
  const ownChosen = $derived(!ai && (!!entry?.fill || own));
  // another bone chosen: its own fill shows, not the last bone's choice
  $effect(() => {
    void bone;
    own = ai = false;
  });

  function setEntry(e: CutEntry | null) {
    onchange(setCutEntry(model, picture, bone, e));
  }

  function toggle(on: boolean) {
    own = false;
    setEntry(on ? {} : null);
  }

  function builtIn() {
    own = ai = false;
    setEntry({});
  }

  async function listCheckpoints() {
    const r = await api.rigAiModels(address);
    if (!r.ok) return push("error", r.error);
    checkpoints = r.value.checkpoints;
    if (!checkpoints.includes(checkpoint)) checkpoint = checkpoints[0] ?? "";
  }

  async function pngB64(p: Pixels): Promise<string> {
    const c = new OffscreenCanvas(p.width, p.height);
    c.getContext("2d")!.putImageData(new ImageData(p.data as Uint8ClampedArray<ArrayBuffer>, p.width, p.height), 0, 0);
    return toBase64(new Uint8Array(await (await c.convertToBlob({ type: "image/png" })).arrayBuffer()));
  }

  async function makeIt(again: boolean) {
    if (!checkpoint) return push("error", "Choose a checkpoint: List shows the ones your ComfyUI has.");
    running = busy = true;
    line = "Getting the picture ready...";
    try {
      let seed = Math.floor(Math.random() * 2 ** 31);
      if (again && seed === lastSeed) seed = (seed + 1) % 2 ** 31;
      // the bone, rig and model as they are now: the job keeps them while the panel may move on
      const r = await aiFillJob({ bone, folder, model, url, picture, address, checkpoint, words, seed },
                                { pixelsOf, pngB64, pixelsOfBytes, rigAiFill: api.rigAiFill, rigFillWrite: api.rigFillWrite });
      if (!r.ok) return push(r.error === "Stopped." ? "info" : "error", r.error);
      lastSeed = r.seed;
      onentry(r.folder, r.picture, r.bone, r.entry);
      push("ok", `ComfyUI filled the hole behind ${r.bone} (seed ${r.seed}): Preview shows it; Again makes another.`);
    } catch (e) {
      push("error", e instanceof Error ? e.message : String(e));
    } finally {
      running = busy = false;
      line = "";
    }
  }

  async function exportHole() {
    if (!url) return push("error", "The rig has no picture to cut: choose one first.");
    const [bone_, folder_, model_, picture_] = [bone, folder, model, picture];   // as they are now, while the files are made
    busy = true;
    try {
      const f = holeFiles(await pixelsOf(url), model_, bone_);
      const bone = bone_, folder = folder_;
      if (!f) return push("error", `${bone} has nothing painted to cut out.`);
      const [w, h] = [f.box[2] - f.box[0], f.box[3] - f.box[1]];
      const dir = fillPath(model_, picture_, bone).split("/")[1];      // fill/<picture>/: that picture's folder
      for (const [name, px] of [[`${dir}/${bone}_hole.png`, f.hole], [`${dir}/${bone}_start.png`, f.start]] as const) {
        const r = await api.rigFillWrite(folder, name, w, h, toBase64(new Uint8Array(px.buffer, px.byteOffset, px.byteLength)));
        if (!r.ok) return push("error", r.error);
      }
      push("ok", `Wrote fill/${dir}/${bone}_hole.png and fill/${dir}/${bone}_start.png: paint over the start picture, save it, then Use a picture`);
    } catch (e) {
      push("error", e instanceof Error ? e.message : String(e));
    } finally {
      busy = false;
    }
  }

  async function usePicture() {
    if (!box) return push("error", `${bone} has nothing painted to cut out.`);
    const [b, at, bx, pic, path] = [bone, folder, box, picture, fillPath(model, picture, bone)];   // as they are now, while the dialog is open
    const f = await open({ title: `The picture behind ${bone} (${box[2] - box[0]} x ${box[3] - box[1]}, PNG)`,
                           filters: [{ name: "PNG pictures", extensions: ["png"] }] });
    if (typeof f !== "string") return;
    busy = true;
    try {
      const r = await api.rigFillUse(at, b, path.slice("fill/".length), f, bx);
      if (!r.ok) return push("error", r.error);
      own = false;
      onentry(at, pic, b, { fill: path, at: [bx[0], bx[1]] });
      push("ok", `${path} is the picture behind ${b}: Preview shows it, and it goes into the mod's fills archive when you make the zip.`);
    } finally {
      busy = false;
    }
  }
</script>

{#if paint && !first}
  <div class="cut">
    <label class="row" title="Moves as a piece of its own over what was behind it, which is filled">
      <input type="checkbox" class="check" checked={!!entry} disabled={busy}
             onchange={(e) => toggle((e.currentTarget as HTMLInputElement).checked)} />
      Cut it out
    </label>
    {#if entry && choices.length > 1}
      <div class="pick">
        <label class="name" for="cutpick">Fills for</label>
        <select id="cutpick" value={picture} disabled={busy} title="Each of the scene's pictures the rig bends is cut; each has its own fill"
                onchange={(e) => onpick((e.currentTarget as HTMLSelectElement).value)}>
          {#each choices as c (c)}<option value={c}>{short(c)}</option>{/each}
        </select>
        <label class="row" title="This picture is drawn as it is, not cut (an outfit layer whose part shouldn't move with the bone)">
          <input type="checkbox" class="check" checked={skipped} disabled={busy}
                 onchange={(e) => onchange(setSkip(model, picture, (e.currentTarget as HTMLInputElement).checked))} />
          Skip this picture
        </label>
      </div>
    {/if}
    {#if entry && !skipped}
      <div class="choice" role="radiogroup" aria-label="What fills the hole">
        <label><input type="radio" name="cutfill" checked={!ownChosen} disabled={busy} onchange={builtIn} /> Built-in</label>
        <label><input type="radio" name="cutfill" checked={ownChosen} disabled={busy} onchange={() => { own = true; ai = false; }} /> A picture of your own</label>
        <label><input type="radio" name="cutfill" checked={ai} disabled={busy} onchange={() => { ai = true; own = false; }} /> AI fill</label>
      </div>
      {#if ai}
        <div class="ai">
          <span class="name">ComfyUI</span>
          <input type="text" bind:value={address} disabled={busy} aria-label="ComfyUI's address" />
          <span class="name">Checkpoint</span>
          <span class="pair">
            <select bind:value={checkpoint} disabled={busy} aria-label="Checkpoint">
              {#each checkpoints as c (c)}<option value={c}>{c}</option>{/each}
            </select>
            <button class="small" disabled={busy} onclick={listCheckpoints}>List</button>
          </span>
          <span class="name">Words</span>
          <input type="text" bind:value={words} disabled={busy} placeholder="what's behind it, in a few words" aria-label="Words for the AI" />
        </div>
        <div class="buttons">
          {#if running}
            <button class="small" onclick={() => api.rigAiStop()}>Stop</button>
          {:else}
            <button class="small" disabled={busy} onclick={() => makeIt(false)}>Make it</button>
            {#if entry.fill}<button class="small" disabled={busy} onclick={() => makeIt(true)}>Again</button>{/if}
          {/if}
        </div>
        {#if line}<p class="muted">{line}</p>{/if}
        {#if entry.fill && !running}<p class="muted">Behind it: {entry.fill}</p>{/if}
      {/if}
      {#if ownChosen}
        <div class="buttons">
          <button class="small" disabled={busy} onclick={exportHole}>Export the hole...</button>
          <button class="small" disabled={busy} onclick={usePicture}>Use a picture...</button>
        </div>
        {#if entry.fill}<p class="muted">Behind it: {entry.fill}</p>{/if}
      {/if}
      {#if fillStale(entry, box)}<p class="muted">{bone} was repainted since its picture was made: make it again (Export the hole, or AI fill), or the game fills the rest the built-in way.</p>{/if}
      {#if softPainting(paint)}<p class="muted">Painted soft: a harder brush gives a cleaner cut.</p>{/if}
    {/if}
  </div>
{/if}

<style>
  .cut {
    display: grid;
    gap: 6px;
    margin-top: 8px;
  }
  .row,
  .choice label {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .pick {
    display: flex;
    flex-wrap: wrap;
    gap: 6px 10px;
    align-items: center;
    margin: 4px 0;
  }
  .choice {
    display: grid;
    gap: 4px;
    padding-left: 22px;
  }
  .ai {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: 4px 8px;
    align-items: center;
    padding-left: 22px;
  }
  .pair {
    display: flex;
    gap: 6px;
  }
  .pair select {
    min-width: 0;
    flex: 1;
  }
  .buttons {
    display: flex;
    gap: 6px;
    padding-left: 22px;
  }
  .muted {
    margin: 0;
    padding-left: 22px;
  }
</style>
