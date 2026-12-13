<script lang="ts">
  // Rigs: a rig folder (skeleton.json, skin.json) opened on its picture, read by reference from the game or the
  // rig folder. Bones are added, moved and re-parented; reach circles, the floor and the pinned edges set. Save writes
  // only what changed (the sidecar keeps every other number as it was); the kit's own checks show its mistakes.
  // Preview plays the rig being edited as the kit would after a save: the kit's skin shader and pose maths, with a
  // clock, speed, force, the quality tier, scrubbing and the deepest moment (the hold's pose).
  import { untrack } from "svelte";
  import { ask, open } from "@tauri-apps/plugin-dialog";
  import { toBytes, type Api } from "../lib/api";
  import { cutView, type CutView, type Pixels } from "../lib/cutview";
  import CutPanel from "../lib/CutPanel.svelte";
  import PiecesPanel from "../lib/PiecesPanel.svelte";
  import { pixelsOf, pixelsOfBytes } from "../lib/pixels";
  import Card from "../lib/Card.svelte";
  import GamePictureField from "../lib/GamePictureField.svelte";
  import { boneColour, drawnSkin, pointText, rgb, tintPicture, type Tier } from "../lib/reach";
  import { coveredWarnings, makeRoom, pieceWarnings, rigWarnings, type RigWarning } from "../lib/rigcheck";
  import { opacityMask } from "../lib/opacity";
  import { fitView, zoomPercent, type View } from "../lib/view";
  import { zoomPan } from "../lib/zoompan";
  import Icon from "../lib/Icon.svelte";
  import KeyBar from "../lib/KeyBar.svelte";
  import { FIT, PAUSE, PLAY, RIG_FILES, RIG_TOOLS } from "../lib/rigtools";
  import { fadeFaintReach, fixAll, fixAllNote } from "../lib/fixall";
  import RigCanvas from "../lib/RigCanvas.svelte";
  import RigPreview from "../lib/RigPreview.svelte";
  import MotionPanel from "../lib/MotionPanel.svelte";
  import KeysTable from "../lib/KeysTable.svelte";
  import Curves from "../lib/Curves.svelte";
  import MaskPanel from "../lib/MaskPanel.svelte";
  import { alphaFrom, type MaskDraw } from "../lib/masks";
  import { decodedPaint, mappedBones, mapsJson, mapsNotes, mapsOf } from "../lib/maps";
  import { MESH_TIERS, meshJson, meshNote, meshOf, meshPath, needsMesh, paintingsDrawn, previewMesh, TIER_NAMES, type TierName } from "../lib/mesh";
  import { fromBase64, paintChanges, paintSize, paintStroke, savedAfter, shownPaint, startPaint, stroke, toBase64,
           withoutPaint } from "../lib/paint";
  import { periodFrom, putBack } from "../lib/fields";
  import { outsideLink } from "../lib/live";
  import { addKey, bakedKeys, keyRows, posedFromDrag, removeKey, setKey, type Term } from "../lib/motion";
  import { dragSlide, dragTurn, poseNote } from "../lib/posing";
  import { lookForAnotherRig, previewClock as clock, previewLook, rigHistory, rigState } from "../lib/rigstate";
  import { pickedUrl, scenePictures, uncaughtWarnings, unmatchedWarnings } from "../lib/scenepics";
  import type { SceneInfo } from "../lib/api";
  import { get } from "svelte/store";
  import { animLength, deepMark, pictureNote, previewNote, renameBone, removeBone, removeCircle, setCircle, setParent,
           addBoneDragged, cutsToSave, keptSelection, piecesOf, setCutEntry, moveBone, placeAgain, SIDES, stillPlacing, visibleBox, setFloor, setPin, type Picture, type PreviewData, type RigModel } from "../lib/rig";

  let { api, game, liveDir = null, push, onhistory = () => {} }: {
    api: Api;
    /** the rig's undo and redo can go back or forward (1.2.1): for the toolbar */
    onhistory?: (canUndo: boolean, canRedo: boolean) => void;
    game: string;
    /** the mod linked to a running game (the live link), if any */
    liveDir?: string | null;
    push: (kind: "info" | "ok" | "error", text: string) => void;
  } = $props();

  // the rig being edited lives in rigState, outside this section: leaving the section keeps it
  const kept = get(rigState);
  let folder = $state(kept.folder);
  let model = $state<RigModel | null>(kept.model);
  let saved = $state(kept.saved);
  let picture = $state<Picture | null>(kept.picture);
  let savedPicture = $state(kept.savedPicture);
  // (1.4.5) the rig's own picture by the name a scene's cuts know it by (a game path, or a file beside the skin)
  const pictureName = $derived(picture ? ("game" in picture ? picture.game : picture.file) : null);
  // (1.4.5) Cut it out's pictures: every one of the scene's the rig bends, as the game's files show them (the rig's
  // own first); the one picked, its picture (the game's, by reference) shown in the preview and the canvas
  let cutPick = $state<string | null>(null);
  let cutLoaded = $state<{ name: string; url: string | null } | null>(null);   // the picked picture, for its name
  let errors = $state<string[]>(kept.errors);
  let sceneFiles = $state<string | null>(kept.sceneFiles);
  let scene = $state<SceneInfo | null>(kept.scene ?? null);
  $effect(() => rigState.set({ folder, model, saved, picture, savedPicture, errors, sceneFiles, scene }));
  let url = $state<string | null>(null);
  // 1.3.1: the zoomed view, shared by Edit, Motion and Preview; null is Fit (the whole picture)
  let view = $state<View | null>(null);
  // 1.3.1: where the picture shows (a quarter of its size), for the faint-reach check; null until it's read
  let opaque = $state.raw<Uint8Array | null>(null);
  // 1.3.1: the faint-reach check waits for a rig's paintings (until then its painted bones are only their dabs, and the
  // warnings would come and go)
  let paintReady = $state(true);
  let loaded = $state<[number, number] | null>(null);
  let tool = $state<"move" | "add" | "circle" | "mask" | "paint">("move");
  let selected = $state<string | null>(null);
  let placing = $state<string | null>(null);         // a bone placed again by the Add drag (its warning's fix)
  let nameInput = $state<HTMLInputElement | undefined>();

  let choosing = $state(false);
  let making = $state(false);
  let typed = $state("");
  let newFolder = $state("");
  let names = $state<string[]>([]);
  const cutChoices = $derived(pictureName ? scenePictures(scene, names, pictureName) : []);
  const cutOn = $derived(cutPick && cutChoices.includes(cutPick) ? cutPick : pictureName);
  // Cut it out's picture: null while the picked one loads (no fill from another picture's pixels); the canvas and
  // the preview show the rig's own meanwhile
  const cutUrl = $derived(pickedUrl(cutOn, pictureName, url, cutLoaded));
  const shownUrl = $derived(cutUrl ?? url);
  let importing = $state<{ source: string; spine: boolean; folder: string } | null>(null);
  let importNotes = $state<string[]>([]);       // what the kit leaves out of the rig imported last
  // the Mask tool: what's drawn on the canvas, and the mask shown over the rig (its file, read by reference)
  let maskDraw = $state<MaskDraw | null>(null);
  let overlayUrl = $state<string | null>(null);

  async function showMask(name: string | null) {
    if (overlayUrl) URL.revokeObjectURL(overlayUrl);
    overlayUrl = null;
    if (!name || !folder) return;
    const r = await api.rigPicture(null, folder, { file: name });
    if (!r.ok) return push("error", r.error);
    overlayUrl = URL.createObjectURL(new Blob([toBytes(r.value) as BlobPart], { type: "image/png" }));
  }
  // the Preview: its settings and clock are kept outside the section too (rigstate.ts)
  let look = $state(get(previewLook));
  // ---- Paint (1.3 C) ------------------------------------------------------------------------------------------------
  // a stroke works on the bone's painting here (`working`) and lands as one undo step on release; the paintings are
  // read from paint/<bone>.png when a rig opens and written (or removed) after the sidecar's save
  let brushSize = $state(60);
  let hardness = $state(0);          // the mesh step: 0 soft (as before), 100 hard; kept for the session as Size is
  let erasing = $state(false);
  let working: { bone: string; alpha: Uint8Array } | null = null;
  let paintTick = $state(0);
  let paintPic = $state<{ url: string; w: number; h: number } | null>(null);
  let savedPaint: Record<string, string> = {};

  function onpaint(points: [number, number][], done: boolean) {
    if (!model || !selected) return;
    const [pw, ph] = paintSize(model.size[0], model.size[1]);
    if (!working || working.bone !== selected) working = { bone: selected, alpha: startPaint(model, selected) };
    if (points.length) stroke(working.alpha, pw, ph, points, brushSize, erasing, hardness);
    paintTick++;
    if (!done) return;
    const w = working;
    working = null;
    try {
      const r = paintStroke(model, w.bone, w.alpha);
      setModel(r.model);
      if (r.note) push("info", r.note);
    } catch (e) {
      push("error", e instanceof Error ? e.message : String(e));
      paintTick++;
    }
  }

  // the selected bone's painting over the picture, in its colour (a stroke's as it goes)
  $effect(() => {
    void paintTick;
    const m = model, bone = selected;
    if (tool !== "paint" || look.view !== "edit" || !m || !bone) {
      paintPic = null;
      return;
    }
    const [pw, ph] = paintSize(m.size[0], m.size[1]);
    const saved64 = m.paint?.[bone];
    const alpha = working?.bone === bone ? working.alpha : saved64 ? fromBase64(saved64) : null;
    if (!alpha) {
      paintPic = null;
      return;
    }
    const [r, g, b] = rgb(boneColour(Math.max(0, m.bones.findIndex((x) => x.name === bone))));
    let gone = false;
    const frame = requestAnimationFrame(async () => {
      const c = new OffscreenCanvas(pw, ph);
      const ctx = c.getContext("2d")!;
      const img = ctx.createImageData(pw, ph);
      for (let k = 0; k < alpha.length; k++) {
        img.data[k * 4] = r;
        img.data[k * 4 + 1] = g;
        img.data[k * 4 + 2] = b;
        img.data[k * 4 + 3] = shownPaint(alpha[k]);
      }
      ctx.putImageData(img, 0, 0);
      const url = URL.createObjectURL(await c.convertToBlob());
      if (gone) return URL.revokeObjectURL(url);
      paintPic = { url, w: pw * 4, h: ph * 4 };
    });
    return () => {
      gone = true;
      cancelAnimationFrame(frame);
    };
  });
  let lastPaintUrl: string | null = null;
  $effect(() => {
    const u = paintPic?.url ?? null;
    if (lastPaintUrl && lastPaintUrl !== u) URL.revokeObjectURL(lastPaintUrl);
    lastPaintUrl = u;
  });

  // a rig's paintings, read by reference from paint/<bone>.png (their alpha); not an undo step
  async function loadPaint(at: string, m: RigModel) {
    paintReady = !(m.painted ?? []).length;
    try {
      await readPaint(at, m);
    } finally {
      if (folder === at) paintReady = true;
    }
    // the mesh step: a rig painted before it has no mesh yet: Save builds it (until then the game draws it as before)
    if (folder === at && model && needsMesh(model)) {
      saved = "";
      push("info", "This rig was painted before meshes: save it to build its mesh, so its painted edges bend where they're painted.");
    }
  }
  async function readPaint(at: string, m: RigModel) {
    const paint: Record<string, string> = {};
    for (const bone of m.painted ?? []) {
      const r = await api.rigPicture(null, at, { file: `paint/${bone}.png` });
      if (!r.ok) {
        push("error", r.error);
        continue;
      }
      const u = URL.createObjectURL(new Blob([toBytes(r.value) as BlobPart], { type: "image/png" }));
      try {
        const img = new Image();
        img.src = u;
        await img.decode();
        const c = new OffscreenCanvas(img.naturalWidth, img.naturalHeight);
        const g = c.getContext("2d")!;
        g.drawImage(img, 0, 0);
        paint[bone] = toBase64(alphaFrom(g.getImageData(0, 0, c.width, c.height).data, c.width, c.height, 0, null, 0));
      } catch {
        push("error", `paint/${bone}.png couldn't be read as a picture.`);
      } finally {
        URL.revokeObjectURL(u);
      }
    }
    if (folder !== at || !Object.keys(paint).length) return;
    savedPaint = { ...paint };
    if (model === m) {
      model = { ...m, paint };
      saved = JSON.stringify(model);
    } else if (model) {
      model = { ...model, paint: { ...paint, ...(model.paint ?? {}) } };
    }
  }

  // ---- the exact painting at High and up (1.3 D) ---------------------------------------------------------------------
  // the model as the sidecar takes it: no paintings (big), the bones mapped from them (the "maps" key, the preview's
  // mapped shaders)
  function forSidecar(m: RigModel): RigModel {
    return withoutPaint({ ...m, mapped: mappedBones(m), cuts: cutsToSave(m) });
  }

  // maps.json written from the paintings after a save (or removed with none); the bones that can't have one said;
  // 1 when it couldn't be written
  async function saveMaps(at: string, m: RigModel): Promise<number> {
    for (const line of mapsNotes(m)) push("info", line);
    const maps = mapsOf(m);
    const r = maps ? await api.rigMapsWrite(at, mapsJson(maps)) : await api.rigMapsRemove(at);
    // the mesh step: the mesh that follows the paintings, beside the maps (removed with them)
    const mesh = maps ? meshOf(m) : null;
    const r2 = r.ok ? (mesh ? await api.rigMeshWrite(at, meshJson(mesh)) : await api.rigMeshRemove(at)) : r;
    if (r.ok && r2.ok) return 0;
    push("error", `${r.ok ? "mesh.json" : "maps.json"} couldn't be written: ${r.ok ? (r2 as { error: string }).error : r.error}`);
    savedPaint = {};                  // the paintings count as unsaved, so the rig stays to save and the next save retries
    return 1;
  }

  // after the sidecar's save: the paintings new or changed written, the ones gone removed (those on disk too, which
  // the window may not remember writing); how many couldn't be
  async function savePaint(at: string, m: RigModel): Promise<number> {
    const now = m.paint ?? {};
    const { write, remove } = paintChanges(savedPaint, now, m.painted ?? []);
    let failed = 0;
    const [pw, ph] = paintSize(m.size[0], m.size[1]);
    const next = { ...savedPaint };
    for (const bone of write) {
      const r = await api.rigPaintWrite(at, bone, pw, ph, now[bone]);
      if (r.ok) next[bone] = now[bone];
      else {
        failed++;
        push("error", r.error);
      }
    }
    for (const bone of remove) {
      const r = await api.rigPaintRemove(at, bone);
      if (r.ok) delete next[bone];
      else {
        failed++;
        push("error", r.error);
      }
    }
    savedPaint = next;
    return failed;
  }

  // ---- What moves and Check the rig (1.3) -------------------------------------------------------------------------
  let whatMoves = $state(false);
  let tintUrl = $state<string | null>(null);
  let pointSaid = $state("");
  const tier = $derived((["light", "medium", "high"].includes(look.tier) ? look.tier : "high") as Tier);
  const drawn = $derived(model ? drawnSkin(model, tier) : []);
  // the mask is only the picture's when it's the rig's size (a picture of another size is drawn stretched)
  const checkMask = $derived(model && opaque && loaded && loaded[0] === model.size[0] && loaded[1] === model.size[1] ? opaque : null);
  // (1.4.5 part 2) a bone-less piece over a scene draw still below it: worked out from the pieces' shapes and the
  // draws' game pictures, again only when the pieces or their places change (each picture's box read once)
  const coverInput = $derived(model?.cuts?.pieces && scene?.draws?.length ? JSON.stringify({ p: model.cuts.pieces, a: model.sceneAfter ?? {} }) : "");
  const drawBoxes = new Map<string, [number, number, number, number] | null>();
  let coveredNow = $state.raw<RigWarning[]>([]);
  $effect(() => {
    const key = coverInput, m = model, at = folder, g = game, draws = scene?.draws ?? [];
    if (!key || !m) {
      coveredNow = [];
      return;
    }
    let stale = false;
    (async () => {
      const boxOf = async (bytes: Uint8Array | null) => {
        const px = bytes ? await pixelsOfBytes(bytes) : null;
        return px ? visibleBox(px.data, px.width, px.height, 1) : null;
      };
      const shapes: Record<string, [number, number, number, number]> = {};
      for (const p of piecesOf(m)) {
        if (p.bone || !p.shape) continue;
        const r = await api.rigPicture(null, at, { file: p.shape });
        const b = r.ok ? await boxOf(toBytes(r.value)) : null;
        if (b) shapes[p.name] = b;
      }
      const boxes: Record<number, [number, number, number, number] | null> = {};
      for (const d of draws) {
        if (d.kind === "skin" || !d.picture || !g) continue;
        if (!drawBoxes.has(d.picture)) {
          const r = await api.gamePicture(g, d.picture);
          drawBoxes.set(d.picture, r.ok ? await boxOf(toBytes(r.value)) : null);
        }
        boxes[d.index] = drawBoxes.get(d.picture) ?? null;
      }
      if (!stale) coveredNow = coveredWarnings(m, draws, shapes, boxes);
    })().catch(() => {
      if (!stale) coveredNow = [];
    });
    return () => {
      stale = true;
    };
  });
  const warnings = $derived(model ? [...rigWarnings(model, checkMask, paintReady),
                                     ...(model.cuts && pictureName ? uncaughtWarnings(scene, names, pictureName) : []),
                                     ...pieceWarnings(model), ...unmatchedWarnings(model.cuts, cutChoices), ...coveredNow] : []);
  // the tint follows each change, a moment after the last (a drag moves it many times)
  // (only while the picture shows, in the edit view; each new picture's URL lets the last one go)
  $effect(() => {
    if (!whatMoves || !model || look.view !== "edit") {
      tintUrl = null;
      return;
    }
    const m = model, d = drawn, p = paintedNow;
    let gone = false;
    const t = setTimeout(async () => {
      const u = await tintPicture(m, d, 0.25, p);
      if (gone) {
        if (u) URL.revokeObjectURL(u);
        return;
      }
      tintUrl = u;
    }, 60);
    return () => {
      gone = true;
      clearTimeout(t);
    };
  });
  $effect(() => {
    const u = tintUrl;
    return () => {
      if (u) URL.revokeObjectURL(u);
    };
  });

  // Fix all (1.3 C): every fix at once, one undo step, and what it did
  function fixEverything() {
    if (!model) return;
    try {
      const r = fixAll(model, checkMask);
      if (!r.done.length) return push("info", "Fix all: nothing it can fix. Move a circle, or place the bone again.");
      setModel(r.model);
      push("info", fixAllNote(r.done, r.painted));
    } catch (e) {
      push("error", e instanceof Error ? e.message : String(e));
    }
  }

  function fix(w: { fix: "place_again" | "make_room" | "fade"; bones: string[] }) {
    if (!model) return;
    if (w.fix === "fade") {
      const r = fadeFaintReach(model, w.bones[0], checkMask);
      if (r.refused) return;
      setModel(r.model);
      if (r.painted) push("info", `${w.bones[0]} now painted: the rig needs SC Mod Kit 1.3.0 or newer.`);
    } else if (w.fix === "make_room") {
      const next = makeRoom(model, w.bones);
      if (next !== model) setModel(next);
      else push("info", `Make room can't help ${w.bones.join(" and ")}: a circle's middle sits on the body's. Move one of them, or place the bone again.`);
    } else {
      placing = w.bones[0];
      selected = w.bones[0];
      edit("add");
    }
  }
  $effect(() => previewLook.set({ ...look }));
  let shown = $state<PreviewData | null>(null);
  let asked = 0;                 // the preview request answered last counts only if nothing changed meanwhile
  let motionError = $state("");
  let shownFor = $state.raw<RigModel | null>(null);   // the model the preview shown was made from  // why the motion can't be baked now (the preview keeps playing the last good one)
  let phase = $state(0);
  let paused = $state(clock.paused);
  const TIERS: Record<string, string> = { light: "Light", medium: "Medium", high: "High", ultra: "Ultra", extreme: "Extreme" };

  const dirty = $derived(!!model && (JSON.stringify(model) !== saved || JSON.stringify(picture) !== savedPicture));
  const note = $derived(model ? pictureNote(picture, !!game, loaded, model.size) : "");
  const savedNames = $derived(saved ? (JSON.parse(saved) as RigModel).bones.map((b) => b.name) : []);
  const sel = $derived(model?.bones.find((b) => b.name === selected) ?? null);
  const circle = $derived(model?.skin.find((c) => c.bone === selected) ?? null);
  const offered = $derived(names.filter((n) => !sceneFiles || n.startsWith(sceneFiles)));
  const anims = $derived(shown?.skeleton ? Object.keys(shown.skeleton.animations) : []);
  const anim = $derived(look.anim && anims.includes(look.anim) ? look.anim : (shown?.anim ?? anims[0] ?? ""));
  const length = $derived(animLength(shown?.skeleton, anim));
  const mark = $derived(shown?.deep !== undefined ? deepMark(shown.deep, length) : null);
  const said = $derived(shown ? previewNote(shown, anim) : "");
  const playing = $derived(look.view === "preview" || look.view === "motion");

  // the paintings' numbers for the preview while it plays, and the paintings for What moves at High
  // (from the model the preview was made for, as its shader is: an undo meanwhile can't put them out of step)
  const mapsNow = $derived(playing && shownFor ? mapsOf(shownFor) : null);
  // the Mesh view (the mesh step): the shown tier's mesh over the picture, and how many points
  let showMesh = $state(false);
  const meshTier = $derived((TIER_NAMES.includes(look.tier as TierName) ? look.tier : "high") as TierName);
  const meshShown = $derived(showMesh && model ? previewMesh(model, meshTier) : null);
  const meshLines = $derived(meshShown ? meshPath(meshShown) : null);
  const meshSaid = $derived(meshShown ? meshNote(meshTier, meshShown, Math.max(MESH_TIERS[meshTier].cap, MESH_TIERS[meshTier].grid[0] * MESH_TIERS[meshTier].grid[1]))
                                      : "No mesh: nothing is painted; the game bends this rig on its grid.");
  // the mesh step: the previewed tier's mesh, from the paintings the preview was made from
  // stage 2: the cut picture's base and parts for the preview, from the model shown (its paintings, cuts and fills: a
  // fill read by the path its cut names, as the game reads it); made again only when that model or the picture changes
  $effect(() => {
    const p = cutOn, own = pictureName;
    const drop = () => {
      const old = untrack(() => cutLoaded);
      if (old?.url) URL.revokeObjectURL(old.url);
    };
    if (!p || p === own) {
      drop();
      cutLoaded = null;
      return;
    }
    let stale = false;
    void loadPic(p).then((u) => {
      if (stale) {
        if (u) URL.revokeObjectURL(u);
        return;
      }
      drop();
      cutLoaded = { name: p, url: u };
    });
    return () => {
      stale = true;
    };
  });
  let cutNow = $state.raw<CutView | null>(null);
  $effect(() => {
    const m = playing ? shownFor : null, u = cutUrl, at = folder, name = cutOn ?? "";   // the picked picture's own pixels
    if (!m || !u || !m.cuts || !piecesOf(m).length) {
      cutNow = null;
      return;
    }
    let stale = false;
    (async () => {
      const picture = await pixelsOf(u);
      // a file of the rig folder's as pixels (null: not there or not a picture)
      const read = async (file: string): Promise<Pixels | null> => {
        const r = await api.rigPicture(null, at, { file });
        if (!r.ok) return null;
        const fu = URL.createObjectURL(new Blob([toBytes(r.value) as BlobPart], { type: "image/png" }));
        try {
          return await pixelsOf(fu);
        } catch {
          return null;
        } finally {
          URL.revokeObjectURL(fu);
        }
      };
      const fills: Record<string, Pixels | null> = {};
      for (const [piece, e] of Object.entries(m.cuts?.fills?.[name] ?? {})) if (e.fill) fills[piece] = await read(e.fill);
      // (1.4.5 part 2) each piece's art on this picture and its shape file
      const arts: Record<string, Pixels | null> = {}, shapes: Record<string, Pixels | null> = {};
      for (const p of piecesOf(m)) {
        const a = p.art?.[name];
        if (a) arts[p.name] = await read(a.file);
        if (p.shape) shapes[p.name] = await read(p.shape);
      }
      if (!stale) cutNow = cutView(m, picture, fills, arts, name, shapes);
    })().catch(() => {
      if (!stale) cutNow = null;
    });
    return () => {
      stale = true;
    };
  });
  const meshNow = $derived(playing && shownFor && TIER_NAMES.includes(look.tier as TierName) ? previewMesh(shownFor, look.tier as TierName) : null);
  // What moves reads the paintings at every tier: the game draws them from the mesh there (the mesh step)
  const paintedNow = $derived(model ? paintingsDrawn(model) : null);
  // the Motion view's animation: the one chosen, if the model has it (a new one before the preview knows it)
  const motionNames = $derived(model?.motion?.animations.map((a) => a.name) ?? []);
  const manim = $derived(look.anim && motionNames.includes(look.anim) ? look.anim
                         : shown?.anim && motionNames.includes(shown.anim) ? shown.anim : (motionNames[0] ?? ""));
  const ma = $derived(model?.motion?.animations.find((a) => a.name === manim) ?? null);
  const baked = $derived(bakedKeys(shown?.skeleton, manim));
  const rows = $derived(ma && selected ? keyRows(ma.made === "keys" ? ma : { ...ma, keys: baked }, selected) : []);

  function depth(name: string): number {
    let d = 0;
    for (let b = model?.bones.find((x) => x.name === name); b?.parent; b = model?.bones.find((x) => x.name === b!.parent)) d++;
    return d;
  }

  function below(name: string): Set<string> {
    const out = new Set([name]);
    let grew = true;
    while (grew) {
      grew = false;
      for (const b of model?.bones ?? []) if (b.parent && out.has(b.parent) && !out.has(b.name)) {
        out.add(b.name);
        grew = true;
      }
    }
    return out;
  }

  const LAST = "scmk.studio.rig";

  // the rig open last time comes back when the section is first shown
  $effect(() => {
    untrack(async () => {
      let at: string | null = null;
      try {
        at = localStorage.getItem(LAST);
      } catch {
        return;
      }
      if (!at || model) return;
      const r = await api.rigOpen(at);
      if (r.ok) took(r.value, at);
      else localStorage.removeItem(LAST);
    });
  });

  // again: the same rig read back after a save: the view, the bone chosen, the preview and the picture stay;
  // meanwhile: the window's model when it changed while the save ran (it stays, unsaved)
  function took(o: { model: RigModel; picture: Picture | null; errors: string[]; scene_files: string | null; scene?: SceneInfo | null }, at: string,
                again = false, meanwhile: RigModel | null = null) {
    try {
      localStorage.setItem(LAST, at);
    } catch {
      // no storage here: the rig isn't remembered
    }
    folder = at;
    if (!again) view = null;             // 1.3.1: another rig opens at Fit (a save keeps the zoom)
    placing = null;                      // another rig: no bone of the last one is being placed
    rigHistory.clear();                  // another rig: its own undo
    // after a save the paintings are the window's; one that couldn't be written keeps the rig unsaved
    const after = savedAfter(o.model, again ? model?.paint : undefined, savedPaint, again ? meanwhile : null);
    model = after.model;
    saved = after.saved;
    if (!again) {
      savedPaint = {};
      loadPaint(at, model);
      if (o.model.maps_problem) push("info", o.model.maps_problem);       // 1.3 D: a warning, the rig still plays
    }
    picture = o.picture;
    savedPicture = JSON.stringify(o.picture);
    errors = o.errors;
    sceneFiles = o.scene_files;
    scene = o.scene ?? null;
    if (!again) cutPick = null;
    if (scene) void loadNames();
    if (again) {
      selected = keptSelection(o.model, selected);
      return;
    }
    selected = null;
    importNotes = [];
    maskDraw = null;
    showMask(null);
    look = lookForAnotherRig(look);
    shown = null;
    asked++;
    showPicture();
  }

  async function showPicture() {
    if (url) URL.revokeObjectURL(url);
    url = null;
    loaded = null;
    opaque = null;
    if (!picture || !folder || ("game" in picture && !game)) return;
    const r = await api.rigPicture(game || null, folder, picture);
    if (!r.ok) {
      push("error", r.error);
      return;
    }
    const name = "game" in picture ? picture.game : picture.file;
    const type = name.toLowerCase().endsWith(".webp") ? "image/webp" : name.toLowerCase().endsWith(".png") ? "image/png" : "image/jpeg";
    const u = URL.createObjectURL(new Blob([toBytes(r.value) as BlobPart], { type }));
    const img = new Image();
    img.src = u;
    try {
      await img.decode();
      loaded = [img.naturalWidth, img.naturalHeight];
      const cv = new OffscreenCanvas(img.naturalWidth, img.naturalHeight);
      const ctx = cv.getContext("2d");
      if (ctx) {
        ctx.drawImage(img, 0, 0);
        opaque = opacityMask(ctx.getImageData(0, 0, cv.width, cv.height).data, cv.width, cv.height);
      }
    } catch {
      loaded = null;
    }
    url = u;
  }

  // another game chosen: its picture (only the game: a drag changes the model, not the picture)
  $effect(() => {
    void game;
    untrack(() => {
      if (model) showPicture();
    });
  });

  async function openRig() {
    if (dirty && !(await ask("The rig has changes that aren't saved. Throw them away?", { title: "SC Mod Studio", kind: "warning" }))) return;
    const f = await open({ directory: true, title: "A rig's folder (it has skeleton.json and skin.json)" });
    if (typeof f !== "string") return;
    const r = await api.rigOpen(f);
    if (!r.ok) return push("error", r.error);
    took(r.value, f);
    push(r.value.errors.length ? "error" : "ok", r.value.errors.length ? `Opened the rig: the kit says ${r.value.errors[0]}` : "Opened the rig");
  }

  async function loadNames() {
    if (game && !names.length) names = (await api.gamePictures(game)) ?? [];
  }

  // one of the game's pictures, by reference, for a preview or a thumbnail (1.2.1)
  async function loadPic(name: string): Promise<string | null> {
    if (!game) return null;
    const r = await api.gamePicture(game, name);
    if (!r.ok) return null;
    const ext = name.split(".").pop()?.toLowerCase();
    const type = ext === "webp" ? "image/webp" : ext === "png" ? "image/png" : "image/jpeg";
    return URL.createObjectURL(new Blob([toBytes(r.value) as BlobPart], { type }));
  }

  async function startNew() {
    if (!game) return push("error", "Choose the game in the toolbar first: a new rig is made on one of its pictures.");
    await loadNames();
    making = true;
    typed = "";
    newFolder = "";
  }

  async function chooseNewFolder() {
    const f = await open({ directory: true, title: "The new rig's folder (in your mod, for example rigs\\myscene)" });
    if (typeof f === "string") newFolder = f;
  }

  // a game picture's size, decoded here (the picture itself isn't kept)
  // with `withBox`, the part of it that shows after its size ([w, h, x0, y0, x1, y1]): a new rig starts on it (1.3)
  async function pictureSize(path: string): Promise<[number, number] | null>;
  async function pictureSize(path: string, withBox: true): Promise<number[] | null>;
  async function pictureSize(path: string, withBox = false): Promise<number[] | null> {
    const r0 = await api.gamePicture(game, path);
    if (!r0.ok) {
      push("error", r0.error);
      return null;
    }
    const u = URL.createObjectURL(new Blob([toBytes(r0.value) as BlobPart]));
    const img = new Image();
    img.src = u;
    try {
      await img.decode();
      const w = img.naturalWidth, h = img.naturalHeight;
      if (withBox) {
        const cv = document.createElement("canvas");
        cv.width = w;
        cv.height = h;
        const ctx = cv.getContext("2d");
        if (ctx) {
          ctx.drawImage(img, 0, 0);
          const box = visibleBox(ctx.getImageData(0, 0, w, h).data, w, h);
          if (box) return [w, h, ...box];
        }
      }
      return [w, h];
    } catch {
      push("error", `${path} can't be shown as a picture`);
      return null;
    } finally {
      URL.revokeObjectURL(u);
    }
  }

  // Import a rig...: a rig folder, or a Spine skeleton (then the game picture it bends)
  async function startImport(spine: boolean) {
    if (dirty && !(await ask("The rig has changes that aren't saved. Throw them away?", { title: "SC Mod Studio", kind: "warning" }))) return;
    const f = spine
      ? await open({ title: "A Spine skeleton (.json)", filters: [{ name: "Spine skeleton", extensions: ["json"] }] })
      : await open({ directory: true, title: "A rig's folder (it has skeleton.json and skin.json)" });
    if (typeof f !== "string") return;
    if (spine) await loadNames();
    typed = "";
    importing = { source: f, spine, folder: "" };
  }

  async function chooseImportFolder() {
    const f = await open({ directory: true, title: "The new rig's folder" });
    if (typeof f === "string" && importing) importing = { ...importing, folder: f };
  }

  async function doImport() {
    if (!importing) return;
    let pic: Picture | null = null, size: [number, number] | null = null;
    if (importing.spine) {
      if (!game) return push("error", "Choose the game in the toolbar first: the skeleton bends one of its pictures.");
      size = await pictureSize(typed.trim());
      if (!size) return;
      pic = { game: typed.trim() };
    }
    const r = await api.rigImport(importing.source, importing.folder, pic, size);
    if (!r.ok) return push("error", r.error);
    const at = importing.folder;
    importing = null;
    const o = await api.rigOpen(at);
    if (!o.ok) return push("error", o.error);
    took(o.value, at);
    importNotes = r.value.notes;
    push("ok", r.value.notes.length ? `Imported the rig: ${r.value.notes.length} note(s) beside it.` : "Imported the rig");
  }

  async function doExport() {
    if (!model) return;
    if (dirty) return push("error", "Save the rig first: the export copies its files as they are saved.");
    const to = await open({ directory: true, title: "An empty folder for the rig's files (in your mod, for example)" });
    if (typeof to !== "string") return;
    const r = await api.rigExport(folder, to);
    if (!r.ok) return push("error", r.error);
    push("ok", `Exported ${r.value.length} files: ${r.value.join(", ")}`);
  }

  async function make() {
    const size = await pictureSize(typed.trim(), true);
    if (!size) return;
    const r = await api.rigNew(newFolder, { game: typed.trim() }, size);
    if (!r.ok) return push("error", r.error);
    making = false;
    took(r.value, newFolder);
    push("ok", "Made the rig: one bone on the figure. Add the others by dragging from each joint to the tip of its part.");
  }

  async function usePicture(p: Picture) {
    rigHistory.record({ model, picture });
    picture = p;
    told();
    choosing = false;
    await showPicture();
  }

  async function pickFile() {
    const f = await open({ title: "A picture in the rig folder", filters: [{ name: "Pictures", extensions: ["png", "webp", "jpg", "jpeg"] }] });
    if (typeof f !== "string") return;
    const base = folder.replace(/[\\/]+$/, "") + "\\";
    if (!f.toLowerCase().startsWith(base.toLowerCase())) return push("error", "Put the picture in the rig folder first: the rig keeps only its path.");
    await usePicture({ file: f.slice(base.length).replaceAll("\\", "/") });
  }

  // false when refused: the model unchanged (a field then shows its value again, putBack)
  function change(f: () => RigModel): boolean {
    if (!model) return false;
    try {
      setModel(f());
      return true;
    } catch (e) {
      push("error", e instanceof Error ? e.message : String(e));
      return false;
    }
  }

  // ---- undo and redo (1.2.1): each change keeps what the rig was; a drag is one step -------------------------
  function told() {
    onhistory(rigHistory.canUndo, rigHistory.canRedo);
  }
  told();

  function setModel(m: RigModel, key?: string) {
    rigHistory.record({ model, picture }, key);
    model = m;
    told();
  }

  async function restore(s: { model: RigModel | null; picture: Picture | null }) {
    const again = JSON.stringify(s.picture) !== JSON.stringify(picture);
    model = s.model;
    picture = s.picture;
    selected = keptSelection(s.model, selected);   // a bone the undo took away: nothing selected
    placing = stillPlacing(s.model, placing, tool);
    told();
    if (again) await showPicture();
  }

  export function undo() {
    const s = rigHistory.undo({ model, picture });
    if (s) restore(s);
  }

  export function redo() {
    const s = rigHistory.redo({ model, picture });
    if (s) restore(s);
  }

  // the Add drag (1.3): a new bone from the joint to the tip, or the bone being placed again; one undo step
  function addDragged(from: [number, number], to: [number, number]) {
    if (!model) return;
    try {
      const name = placing ?? nextName();
      const r = placing ? placeAgain(model, placing, from, to) : addBoneDragged(model, name, from, to);
      setModel(r.model);
      selected = name;
      placing = null;
      if (r.madeRoom.length) push("info", `Made room: ${r.madeRoom.join(" and ")}'s circle is smaller.`);
      if ("clicked" in r && r.clicked) push("info", "Drag from the joint to the tip to place it all at once.");
      // the new bone's Name field gets the cursor, untouched: Ctrl+Z still undoes the add until something is typed
      setTimeout(() => {
        if (!nameInput) return;
        nameInput.defaultValue = nameInput.value;
        nameInput.focus();
      }, 0);
    } catch (e) {
      push("error", e instanceof Error ? e.message : String(e));
    }
  }

  function nextName(): string {
    for (let i = 1; ; i++) if (!model!.bones.some((b) => b.name === `bone${i}`)) return `bone${i}`;
  }

  async function save() {
    if (!model) return;
    const sent = model;                  // a change made while the save runs (a stroke) is kept, not the disk's
    const r = await api.rigSave(folder, forSidecar(model), picture);
    if (!r.ok) return push("error", r.error);
    errors = r.value;
    const failed = (await savePaint(folder, model)) + (await saveMaps(folder, model));
    const again = await api.rigOpen(folder);
    if (again.ok) {
      took(again.value, folder, true, model !== sent ? model : null);
      if (again.value.kit_note) push("info", again.value.kit_note);
    }
    if (failed) return push("error", "Saved the rig, but its paintings or maps couldn't all be written: still to save.");
    push(errors.length ? "error" : "ok", errors.length ? `Saved the rig. The kit says: ${errors[0]}` : "Saved the rig");
    if (outsideLink(folder, liveDir)) push("info", "This rig isn't in the linked mod: it doesn't go to the game");
  }

  async function check() {
    if (!model) return;
    const r = await api.rigCheck(folder, forSidecar(model));
    if (!r.ok) return push("error", r.error);
    errors = r.value;
    push(errors.length ? "error" : "ok", errors.length ? `The kit says: ${errors[0]}` : "No mistakes");
  }

  // Preview: what the kit would play after a save of the model being edited (written nowhere)
  async function startPreview(view: "preview" | "motion" = "preview") {
    if (!model) return;
    const n = ++asked, m = model, at = folder;
    const r = await api.rigPreview(at, forSidecar(m));
    if (n !== asked || model !== m || folder !== at) return;     // Move chosen, or another rig opened, meanwhile
    if (!r.ok) {
      if (view === "motion" && look.view === "motion" && shown) {
        motionError = r.error;                                    // the last good motion keeps playing
        return;
      }
      look.view = "edit";
      return push("error", r.error);
    }
    motionError = "";
    shown = r.value;
    shownFor = m;
    look.view = view;
  }

  // the Motion view: each change is baked and played again a moment after the last one
  $effect(() => {
    const m = model;
    if (look.view !== "motion" || !m) return;
    const t = setTimeout(() => untrack(() => startPreview("motion")), 300);
    return () => clearTimeout(t);
  });

  function edit(t: "move" | "add" | "circle" | "mask" | "paint") {
    asked++;
    tool = t;
    look.view = "edit";
    placing = stillPlacing(model, placing, t);   // another tool: the bone isn't being placed any more
  }

  // ---- posing by dragging (step 1.3 B): in Motion, paused, the selected part follows the drag ------------------
  // a press on the picture shows the drawing to pose on, until the next seek or play (review: not every pause)
  let poseShown = $state(false);

  let poseDrag = $state<{ press: [number, number]; slide: boolean; turn: number; dx: number; dy: number;
                          toParent?: (bone: string, dx: number, dy: number) => [number, number] } | null>(null);
  const posingNow = $derived(look.view === "motion" && paused && poseShown && !!selected && !!model);
  const poseOf = (ch: "turn" | "x" | "y") => {
    const a = model?.motion?.animations.find((x) => x.name === manim);
    const t = (a?.generators?.[selected ?? ""]?.[ch] ?? []).find((x: Term) => x.kind === "pose");
    return t && t.kind === "pose" ? t : null;
  };
  const ghosts = $derived.by(() => {
    if (!posingNow) return [];
    const tu = poseOf("turn"), px = poseOf("x"), py = poseOf("y");
    if (!tu && !px && !py) return [];
    return (["up", "down"] as const).map((side) => ({ turn: tu?.[side] ?? 0, dx: px?.[side] ?? 0, dy: py?.[side] ?? 0 }));
  });
  const posing = $derived(posingNow ? { bone: selected!, turn: poseDrag?.turn ?? 0, dx: poseDrag?.dx ?? 0, dy: poseDrag?.dy ?? 0 } : null);

  function poseDragged(stage: "start" | "move" | "end" | "cancel", at: [number, number], shift: boolean,
                       toParent?: (bone: string, dx: number, dy: number) => [number, number]) {
    if (!model || !selected) return;
    if (stage === "start") {
      const a = model.motion?.animations.find((x) => x.name === manim);
      if (!a) return push("error", "Make an animation in Motion first: a pose is one of its moves.");
      if (a.made !== "generators") {
        return push("error", `${a.name}'s keys are edited by hand: make it with generators to pose its parts.`);
      }
      clock.pause();
      paused = true;
      poseShown = true;
      poseDrag = { press: at, slide: shift, turn: 0, dx: 0, dy: 0, toParent };
      return;
    }
    if (!poseDrag) return;
    if (stage === "cancel") {                                    // a click, or the drag was taken away: nothing set
      poseDrag = null;
      return;
    }
    const b = model.bones.find((x) => x.name === selected);
    if (!b) return;
    if (poseDrag.slide) {
      const [sx, sy] = dragSlide(poseDrag.press, at);
      const [dx, dy] = poseDrag.toParent ? poseDrag.toParent(selected, sx, sy) : [sx, sy];
      poseDrag = { ...poseDrag, dx, dy };
    } else {
      poseDrag = { ...poseDrag, turn: dragTurn([b.px, b.py], poseDrag.press, at) };
    }
    if (stage !== "end") return;
    const d = poseDrag;
    poseDrag = null;
    try {
      const r = posedFromDrag(model, manim, selected, d, phase);
      if (!r) return;                                            // it rounds to nothing: nothing posed
      setModel(r.model);
      const a = r.model.motion!.animations.find((x) => x.name === manim);
      const chans = a?.generators?.[selected] ?? {};
      const terms = d.slide ? [...(chans.x ?? []), ...(chans.y ?? [])] : (chans.turn ?? []);
      const both = terms.some((x: Term) => x.kind === "pose" && x.down !== 0);
      push("info", poseNote(selected, r.side, both));
    } catch (e) {
      push("error", e instanceof Error ? e.message : String(e));
    }
  }

  function playPause() {
    poseShown = false;
    if (clock.paused) clock.play();
    else clock.pause();
    paused = clock.paused;
  }

  function seek(at: number) {
    poseShown = false;
    clock.pause();
    clock.seek(at);
    paused = true;
    phase = at;
  }

  // a refused value: the box shows the clock again
  function setPeriod(e: Event) {
    const v = periodFrom(e.currentTarget as HTMLInputElement, look.period);
    if (v === null) return push("error", "The clock is 0.2 to 5 seconds a stroke.");
    clock.setPeriod(v);
    look.period = v;
  }

  function setSpeed(v: number) {
    clock.setSpeed(v / 100);
    look.speed = v;
  }

  // the rig shown again after leaving the section: its preview again, from the model kept
  $effect(() => {
    untrack(() => {
      if ((look.view === "preview" || look.view === "motion") && model && !shown) startPreview(look.view);
    });
  });

  function num(e: Event): number {
    return Number((e.currentTarget as HTMLInputElement).value);
  }
</script>

<div class="head">
  <h1>Rigs</h1>
  {#if model}<span class="path">{folder}</span>{/if}
  <span class="gap"></span>
  {#each RIG_FILES as t (t.id)}
    {#if model || !["export", "check"].includes(t.id)}
      <button class="icon" aria-label={t.label} title={t.hint}
              onclick={() => (t.id === "open" ? openRig() : t.id === "new" ? startNew() : t.id === "import" ? startImport(false)
                : t.id === "spine" ? startImport(true) : t.id === "export" ? doExport() : check())}><Icon name={t.icon} size={18} /></button>
    {/if}
  {/each}
  {#if model}
    <button class="primary" disabled={!dirty} onclick={save}>Save the rig</button>
  {/if}
</div>

{#if importing}
  <Card title={importing.spine ? "Import a Spine skeleton" : "Import a rig"}>
    <div class="form">
      <span class="name">From</span>
      <span class="path">{importing.source}</span>
      <span class="name">The new rig's folder</span>
      <div class="row"><input bind:value={importing.folder} /><button onclick={chooseImportFolder}>Choose…</button></div>
      {#if importing.spine}
        <span class="name">The game's picture it bends</span>
        <GamePictureField bind:value={typed} {names} load={loadPic} />
      {/if}
    </div>
    <div class="actions">
      <button onclick={() => (importing = null)}>Cancel</button>
      <button class="primary" disabled={!importing.folder || (importing.spine && !typed.trim())} onclick={doImport}>Import it</button>
    </div>
  </Card>
{/if}

{#if making}
  <Card title="New rig">
    <div class="form">
      <span class="name">Its folder</span>
      <div class="row"><input bind:value={newFolder} /><button onclick={chooseNewFolder}>Choose…</button></div>
      <span class="name">The game's picture</span>
      <GamePictureField bind:value={typed} {names} load={loadPic} />
    </div>
    <div class="actions">
      <button onclick={() => (making = false)}>Cancel</button>
      <button class="primary" disabled={!newFolder || !typed.trim()} onclick={make}>Make it</button>
    </div>
  </Card>
{/if}

{#if model}
  <div class="tools" role="toolbar">
    {#each RIG_TOOLS as t (t.id)}
      {#if t.id === "whatmoves"}
        <button class="icon" class:on={whatMoves} aria-label={t.label} title={t.hint} onclick={() => (whatMoves = !whatMoves)}><Icon name={t.icon} size={18} /></button>
      {:else if t.id === "mesh"}
        <button class="icon" class:on={showMesh} aria-label={t.label} title={t.hint} onclick={() => (showMesh = !showMesh)}><Icon name={t.icon} size={18} /></button>
        <span class="sep"></span>
      {:else if t.id === "motion" || t.id === "preview"}
        <button class="icon" class:on={look.view === t.id} aria-label={t.label} title={t.hint}
                onclick={() => (t.id === "motion" ? startPreview("motion") : startPreview())}><Icon name={t.icon} size={18} /></button>
      {:else}
        <button class="icon" class:on={look.view === "edit" && tool === t.id} aria-label={t.label} title={t.hint}
                onclick={() => edit(t.id as typeof tool)}><Icon name={t.icon} size={18} /></button>
      {/if}
    {/each}
    <span class="sep"></span>
    <button class="icon" aria-label={FIT.label} title={FIT.hint} disabled={!view} onclick={() => (view = null)}><Icon name={FIT.icon} size={18} /></button>
    <span class="zoom" title="The zoom, as much of Fit">{zoomPercent(view ?? fitView(model.size[0], model.size[1]), model.size[0])}%</span>
    {#if look.view === "edit" && showMesh && tool !== "paint"}<span class="note">{meshSaid}</span>
    {:else if look.view === "edit" && whatMoves && pointSaid}<span class="note">{pointSaid}</span>
    {:else if look.view === "edit" && tool === "paint"}<span class="note">{selected ? `Painting ${selected}: paint where it moves the picture, erase where it shouldn't.` : "Select a bone, then paint where it moves the picture."}{showMesh ? ` ${meshSaid}` : ""}</span>
    {:else if look.view === "edit" && tool === "add"}<span class="note">{placing ? `Drag from ${placing}'s joint to the tip of its part.` : "Drag from the joint it bends at to the tip of the part."}</span>
    {:else if playing && said && !shown?.errors.length}<span class="note">{said}</span>{:else if model.locked}<span class="locked">{model.locked}</span>{:else if note}<span class="note">{note}</span>{/if}
  </div>
  <div class="work">
    <div class="left">
      <div class="canvas" use:zoomPan={{ W: model.size[0], H: model.size[1], get: () => view ?? fitView(model!.size[0], model!.size[1]),
                                          set: (v) => (view = v.w >= model!.size[0] ? null : v) }}>
        {#if playing && shown && !shown.errors.length}
          <RigPreview {view} preview={shown} url={shownUrl} {note} {anim} tier={look.tier} {clock} amount={look.force / 100} showBones={look.bones} maps={mapsNow} mesh={meshNow} cut={cutNow}
                      ontick={(p) => (phase = p)} {posing} {ghosts} pickable={look.view === "motion"}
                      onpick={(n) => (selected = n)} ondrag={poseDragged} />
        {:else if playing && shown}
          <p class="refused">{said}</p>
        {:else if playing}
          <p class="loading">Getting the preview…</p>
        {:else}
          <RigCanvas {view} {meshLines} {model} url={shownUrl} {selected} {tool} {placing} onadd={addDragged} onchange={(m) => setModel(m, "canvas")}
                     tint={whatMoves ? tintUrl : null} onpoint={(x, y) => (pointSaid = pointText(model!, drawn, x, y, paintedNow))}
                     onselect={(n) => (selected = n)} onerror={(t) => push("error", t)}
                     mask={tool === "mask" ? maskDraw : null} overlay={tool === "mask" ? overlayUrl : null}
                     onmask={(d) => (maskDraw = d)} brush={tool === "paint" ? { size: brushSize } : null} {onpaint}
                     paintOverlay={tool === "paint" ? paintPic : null} />
        {/if}
      </div>
      {#if playing && shown && !shown.errors.length && length > 0}
        <div class="transport">
          <button class="play icon" aria-label={paused ? PLAY.label : PAUSE.label} title={paused ? PLAY.hint : PAUSE.hint}
                  onclick={playPause}><Icon name={paused ? PLAY.icon : PAUSE.icon} size={18} /></button>
          <div class="bar">
            <input type="range" min="0" max="1" step="0.001" value={phase} aria-label="The place in the stroke"
                   disabled={length <= 0} oninput={(e) => seek(num(e))} />
            {#if mark !== null}
              <button class="deep" style="left: calc(8px + {mark} * (100% - 16px))" title="The deepest moment: the hold's pose"
                      onclick={() => seek(mark!)}>deepest</button>
            {/if}
          </div>
          <span class="time">{(phase * look.period).toFixed(2)} s of {look.period.toFixed(2)}</span>
          {#if look.view === "motion"}<span class="note">{selected ? "Drag the part up, then down (Shift slides it)." : "Click a part's dot to pose it."}</span>{/if}
        </div>
      {/if}
      {#if look.view === "motion" && ma}
        <KeyBar {model} anim={ma} {baked} {phase} {selected} onselect={(n) => (selected = n)} onseek={(p) => seek(p)}
                onchange={(m) => setModel(m)} onerror={(t) => push("error", t)} />
        <div class="under">
          {#if selected}
            <Curves keys={ma.made === "keys" ? ma.keys[selected] : baked[selected]} length={ma.length} {mark} />
            <KeysTable {rows} editable={ma.made === "keys"} length={ma.length}
                       onset={(time, field, value) => change(() => setKey(model!, manim, selected!, time, field, value))}
                       onadd={(time) => change(() => addKey(model!, manim, selected!, time))}
                       onremove={(time) => change(() => removeKey(model!, manim, selected!, time))} />
          {:else}
            <p class="muted">Choose a bone to see its moves and keys.</p>
          {/if}
        </div>
      {/if}
    </div>
    <aside class="side">
    {#if look.view === "motion"}
      <MotionPanel model={model} anim={manim} bone={selected} baked={shownFor === model ? baked : {}} error={motionError}
                   onchange={(m) => setModel(m, "motion")} onstep={(m) => setModel(m)} onanim={(n) => (look.anim = n)} onbone={(n) => (selected = n)}
                   onerror={(t) => push("error", t)} />
    {:else if look.view === "preview"}
      <section>
        <h3 class="label">Preview</h3>
        {#if !shown?.errors.length}
        <div class="grid">
          <span class="name">Animation</span>
          <select value={anim} onchange={(e) => (look.anim = (e.currentTarget as HTMLSelectElement).value)}>
            {#each anims as a (a)}<option value={a}>{a}</option>{/each}
          </select>
          <span class="name">Quality</span>
          <select bind:value={look.tier}>
            {#each shown?.tiers ?? Object.keys(TIERS) as t (t)}<option value={t}>{TIERS[t] ?? t}</option>{/each}
          </select>
          <span class="name">Clock (s a stroke)</span>
          <input type="number" min="0.2" max="5" step="0.1" value={look.period} onchange={setPeriod} />
          <span class="name">Speed {look.speed}%</span>
          <input type="range" min="50" max="200" step="10" value={look.speed} aria-label="Speed"
                 oninput={(e) => setSpeed(num(e))} />
          <span class="name">Force {look.force}%</span>
          <input type="range" min="0" max="150" step="10" bind:value={look.force} aria-label="Force" />
          <span class="name">Bones</span>
          <input type="checkbox" class="check" bind:checked={look.bones} />
        </div>
        {/if}
        <p class="muted">The rig as the kit would play it after a save: its own shader and maths, at the quality the
          game draws. Choose Move, Add bone or Circle to edit again.</p>
      </section>
    {:else if tool === "paint"}
      <section>
        <h3 class="label">Paint</h3>
        <div class="grid">
          <span class="name">Bone</span>
          <select value={selected ?? ""} onchange={(e) => (selected = (e.currentTarget as HTMLSelectElement).value || null)}>
            <option value="">Choose a bone</option>
            {#each model.bones as b (b.name)}<option value={b.name}>{b.name}</option>{/each}
          </select>
          <span class="name">Brush</span>
          <span><button class="small" class:on={!erasing} onclick={() => (erasing = false)}>Paint</button>
            <button class="small" class:on={erasing} onclick={() => (erasing = true)}>Erase</button></span>
          <span class="name">Size {brushSize} px</span>
          <input type="range" min="10" max="300" step="5" bind:value={brushSize} aria-label="Brush size" />
          <span class="name" title="Soft fades from the brush's middle; hard keeps full strength almost to its rim, for an edge that bends cleanly">Hardness {hardness}</span>
          <input type="range" min="0" max="100" step="5" bind:value={hardness} aria-label="Brush hardness" />
        </div>
        {#if selected}
          <CutPanel {api} {model} bone={selected} {folder} url={cutUrl} picture={cutOn ?? ""} choices={cutChoices}
                    onpick={(p) => (cutPick = p)} onchange={(m) => setModel(m)} {push}
                    onentry={(at, p, b, e) => { if (at === folder && model) setModel(setCutEntry(model, p, b, e)); }} />
        {/if}
        <PiecesPanel {api} {model} {folder} picture={cutOn ?? ""} draws={scene?.draws ?? []} onchange={(m) => setModel(m)} {push} />
        <p class="muted">Paint where the bone moves the picture, erase where it shouldn't. Each stroke goes into the
          rig's mesh when you save, which the game bends the picture by at every quality (an older kit draws the
          bone's soft dabs instead). Paint an edge hard to have it bend cleanly. The first stroke turns its reach circle into paint,
          so the eraser can take any of it away. What moves shows who moves what.</p>
      </section>
    {:else if tool === "mask"}
      <MaskPanel {api} {model} {folder} {game} {picture} draw={maskDraw} ondraw={(d) => (maskDraw = d)}
                 onchange={(m) => setModel(m, "mask")} onoverlay={showMask} {push} />
    {:else}
      <section>
        <h3 class="label">Bones</h3>
        <ul class="tree">
          {#each model.bones as b, i (b.name)}
            <li><button class:on={b.name === selected} style="padding-left:{8 + depth(b.name) * 14}px"
                        onclick={() => (selected = b.name)}><span class="swatch" style="background: {boneColour(i)}"></span>{b.name}</button></li>
          {/each}
        </ul>
      </section>
      {#if sel}
        <section>
          <h3 class="label">{sel.name}</h3>
          <div class="grid">
            <span class="name">Name</span>
            {#if savedNames.includes(sel.name)}<span title="Its name is in the rig's files: scene.json and scripts may name it">{sel.name}</span>{:else}
              <input bind:this={nameInput} value={sel.name} onchange={(e) => { const to = (e.currentTarget as HTMLInputElement).value.trim(); const from = sel.name;
                                                        change(() => renameBone(model!, from, to, savedNames)); if (model!.bones.some((b) => b.name === to)) selected = to; }} />
            {/if}
            <span class="name">Parent</span>
            {#if sel.parent === null}<span>(holds the rest)</span>{:else}
              <select value={sel.parent} onchange={(e) => change(() => setParent(model!, sel.name, (e.currentTarget as HTMLSelectElement).value))}>
                {#each model.bones.filter((b) => !below(sel.name).has(b.name)) as b (b.name)}<option value={b.name}>{b.name}</option>{/each}
              </select>
            {/if}
            <span class="name">Pivot x, y</span>
            <div class="pair">
              <input type="number" value={sel.px} onchange={(e) => change(() => moveBone(model!, sel.name, num(e), sel.py))} />
              <input type="number" value={sel.py} onchange={(e) => change(() => moveBone(model!, sel.name, sel.px, num(e)))} />
            </div>
            {#if sel.used.length}<span class="name">Used by</span><span class="muted">{sel.used.join(", ")}</span>{/if}
          </div>
          {#if sel.parent !== null}
            <button class="small" onclick={() => { change(() => removeBone(model!, sel.name)); selected = null; }}>Remove the bone</button>
          {/if}
        </section>
        <section>
          <h3 class="label">Its reach circle</h3>
          {#if circle}
            <div class="grid">
              <span class="name">Centre x, y</span>
              <div class="pair">
                <input type="number" value={circle.x} onchange={(e) => change(() => setCircle(model!, sel.name, { ...circle, x: num(e) }))} />
                <input type="number" value={circle.y} onchange={(e) => change(() => setCircle(model!, sel.name, { ...circle, y: num(e) }))} />
              </div>
              <span class="name">Radius</span>
              <input type="number" value={circle.r} onchange={(e) => change(() => setCircle(model!, sel.name, { ...circle, r: num(e) }))} />
              <span class="name">Strength</span>
              <input type="number" value={circle.s ?? ""} placeholder="1"
                     onchange={(e) => change(() => setCircle(model!, sel.name, { ...circle, s: (e.currentTarget as HTMLInputElement).value === "" ? null : num(e) }))} />
            </div>
            <button class="small" onclick={() => change(() => removeCircle(model!, sel.name))}>Remove the circle</button>
          {:else}
            <button class="small" onclick={() => change(() => setCircle(model!, sel.name, { x: sel.px, y: sel.py, r: 100, s: null }))}>Add a reach circle</button>
          {/if}
        </section>
      {/if}
      <section>
        <h3 class="label">The rig</h3>
        <div class="grid">
          <span class="name">Floor (the first bone's least pull)</span>
          <input type="number" step="0.01" value={model.root_floor ?? ""} placeholder="0.02"
                 onchange={(e) => { const input = e.currentTarget as HTMLInputElement;
                                    putBack(input, String(model!.root_floor ?? ""), change(() => setFloor(model!, input.value))); }} />
          {#each SIDES as side (side)}
            <span class="name">Pinned {side} (px)</span>
            <input type="number" min="0" value={model.pin[side] ?? ""} placeholder="0"
                   onchange={(e) => { const input = e.currentTarget as HTMLInputElement;
                                      putBack(input, String(model!.pin[side] ?? ""), change(() => setPin(model!, side, input.value))); }} />
          {/each}
        </div>
      </section>
      <section>
        <h3 class="label">Its picture</h3>
        <p class="muted">{picture ? ("game" in picture ? `the game's ${picture.game}` : `the rig folder's ${picture.file}`) : "none yet"}</p>
        {#if choosing}
          <GamePictureField bind:value={typed} names={offered} load={loadPic} />
          <div class="row">
            <button class="small" disabled={!typed.trim()} onclick={() => usePicture({ game: typed.trim() })}>Use the game's</button>
            <button class="small" onclick={pickFile}>A file in the rig folder…</button>
          </div>
        {:else}
          <button class="small" onclick={async () => { await loadNames(); typed = ""; choosing = true; }}>Choose…</button>
        {/if}
      </section>
      {#if warnings.length}
        <section>
          <h3 class="label">Check the rig</h3>
          <button class="small" title="Every fix below in one go (one undo step)" onclick={fixEverything}>Fix all</button>
          <ul class="warnings">
            {#each warnings as w, i (i)}
              <li>{w.text}
                {#if w.fix}
                  {@const what = w.fix}
                  <button class="small" onclick={() => fix({ fix: what, bones: w.bones })}>{what === "make_room" ? "Make room" : what === "fade" ? "Fade it" : "Place it again"}</button>
                {/if}</li>
            {/each}
          </ul>
        </section>
      {/if}
      {#if errors.length}
        <section>
          <h3 class="label">The kit says</h3>
          <ul class="errors">{#each errors as e, i (i)}<li>{e}</li>{/each}</ul>
        </section>
      {/if}
      {#if importNotes.length}
        <section>
          <h3 class="label">Imported</h3>
          <ul class="notes">{#each importNotes as n, i (i)}<li>{n}</li>{/each}</ul>
        </section>
      {/if}
    {/if}
    </aside>
  </div>
{:else if !making}
  <p class="muted">Open a rig's folder (SC Motion's are in its rigs folder), or make a new one on one of the game's
    pictures. The rig keeps only the picture's path: the picture is read from the game each time.</p>
{/if}

<style>
  .head {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    margin: 0 0 var(--space-3);
  }
  h1 {
    margin: 0 var(--space-2) 0 0;
    font-size: 20px;
    font-weight: 600;
  }
  .path {
    color: var(--muted);
    font-family: var(--font-mono);
    font-size: var(--size-small);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .gap {
    flex: 1;
  }
  .head button {
    white-space: nowrap;
  }
  .tools {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    margin-bottom: var(--space-3);
  }
  .tools button {
    white-space: nowrap;
    flex-shrink: 0;
  }
  .tools button.icon, .head button.icon, .transport button.icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    padding: 6px;
    min-width: 34px;
  }
  .tools button.on {
    border-color: var(--accent);
    color: var(--accent);
  }
  .locked, .note {
    color: var(--warn);
    font-size: var(--size-small);
    flex: 1;
    min-width: 0;
  }
  .sep {
    width: 1px;
    align-self: stretch;
    background: var(--border);
    margin: 0 var(--space-1);
  }
  .left {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    min-width: 0;
  }
  .refused {
    margin: var(--space-4);
    color: var(--error);
  }
  .loading {
    margin: var(--space-4);
    color: var(--muted);
  }
  .under {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    background: var(--surface);
    border-radius: var(--radius-big);
    padding: var(--space-2) var(--space-3);
  }
  .transport {
    display: flex;
    align-items: center;
    gap: var(--space-3);
    background: var(--surface);
    border-radius: var(--radius-big);
    padding: var(--space-2) var(--space-3);
  }
  .play {
    min-width: 72px;
  }
  .bar {
    position: relative;
    flex: 1;
    padding-top: 18px;
  }
  .bar input {
    width: 100%;
    margin: 0;
  }
  .deep {
    position: absolute;
    top: 0;
    transform: translateX(-50%);
    padding: 0 6px;
    font-size: 11px;
    line-height: 16px;
    font-weight: 500;
    border-radius: 4px;
    border: 1px solid var(--accent);
    color: var(--accent);
    background: var(--panel);
  }
  .time {
    color: var(--muted);
    font-family: var(--font-mono);
    font-size: var(--size-small);
    white-space: nowrap;
  }
  .check {
    justify-self: start;
  }
  .work {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 270px;
    gap: var(--space-3);
  }
  .canvas {
    background: var(--surface);
    border-radius: var(--radius-big);
    box-shadow: 0 1px 2px var(--shadow);
    padding: var(--space-2);
    height: 600px;
  }
  .side {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
    max-height: 600px;
    overflow-y: auto;
  }
  .side section {
    background: var(--surface);
    border-radius: var(--radius-big);
    padding: var(--space-3);
  }
  .side h3 {
    margin: 0 0 var(--space-2);
  }
  .tree {
    list-style: none;
    margin: 0;
    padding: 0;
    max-height: 180px;
    overflow-y: auto;
  }
  .tree button {
    width: 100%;
    text-align: left;
    border: none;
    background: transparent;
    padding: 3px 8px;
    font-weight: 400;
  }
  .tree button.on {
    background: color-mix(in srgb, var(--accent) 18%, transparent);
  }
  .grid, .form {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr);
    gap: var(--space-2);
    align-items: center;
    margin-bottom: var(--space-2);
  }
  .form {
    grid-template-columns: 150px minmax(0, 1fr);
  }
  .grid input, .grid select {
    width: 100%;
    min-width: 0;
  }
  .pair, .row {
    display: flex;
    gap: var(--space-2);
  }
  .pair input, .row input {
    flex: 1;
    min-width: 0;
  }
  .name, .muted {
    color: var(--muted);
    font-size: var(--size-small);
  }
  .small {
    font-size: var(--size-small);
    margin-top: var(--space-1);
  }
  .notes {
    margin: 0;
    padding-left: var(--space-4);
    color: var(--warn);
    font-size: var(--size-small);
  }
  .errors {
    margin: 0;
    padding-left: var(--space-4);
    color: var(--error);
    font-size: var(--size-small);
  }
  .actions {
    display: flex;
    justify-content: flex-end;
    gap: var(--space-2);
  }
  .swatch {
    display: inline-block;
    width: 10px;
    height: 10px;
    border-radius: 50%;
    margin-right: 6px;
    vertical-align: middle;
  }
  .tools .zoom {
    color: var(--muted);
    font-size: 12px;
    min-width: 44px;
  }
  .warnings {
    margin: 0;
    padding-left: 18px;
    color: var(--warn);
  }
  .warnings li {
    margin-bottom: 6px;
  }
  .warnings button {
    margin-left: 6px;
  }
</style>
