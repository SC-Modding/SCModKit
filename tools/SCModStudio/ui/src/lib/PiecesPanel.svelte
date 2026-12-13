<script lang="ts">
  // Rigs 1.4.5 part 2: the rig's pieces in drawing order (the first drawn lowest), with the scene's other draws placed
  // among them (the eyes riding the neck, a glove, another rig); each moved up and down. Bring in a PSD... takes a
  // modder's layers painted over the picture picked in "Fills for" as pieces, their art and fills (shown first, each
  // row changeable, nothing written until Bring it in); Write a starting PSD... saves one with no art in it; Use a
  // picture... takes a piece's art on the picked picture from a PNG the picture's size. The change saves with the rig.
  import { open, save } from "@tauri-apps/plugin-dialog";

  import { toBytes, type Api } from "./api";
  import type { Pixels } from "./cutview";
  import { fromBase64, toBase64 } from "./paint";
  import { pixelsOfBytes } from "./pixels";
  import { PsdError, readPsd, type Psd } from "./psd";
  import { CHECKS_ON, queuedPick } from "./picks";
  import { applyImport, checkRows, importRows, startingPsd, type ImportFile, type ImportRow, type Role } from "./psdimport";
  import { movePiece, piecesOf, removePiece, setPiece, type RigModel } from "./rig";
  import type { SceneDraw } from "./rigcheck";

  let { api, model, folder, picture, draws = [], onchange, push }: {
    api: Api;
    model: RigModel;
    folder: string;
    picture: string;                        // the picture art and fills are for (Fills for's), as the scene names it
    draws?: SceneDraw[];                    // the scene's layers (open_rig's scene "draws"); the skin's are left out
    onchange: (m: RigModel) => void;
    push: (kind: "info" | "ok" | "error", text: string) => void;
  } = $props();

  let busy = $state(false);

  // a file chosen: the dialog, or (a debug build only) a path the Studio's own check queued (picks.ts)
  async function pick(kind: "open" | "save", opts: Parameters<typeof save>[0] & { filters?: { name: string; extensions: string[] }[] }) {
    const queued = queuedPick(window as unknown as { __scmkPicks?: string[] }, CHECKS_ON);
    if (queued) return queued;
    return kind === "open" ? open(opts) : save(opts);
  }
  let review = $state<{ psd: Psd; rows: ImportRow[]; from: string } | null>(null);

  const short = (p: string) => p.slice(p.lastIndexOf("/") + 1);
  const pieces = $derived(piecesOf(model));
  const bones = $derived(model.skin.slice(1).map((c) => c.bone));
  const others = $derived(draws.filter((d) => d.kind !== "skin"));
  const after = $derived(model.sceneAfter ?? {});
  // each draw's place: the piece it's drawn after (one the rig has), else among the pictures (under every piece)
  const placeOf = (d: SceneDraw) => {
    const p = after[String(d.index)];
    return p && pieces.some((x) => x.name === p) ? p : null;
  };
  type Entry = { kind: "piece"; name: string } | { kind: "draw"; draw: SceneDraw };
  const entries = $derived.by<Entry[]>(() => [
    ...others.filter((d) => !placeOf(d)).map((draw) => ({ kind: "draw" as const, draw })),
    ...pieces.flatMap((p) => [{ kind: "piece" as const, name: p.name },
                              ...others.filter((d) => placeOf(d) === p.name).map((draw) => ({ kind: "draw" as const, draw }))]),
  ]);

  function setAfter(d: SceneDraw, piece: string | null) {
    const next = { ...after };
    if (piece) next[String(d.index)] = piece;
    else delete next[String(d.index)];
    onchange({ ...model, sceneAfter: next });
  }

  // a draw moved one place: under the piece it's after (to the one before it, or among the pictures), or over the next
  function moveDraw(d: SceneDraw, by: number) {
    const names = pieces.map((p) => p.name);
    const at = placeOf(d) ? names.indexOf(placeOf(d)!) : -1;
    const to = Math.min(Math.max(at + by, -1), names.length - 1);
    setAfter(d, to < 0 ? null : names[to]);
  }

  function setBone(name: string, bone: string) {
    const p = pieces.find((x) => x.name === name);
    if (!p) return;
    const next = { ...p };
    if (bone) next.bone = bone;
    else delete next.bone;
    if (!next.bone && !next.shape) return push("error", `${name} needs a bone or a shape: bring in a "${name} shape" layer first.`);
    onchange(setPiece(model, next));
  }

  async function writeFiles(files: ImportFile[], at: string): Promise<boolean> {
    for (const f of files) {
      const name = f.name.startsWith("fill/") ? f.name.slice("fill/".length) : f.name;
      const r = await api.rigFillWrite(at, name, f.w, f.h, toBase64(new Uint8Array(f.rgba.buffer, f.rgba.byteOffset, f.rgba.byteLength)));
      if (!r.ok) {
        push("error", r.error);
        return false;
      }
    }
    return true;
  }

  async function bringIn() {
    if (!picture) return push("error", "The rig has no picture to bring a PSD in for: choose one first.");
    const f = await pick("open", { title: `A PSD painted over ${short(picture)}`, filters: [{ name: "PSD", extensions: ["psd"] }] });
    if (typeof f !== "string") return;
    busy = true;
    try {
      const r = await api.psdBytes(f);
      if (!r.ok) return push("error", r.error);
      const psd = readPsd(toBytes(r.value));
      const rows = importRows(psd, model, picture);
      if ("refused" in rows) return push("error", rows.refused);
      review = { psd, rows, from: f };
    } catch (e) {
      push("error", e instanceof PsdError ? `That PSD can't be brought in: ${e.message}.` : String(e));
    } finally {
      busy = false;
    }
  }

  function setRow(i: number, change: Partial<ImportRow>) {
    if (!review) return;
    review = { ...review, rows: review.rows.map((r, k) => (k === i ? { ...r, ...change } : r)) };
  }

  async function bringItIn() {
    if (!review) return;
    const why = checkRows(review.rows, model);
    if (why) return push("error", why);
    const [m, at, pic] = [model, folder, picture];
    busy = true;
    try {
      const { model: next, files } = applyImport(m, pic, review.rows, review.psd);
      if (!(await writeFiles(files, at))) return;
      onchange(next);
      review = null;
      push("ok", `Brought in ${files.length} file${files.length === 1 ? "" : "s"} for ${short(pic)}: Preview shows the pieces; save the rig to keep them.`);
    } finally {
      busy = false;
    }
  }

  async function writeStart() {
    if (!picture) return push("error", "The rig has no picture: choose one first.");
    const f = await pick("save", { title: `A starting PSD for ${short(picture)}`, defaultPath: `${short(picture).replace(/\.[^.]*$/, "")}_pieces.psd`,
                           filters: [{ name: "PSD", extensions: ["psd"] }] });
    if (typeof f !== "string") return;
    busy = true;
    try {
      const paintings: Record<string, Uint8Array> = {};
      for (const [b, s] of Object.entries(model.paint ?? {})) paintings[b] = fromBase64(s);
      const shapes: Record<string, Pixels> = {};
      for (const p of pieces) {
        if (!p.shape) continue;
        const r = await api.rigPicture(null, folder, { file: p.shape });
        const px = r.ok ? await pixelsOfBytes(toBytes(r.value)) : null;
        if (px) shapes[p.name] = px;
      }
      const bytes = startingPsd(model, picture, paintings, shapes);
      const w = await api.psdWrite(f, toBase64(bytes));
      if (!w.ok) return push("error", w.error);
      push("ok", `Wrote ${short(f)}: put the game's picture in its bottom layer, paint each piece on its own layer, then Bring in a PSD.`);
    } finally {
      busy = false;
    }
  }

  async function usePicture(name: string) {
    const p = pieces.find((x) => x.name === name);
    if (!p || !picture) return;
    const [W, H] = model.size;
    const f = await pick("open", { title: `${name}'s art on ${short(picture)} (a PNG ${W} x ${H}, see-through round it)`,
                           filters: [{ name: "PNG pictures", extensions: ["png"] }] });
    if (typeof f !== "string") return;
    const [m, at, pic] = [model, folder, picture];
    busy = true;
    try {
      const r = await api.psdBytes(f);
      if (!r.ok) return push("error", r.error);
      const px = await pixelsOfBytes(toBytes(r.value));
      if (!px) return push("error", "That file isn't a picture the Studio can read: save it as PNG.");
      if (px.width !== W || px.height !== H) return push("error", `That picture is ${px.width} x ${px.height}; ${short(pic)} is ${W} x ${H}: save the art at the picture's size.`);
      // the art as one layer of a PSD of its own: the same way in as Bring in a PSD
      const psd: Psd = { width: W, height: H, layers: [
        { name: "game", hidden: false, box: [0, 0, 0, 0], rgba: new Uint8ClampedArray(0), notes: [], kind: "pixels" },
        { name, hidden: false, box: [0, 0, W, H], rgba: px.data, notes: [], kind: "pixels" }] };
      const rows: ImportRow[] = [{ layer: 1, layerName: name, role: "art", piece: name, bone: p.bone ?? null, notes: [] }];
      const { model: next, files } = applyImport(m, pic, rows, psd);
      if (!files.length) return push("error", "That picture is see-through all over: nothing to use.");
      if (!(await writeFiles(files, at))) return;
      onchange(next);
      push("ok", `${name}'s art on ${short(pic)} is ${files[0].name}: Preview shows it.`);
    } finally {
      busy = false;
    }
  }

  const ROLES: [Role, string][] = [["art", "Piece with art"], ["shape", "Piece, shape only"], ["fill", "Fill"], ["out", "Left out"]];
</script>

<section class="pieces" aria-label="Pieces">
  <h3 class="label">Pieces</h3>
  <div class="buttons">
    <button class="small" disabled={busy} onclick={bringIn}>Bring in a PSD...</button>
    <button class="small" disabled={busy} onclick={writeStart}>Write a starting PSD...</button>
  </div>
  {#if review}
    <div class="review" aria-label="The PSD's layers">
      <p class="muted">{short(review.from)}, for {short(picture)}: each layer, bottom to top, and what it becomes.</p>
      {#each review.rows as r, i (r.layer)}
        <div class="row">
          <span class="layer" title={r.layerName}>{r.layerName}</span>
          <select value={r.role} disabled={busy} aria-label={`What ${r.layerName} becomes`}
                  onchange={(e) => setRow(i, { role: (e.currentTarget as HTMLSelectElement).value as Role })}>
            {#each ROLES as [v, t] (v)}<option value={v}>{t}</option>{/each}
          </select>
          {#if r.role !== "out"}
            <input type="text" value={r.piece} disabled={busy} aria-label={`The piece ${r.layerName} names`}
                   onchange={(e) => setRow(i, { piece: (e.currentTarget as HTMLInputElement).value.trim() })} />
            {#if r.role === "art" || r.role === "shape"}
              <select value={r.bone ?? ""} disabled={busy} aria-label={`The bone of ${r.piece}`}
                      onchange={(e) => setRow(i, { bone: (e.currentTarget as HTMLSelectElement).value || null })}>
                <option value="">No bone</option>
                {#each bones as b (b)}<option value={b}>{b}</option>{/each}
              </select>
            {/if}
          {/if}
          {#each r.notes as n (n)}<span class="note">{n}</span>{/each}
        </div>
      {/each}
      <div class="buttons">
        <button class="small" disabled={busy} onclick={bringItIn}>Bring it in</button>
        <button class="small" disabled={busy} onclick={() => (review = null)}>Cancel</button>
      </div>
    </div>
  {/if}
  {#if entries.length}
    <p class="muted">Drawn first to last, over the pictures: move a piece up to draw it over the ones before it.</p>
    <ol class="list">
      {#each entries as e (e.kind === "piece" ? `p:${e.name}` : `d:${e.draw.index}`)}
        {#if e.kind === "piece"}
          {@const p = pieces.find((x) => x.name === e.name)!}
          <li class="entry" data-piece={p.name}>
            <span class="pname">{p.name}</span>
            <select value={p.bone ?? ""} disabled={busy} aria-label={`The bone of ${p.name}`}
                    onchange={(ev) => setBone(p.name, (ev.currentTarget as HTMLSelectElement).value)}>
              <option value="">No bone</option>
              {#each bones as b (b)}<option value={b}>{b}</option>{/each}
            </select>
            <span class="muted small-text">{p.shape ? "shape" : "painting"}{Object.keys(p.art ?? {}).length ? `, art on ${Object.keys(p.art ?? {}).map(short).join(", ")}` : ""}</span>
            <span class="moves">
              <button class="small" disabled={busy || pieces[0]?.name === p.name} aria-label={`Move ${p.name} down`} onclick={() => onchange(movePiece(model, p.name, -1))}>Down</button>
              <button class="small" disabled={busy || pieces[pieces.length - 1]?.name === p.name} aria-label={`Move ${p.name} up`} onclick={() => onchange(movePiece(model, p.name, 1))}>Up</button>
              <button class="small" disabled={busy || !picture} onclick={() => usePicture(p.name)}>Use a picture...</button>
              <button class="small" disabled={busy} aria-label={`Remove ${p.name}`} onclick={() => onchange(removePiece(model, p.name))}>Remove</button>
            </span>
          </li>
        {:else}
          <li class="entry draw" data-draw={e.draw.index}>
            <span class="pname">{e.draw.label}</span>
            <span class="muted small-text">the scene's {e.draw.kind === "other" ? "draw" : e.draw.kind}{placeOf(e.draw) ? `, after ${placeOf(e.draw)}` : ", among the pictures"}</span>
            <span class="moves">
              <button class="small" disabled={busy || !placeOf(e.draw)} aria-label={`Move ${e.draw.label} down`} onclick={() => moveDraw(e.draw, -1)}>Down</button>
              <button class="small" disabled={busy || !pieces.length || placeOf(e.draw) === pieces[pieces.length - 1]?.name} aria-label={`Move ${e.draw.label} up`} onclick={() => moveDraw(e.draw, 1)}>Up</button>
            </span>
          </li>
        {/if}
      {/each}
    </ol>
  {:else}
    <p class="muted">No pieces yet: cut a painted bone out (Cut it out), or bring in a PSD of your own layers.</p>
  {/if}
</section>

<style>
  .pieces {
    display: grid;
    gap: 6px;
    margin-top: 12px;
    min-width: 0;
  }
  .buttons,
  .moves {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .review {
    display: grid;
    min-width: 0;
    gap: 4px;
    padding: 6px;
    border: 1px solid var(--border);
    border-radius: 6px;
  }
  .row,
  .entry {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 8px;
    align-items: center;
  }
  .layer,
  .pname {
    min-width: 6em;
    font-weight: 600;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .note {
    font-size: 0.85em;
    color: var(--muted, inherit);
  }
  .list {
    margin: 0;
    padding-left: 18px;
    display: grid;
    gap: 4px;
  }
  .draw .pname {
    font-weight: 400;
    font-style: italic;
  }
  .muted {
    margin: 0;
    /* a file's path is one long word: it breaks anywhere rather than widen the panel past its edge */
    overflow-wrap: anywhere;
  }
  .small-text {
    font-size: 0.85em;
  }
  .row input[type="text"] {
    width: 9em;
  }
  .row select,
  .row input {
    max-width: 100%;
  }
</style>
