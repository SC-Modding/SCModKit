<script lang="ts">
  // The Mask tool's side panel: the rig folder's masks (pictures of one colour), and a new one made from a polygon
  // drawn on the canvas or from a picture's alpha (the rig's picture, another game picture, or a file in the rig
  // folder). Only the alpha is worked out here (masks.ts); the core writes it as a PNG of one colour, so no picture's
  // colours can reach the file. The recipe is kept in masks.json with the rig's next save.
  import { ask } from "@tauri-apps/plugin-dialog";

  import { toBytes, type Api } from "./api";
  import { alphaFrom, maskClash, maskName, maskProblem, polygonAlpha, toBase64, type MaskDraw,
           type MaskRecipe } from "./masks";
  import type { Picture, RigModel } from "./rig";

  let { api, model, folder, game, picture, draw, ondraw, onchange, onoverlay, push }: {
    api: Api;
    model: RigModel;
    folder: string;
    game: string;
    picture: Picture | null;                 // the rig's own picture: the default for a mask from an alpha
    draw: MaskDraw | null;
    ondraw: (d: MaskDraw | null) => void;
    onchange: (m: RigModel) => void;
    onoverlay: (name: string | null) => void;
    push: (kind: "info" | "ok" | "error", text: string) => void;
  } = $props();

  let draft = $state<MaskRecipe | null>(null);
  let name = $state("");
  let source = $state("");                   // a mask from an alpha: "game:<path>" or "file:<name>"
  let busy = $state(false);

  const files = $derived(model.masks?.files ?? []);
  const recipes = $derived(model.masks?.recipes ?? {});
  const W = $derived(model.size[0]);
  const H = $derived(model.size[1]);
  const hex = (c: [number, number, number]) => "#" + c.map((v) => v.toString(16).padStart(2, "0")).join("");
  const rgb = (h: string): [number, number, number] => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)) as [number, number, number];
  const pictureSource = (p: Picture | null) => (!p ? "" : "game" in p ? `game:${p.game}` : `file:${p.file}`);

  function start(from: "polygon" | "alpha", n = "", recipe?: MaskRecipe) {
    name = n;
    if (recipe) draft = structuredClone($state.snapshot(recipe)) as MaskRecipe;
    else if (from === "polygon") draft = { from, points: [], feather: 2, colour: [255, 255, 255] };
    else draft = { from, picture: picture ?? { game: "" }, threshold: 0.5, box: null, feather: 0, colour: [255, 255, 255] };
    source = draft.from === "alpha" ? pictureSource(draft.picture) : "";
    ondraw(draft.from === "polygon" ? { mode: "polygon", points: draft.points, box: null }
                                    : { mode: "box", points: [], box: draft.box });
  }

  function cancel() {
    draft = null;
    ondraw(null);
  }

  // the picture's RGBA at its own size, decoded here (read by reference: from the game or the rig folder, kept nowhere)
  async function rgba(p: Picture): Promise<{ data: Uint8ClampedArray; w: number; h: number }> {
    const r = "game" in p ? await api.gamePicture(game, p.game) : await api.rigPicture(null, folder, p);
    if (!r.ok) throw new Error(r.error);
    const u = URL.createObjectURL(new Blob([toBytes(r.value) as BlobPart]));
    try {
      const img = new Image();
      img.src = u;
      await img.decode();
      const c = new OffscreenCanvas(img.naturalWidth, img.naturalHeight);
      const g = c.getContext("2d")!;
      g.drawImage(img, 0, 0);
      return { data: g.getImageData(0, 0, c.width, c.height).data, w: c.width, h: c.height };
    } finally {
      URL.revokeObjectURL(u);
    }
  }

  async function write() {
    if (!draft) return;
    const why = maskName(name);
    if (why) return push("error", why);
    const clash = maskClash(name, files, picture, recipes);
    if (clash.refuse) return push("error", clash.refuse);
    if (clash.ask && !(await ask(clash.ask, { title: "SC Mod Studio", kind: "warning" }))) return;
    busy = true;
    try {
      let alpha: Uint8Array;
      const d = $state.snapshot(draft) as MaskRecipe;
      if (d.from === "polygon") {
        if (d.points.length < 3) throw new Error("A polygon needs three points or more: click them on the canvas.");
        alpha = polygonAlpha(d.points, W, H, d.feather);
      } else {
        const p: Picture = source.startsWith("file:") ? { file: source.slice(5) } : { game: source.replace(/^game:/, "") };
        if ("game" in p && !game) throw new Error("Choose the game in the toolbar first: the mask takes one of its pictures' alpha.");
        const pic = await rgba(p);
        if (pic.w !== W || pic.h !== H) throw new Error(`The picture is ${pic.w} x ${pic.h}, the rig ${W} x ${H}: a mask is the rig's size.`);
        d.picture = p;
        alpha = alphaFrom(pic.data, W, H, d.threshold, d.box, d.feather);
      }
      const empty = maskProblem(alpha);
      if (empty) throw new Error(empty);
      const r = await api.rigMaskWrite(folder, name, W, H, d.colour, toBase64(alpha));
      if (!r.ok) throw new Error(r.error);
      onchange({ ...model, masks: { files: [...new Set([...files, name])].sort(), recipes: { ...recipes, [name]: d } } });
      onoverlay(name);
      push("ok", `Wrote ${name}: save the rig to keep how it was made.`);
      cancel();
    } catch (e) {
      push("error", e instanceof Error ? e.message : String(e));
    } finally {
      busy = false;
    }
  }

  // the canvas draws the polygon or the box; the draft follows it
  $effect(() => {
    if (!draw || !draft) return;
    if (draft.from === "polygon") draft.points = draw.points;
    else draft.box = draw.box;
  });
</script>

<section>
  <h3 class="label">Masks</h3>
  {#if files.length}
    <ul class="list">
      {#each files as f (f)}
        <li>
          <button class="link" onclick={() => onoverlay(f)}>{f}</button>
          {#if recipes[f]}<button class="small" onclick={() => start(recipes[f].from, f, recipes[f])}>Edit</button>
          {:else}<span class="muted">made outside the Studio</span>{/if}
        </li>
      {/each}
    </ul>
    <button class="small" onclick={() => onoverlay(null)}>Hide the mask</button>
  {:else}
    <p class="muted">No masks in the rig folder yet.</p>
  {/if}
  {#if !draft}
    <div class="row">
      <button class="small" onclick={() => start("polygon")}>New polygon mask</button>
      <button class="small" onclick={() => start("alpha")}>New mask from a picture</button>
    </div>
  {/if}
</section>

{#if draft}
  <section>
    <h3 class="label">{draft.from === "polygon" ? "A polygon mask" : "A mask from a picture's alpha"}</h3>
    <div class="grid">
      <span class="name">File name</span>
      <input bind:value={name} placeholder="fold_mask.png" />
      <span class="name">Colour</span>
      <input type="color" value={hex(draft.colour)} onchange={(e) => (draft!.colour = rgb((e.currentTarget as HTMLInputElement).value))} />
      <span class="name">Feather (px)</span>
      <input type="number" min="0" max="50" step="1" bind:value={draft.feather} />
      {#if draft.from === "alpha"}
        <span class="name">Picture</span>
        <input bind:value={source} placeholder="game:images/... or file:name.png" />
        <span class="name">Threshold (0 to 1)</span>
        <input type="number" min="0" max="1" step="0.05" bind:value={draft.threshold} />
      {/if}
    </div>
    <p class="muted">
      {#if draft.from === "polygon"}Click on the canvas to add points ({draft.points.length} now); drag one to move
        it, right-click one to remove it.{:else}Drag a box on the canvas to keep only what's inside
        it{draft.box ? ` (${draft.box.join(", ")})` : ""}.{/if}
    </p>
    <div class="row">
      <button class="small" onclick={cancel}>Cancel</button>
      <button class="small primary" disabled={busy} onclick={write}>Write the mask</button>
    </div>
  </section>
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
  .grid input {
    width: 100%;
    min-width: 0;
  }
  .list {
    list-style: none;
    margin: 0 0 var(--space-2);
    padding: 0;
  }
  .list li {
    display: flex;
    gap: var(--space-2);
    align-items: center;
    justify-content: space-between;
  }
  .link {
    border: none;
    background: transparent;
    padding: 2px 0;
    font-family: var(--font-mono);
    font-size: var(--size-small);
    text-decoration: underline;
  }
  .row {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    margin-top: var(--space-2);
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
</style>
