<script lang="ts">
  import { invoke } from "@tauri-apps/api/core";
  import { listen } from "@tauri-apps/api/event";
  import { ask, open } from "@tauri-apps/plugin-dialog";
  import { progressView, toolState, type Progress } from "./lib/actions";
  import { makeApi, toBytes, type Converted, type Edited, type Profile, type Template, type TranslateStatus } from "./lib/api";
  import type { Edit } from "./lib/preview";
  import ConvertSection from "./sections/ConvertSection.svelte";
  import PicturesSection from "./sections/PicturesSection.svelte";
  import RigSection from "./sections/RigSection.svelte";
  import { History, textBoxOwnsUndo } from "./lib/history";
  import { rigDirty } from "./lib/rigstate";
  import TranslateSection from "./sections/TranslateSection.svelte";
  import { counts as countParts } from "./lib/counts";
  import { getCurrentWindow } from "@tauri-apps/api/window";
  import { guarded, mayClose } from "./lib/flow";
  import Form from "./lib/Form.svelte";
  import Inspector from "./lib/Inspector.svelte";
  import { runForm, type Row, type Rows, type Spec, type Values } from "./lib/lists";
  import { SECTIONS } from "./lib/sections";
  import Sidebar from "./lib/Sidebar.svelte";
  import { createState, type Project } from "./lib/state";
  import Toasts from "./lib/Toasts.svelte";
  import Toolbar from "./lib/Toolbar.svelte";
  import { liveText, type LiveEvent, type LiveState } from "./lib/live";
  import JsonSection from "./sections/JsonSection.svelte";
  import Later from "./sections/Later.svelte";
  import ListSection from "./sections/ListSection.svelte";
  import ModSection from "./sections/ModSection.svelte";

  const studio = createState();
  const api = makeApi(invoke, studio.push);
  const { section, theme, messages, project, dirty, recent } = studio;

  const LANGS = ["en", "ru", "de", "fr", "es", "zh-Hans"];        // the game's, in the Mod Maker's order
  const LIST_PARTS = ["settings", "rules", "statuses", "skills", "numbers", "texts"] as const;
  type ListPart = (typeof LIST_PARTS)[number];
  const INDEX_KEY = "scmk.studio.index";

  let templates = $state<Template[]>([]);
  let games = $state<Profile[]>([]);
  let game = $state("");                                          // the game chosen in the toolbar (a profile id)
  let rows = $state<Rows | null>(null);
  let lang = $state("en");
  let jsonText = $state("");
  let index = $state<Record<string, unknown> | null>(null);
  let indexInfo = $state("");
  let asking = $state<{ spec: Spec; values: Values; problem: string; resolve: (v: Values | null) => void; n: number;
                        kind: string } | null>(null);
  let asked = 0;
  let tStatus = $state<TranslateStatus | null>(null);
  let tBusy = $state(false);
  let tBar = $state({ value: 0, max: 1 });
  let tLine = $state("");
  const gameNames = new Map<string, string[]>();                 // the game's picture names, per game

  // ---- undo and redo (1.2.1): of the mod (its settings, lists, forms, fields); the Rigs page has the rig's -----
  type Snap = { info: Record<string, unknown>; data: Record<string, unknown> };
  const modHistory = new History<Snap>();
  let savedSnap = "";                                            // the mod as opened or last saved (JSON)
  let modCan = $state({ undo: false, redo: false });
  let rigCan = $state({ undo: false, redo: false });
  let rigView = $state<ReturnType<typeof RigSection> | undefined>();

  function snapOf(p: Project): Snap {
    return { info: p.info, data: p.data };
  }

  function noteMod() {
    modCan = { undo: modHistory.canUndo, redo: modHistory.canRedo };
  }

  // the mod is as on disk now (opened, saved, written by Try it or a translation)
  function onDisk(p: Project, fresh: boolean) {
    if (fresh) modHistory.clear();
    savedSnap = JSON.stringify(snapOf(p));
    noteMod();
  }

  async function stepMod(back: boolean) {
    const p = $project;
    if (!p) return;
    const s = back ? modHistory.undo(snapOf(p)) : modHistory.redo(snapOf(p));
    noteMod();
    if (!s) return;
    project.set({ ...p, info: s.info, data: s.data });
    dirty.set(JSON.stringify(s) !== savedSnap);
    const c = await api.modCheck(s.info, s.data);                // its mistakes, as they are now
    if (c && $project && $project.data === s.data) project.set({ ...$project, errors: c.errors });
    refreshRows();
  }

  function undo() {
    if (current.id === "rigs") rigView?.undo();
    else stepMod(true);
  }

  function redo() {
    if (current.id === "rigs") rigView?.redo();
    else stepMod(false);
  }

  // Ctrl+Z, Ctrl+Y and Ctrl+Shift+Z; in a text box they stay the box's own (its typing)
  function keys(e: KeyboardEvent) {
    if (!(e.ctrlKey || e.metaKey) || e.altKey || asking) return;
    const k = e.key.toLowerCase();
    const back = k === "z" && !e.shiftKey;
    if (!back && k !== "y" && !(k === "z" && e.shiftKey)) return;
    const t = e.target as HTMLElement | null;
    if (textBoxOwnsUndo(t)) return;                   // its own typing: the box's undo
    e.preventDefault();
    if (back) undo();
    else redo();
  }

  // the live link (1.1): the game Try it started, linked; what the core's watch says about it
  let liveState = $state<LiveState>("not linked");
  let liveLine = $state("");
  let liveDir = $state<string | null>(null);                    // the linked mod's folder
  let toldLinked = false;
  listen<LiveEvent>("studio://live", (e) => {
    const v = liveText(e.payload, toldLinked);
    liveState = v.state;
    liveLine = v.line;
    if (v.state === "linked" && !toldLinked) {
      toldLinked = true;
      studio.push("ok", "Linked to the game: what you save now shows in it");
    }
    if (v.state === "not linked") {
      liveDir = null;
      toldLinked = false;
    }
  });

  // a long job's progress lines (model downloads, translation) move the Translate bar
  listen<Progress>("studio://progress", (e) => {
    const v = progressView(e.payload, Object.fromEntries(Object.entries(tStatus?.langs ?? {}).map(([k, x]) => [k, x.name])));
    tBar = { value: v.value, max: v.max };
    if (v.text) tLine = v.text;
  });

  // the look: light or dark, the PC's when "system"
  const darkQuery = window.matchMedia("(prefers-color-scheme: dark)");
  let pcDark = $state(darkQuery.matches);
  darkQuery.addEventListener("change", (e) => (pcDark = e.matches));
  $effect(() => {
    document.documentElement.dataset.theme = $theme === "system" ? (pcDark ? "dark" : "light") : $theme;
  });

  $effect(() => {
    api.projectState().then((p) => {                              // the mod the core already has open (after a reload)
      if (p) {
        project.set(p);
        dirty.set(p.dirty);
        onDisk(p, true);
        refreshRows();
      }
    });
    api.templates().then((t) => t && (templates = t));
    api.profilesList().then((g) => g && (games = g));
    api.studioInfo().then((i) => {
      if (i?.sidecar_error) studio.push("error", i.sidecar_error);
      else if (i) studio.push("info", `SC Mod Studio ${i.version}, SC Mod Kit ${i.kit}`);
    });
    const saved = localStorage.getItem(INDEX_KEY);
    if (saved) useIndex(saved, false);
  });

  // closing the window with unsaved changes asks first
  getCurrentWindow().onCloseRequested(async (event) => {
    if (!(await mayClose($dirty || $rigDirty, askUser))) event.preventDefault();
  });

  const current = $derived(SECTIONS.find((s) => s.id === $section) ?? SECTIONS[0]);
  const partCounts = $derived($project ? countParts($project.data) : null);
  const listPart = $derived((LIST_PARTS as readonly string[]).includes(current.id) ? (current.id as ListPart) : null);
  const tools = $derived(toolState({ hasMod: !!$project, errors: $project?.errors ?? [], game }));
  const gameProfile = $derived(games.find((g) => g.id === game) ?? null);
  const edits = $derived((($project?.data.pictures as Record<string, unknown> | undefined)?.edit ?? {}) as Record<string, Edit>);

  function askUser(q: string) {
    return ask(q, { title: "SC Mod Studio", kind: "warning" });
  }

  // ---- the mod ------------------------------------------------------------------------------------------------
  function opened(p: Project, verb: string) {
    if (liveDir && liveDir !== p.folder) {                         // another mod: the core ended the link
      liveDir = null;
      liveState = "not linked";
      liveLine = "";
      toldLinked = false;
    }
    project.set(p);
    dirty.set(false);
    onDisk(p, true);
    studio.addRecent(p.folder);
    studio.push(p.errors.length ? "error" : "ok",
      p.errors.length ? `${verb} ${p.id}: ${p.errors.length} mistake(s)` : `${verb} ${p.id}`);
    refreshRows();
  }

  async function openFolder(folder: string) {
    await guarded($dirty, askUser, async () => {
      const p = await api.modOpen(folder);
      if (p) opened(p, "Opened");
    });
  }

  async function openPicked() {
    const f = await open({ directory: true, title: "A mod's folder (it has mod.json or scmk.json)" });
    if (typeof f === "string") await openFolder(f);
  }

  async function make(template: string, modId: string, name: string, author: string, out: string) {
    await guarded($dirty, askUser, async () => {
      const p = await api.modNew(template, modId, name, author, out);
      if (p) opened(p, "Made");
    });
  }

  function edit(part: "info" | "data", key: string, value: string) {
    if (!$project) return;
    const old = $project[part][key];
    modHistory.record(snapOf($project), part + "." + key);   // typing in one field: one step
    // the page title keeps its other languages while its English is changed (the Mod Maker does the same)
    const v = part === "data" && key === "title" && old && typeof old === "object" ? { ...old, en: value } : value;
    project.set({ ...$project, [part]: { ...$project[part], [key]: v } });
    dirty.set(true);
    noteMod();
  }

  async function save() {
    if (!$project) return;
    const p = await api.modSave($project.info, $project.data);
    if (p) {
      project.set(p);
      dirty.set(false);
      onDisk(p, false);
      if (p.errors.length) studio.push("error", `Saved ${p.id}. It has ${p.errors.length} mistake(s): the game keeps it off until they are fixed`);
      else studio.push("ok", `Saved ${p.id}`);
    }
  }

  async function check() {
    if (!$project) return;
    const p = await api.modCheck($project.info, $project.data);
    if (p) {
      project.set({ ...p, dirty: $dirty });
      studio.push(p.errors.length ? "error" : "ok", p.errors.length ? `${p.errors.length} mistake(s)` : "No mistakes");
    }
  }

  async function addGame() {
    const f = await open({ directory: true, title: "The game's folder (it has game\\ and renpy\\)" });
    if (typeof f !== "string") return;
    const g = await api.profileAdd(f);
    if (g) {
      games = [...games.filter((x) => x.folder !== g.folder), g];
      game = g.id;
      studio.push("ok", `Added ${g.name}: the Studio never changes its files (Try it copies your mod into its mods folder)`);
    }
  }

  // ---- the lists and the forms -------------------------------------------------------------------------------
  async function refreshRows() {
    const p = $project;
    if (!p) {
      rows = null;
      return;
    }
    const r = await api.modRows(p.info, p.data, lang);
    if (r && $project === p) {
      project.set({ ...p, data: r.data });
      rows = r.rows;
    }
    if ($section === "scmk-json") refreshJson();
  }

  async function refreshJson() {
    if (!$project) return;
    const r = await api.jsonText($project.info, $project.data);
    if (r) jsonText = r.text;
  }

  function edited(r: Edited) {
    if (!$project) return;
    if (r.changed !== false && r.moved !== false) {
      modHistory.record(snapOf($project));
      noteMod();
    }
    project.set({ ...$project, data: r.data, errors: r.errors });
    rows = r.rows;
    if (r.changed !== false && r.moved !== false) dirty.set(true);
    if (r.note) studio.push("info", r.note);
    if ($section === "scmk-json") refreshJson();
  }

  function show(id: string) {
    section.set(id);
    if ($project) refreshRows();
    if (id === "translate") api.translateStatus().then((s) => s && (tStatus = s));
  }

  function askForm(spec: Spec, values: Values, problem: string, kind = ""): Promise<Values | null> {
    return new Promise((resolve) => (asking = { spec, values, problem, resolve, n: ++asked, kind }));
  }

  function answer(v: Values | null) {
    const a = asking;
    asking = null;
    a?.resolve(v);
  }

  async function openForm(kind: string, at: unknown = null) {
    const p = $project;
    if (!p) {
      studio.push("error", "Open a mod first, or make a new one.");
      return;
    }
    const spec = await api.formSpec(p.info, p.data, kind, at, lang, index);
    if (!spec) return;
    if ((kind === "link" || kind === "edit") && game) {
      // the game's picture names to choose from, read from the chosen game (the Mod Maker only had the index's)
      if (!gameNames.has(game)) gameNames.set(game, (await api.gamePictures(game)) ?? []);
      for (const f of spec.fields) {
        if (f.key !== "game") continue;
        const have = Array.isArray(f.choices) ? (f.choices as string[]) : [];
        f.choices = [...new Set([...have, ...gameNames.get(game)!])].sort();
        f.kind = "combo";
      }
    }
    await runForm(spec, (s, v, problem) => askForm(s, v, problem, kind), async (values) => {
      const cur = $project!;
      const r = await api.formApply(cur.info, cur.data, kind, at, lang, index, values);
      if (!r.ok) return r.error;
      edited(r.value);
      return null;
    });
  }

  function editRow(part: string, row: Row) {
    if (row.form === null) {
      studio.push("error", part === "settings" ? "This setting isn't one the forms know: change it on the scmk.json tab."
        : "This one isn't { ... }: change it on the scmk.json tab.");
      return;
    }
    openForm(row.form, row.at);
  }

  async function removeRow(part: string, row: Row) {
    if (!$project) return;
    const at = part === "pictures" ? [row.form, row.at] : row.at;
    const r = await api.listRemove($project.info, $project.data, part, at, lang);
    if (r) edited(r);
  }

  async function moveRow(part: string, row: Row, by: number): Promise<boolean> {
    if (!$project) return false;
    const r = await api.listMove($project.info, $project.data, part, row.at as number, by, lang);
    if (!r) return false;
    edited(r);
    return r.moved !== false;
  }

  async function pickPicture(): Promise<string | null> {
    const f = await open({ title: "A picture you made", filters: [{ name: "Pictures", extensions: ["png", "webp", "jpg", "jpeg"] }] });
    if (typeof f !== "string") return null;
    const r = await api.pictureTake(f);
    if (!r.ok) {
      studio.push("error", r.error);
      return null;
    }
    return r.value.name;
  }

  async function useJson(text: string) {
    if (!$project) return;
    const r = await api.jsonUse($project.info, $project.data, text, lang);
    if (r) {
      edited(r);
      studio.push(r.errors.length ? "error" : "ok", r.errors.length ? `Text used. ${r.errors.length} mistake(s)` : "Text used.");
    }
  }

  // ---- pictures ----------------------------------------------------------------------------------------------------
  async function setPictures(on: boolean, sw: string) {
    if (!$project) return;
    const r = await api.formApply($project.info, $project.data, "pictures", null, lang, index, { on, switch: sw });
    if (r.ok) edited(r.value);
    else studio.push("error", r.error);
  }

  function blobUrl(bytes: ArrayBuffer | number[], name: string): string {
    const ext = name.split(".").pop()?.toLowerCase();
    const type = ext === "webp" ? "image/webp" : ext === "png" ? "image/png" : "image/jpeg";
    return URL.createObjectURL(new Blob([toBytes(bytes) as BlobPart], { type }));
  }

  async function loadGame(name: string): Promise<string | null> {
    if (!game) return null;
    const r = await api.gamePicture(game, name);
    return r.ok ? blobUrl(r.value, name) : null;
  }

  // the Browse window's pictures (1.2.1): the chosen game's, by reference, its names read once per game
  async function gamePictureNames(): Promise<string[]> {
    if (!game) return [];
    if (!gameNames.has(game)) gameNames.set(game, (await api.gamePictures(game)) ?? []);
    return gameNames.get(game)!;
  }

  async function loadMine(name: string): Promise<string | null> {
    const r = await api.modPicture(name);
    return r.ok ? blobUrl(r.value, name) : null;
  }

  // ---- Try it in the game, Make the zip -------------------------------------------------------------------------
  async function tryIt() {
    const p = $project;
    if (!p || !gameProfile) return;
    const running = liveState !== "not linked" && liveDir === p.folder;
    if (!running && !(await ask(`Copy ${p.id} into\n${gameProfile.folder}\\mods,\nswitch it on and start the game?\n\n` +
                                "The game stays linked: what you save then shows in it.",
                                { title: "Try it in the game", kind: "info" }))) return;
    const r = await api.modTry(p.info, p.data, game);
    if (!r) {
      refreshRows();
      return;
    }
    project.set(r.project);
    dirty.set(false);
    onDisk(r.project, false);
    liveDir = r.project.folder;
    if (r.said.includes("applied to the running game")) {
      studio.push("ok", "Saved: the game running on the link gets it.");
      return;
    }
    if (r.said.includes("the game is starting: it gets what you saved")) {
      studio.push("ok", "Saved: the game is still starting, and gets it once it has started.");
      return;
    }
    if (liveState === "not linked") {
      const v = liveText({ state: "waiting" }, false);              // not linked yet: what the link needs
      liveState = v.state;
      liveLine = v.line;
    }
    studio.push("ok", `Done: ${r.said.join("; ") || "it was already there"}. The game starts. Your mod's page: Modifications > your mod > Options.`);
  }

  async function makeZip() {
    if (!$project) return;
    const p = await api.modSave($project.info, $project.data);          // the zip is made from the files: saved first
    if (!p) return;
    project.set(p);
    dirty.set(false);
    onDisk(p, false);
    if (p.errors.length) {
      studio.push("error", `Saved ${p.id}, but it has ${p.errors.length} mistake(s): fix them first, then make the zip`);
      return;
    }
    const out = await open({ directory: true, title: "Where to put the zip" });
    if (typeof out !== "string") return;
    const r = await api.modZip(out);
    if (r) studio.push("ok", `Made ${r.path}. Players unzip it into the game's mods folder. Credit the game's creator when you share it.`);
  }

  // ---- Translate, Convert ----------------------------------------------------------------------------------------
  async function downloadModels(langs: string[]) {
    if (!tStatus) return;
    const names = langs.map((l) => tStatus!.langs[l].name).join(", ");
    const mb = langs.reduce((n, l) => n + tStatus!.langs[l].mb, 0);
    if (!(await ask(`Download the free Argos Translate models for ${names} (${mb} MB in all) from argos-net.com into\n${tStatus.models}?\n\nOnce is enough: every later translation runs on this PC.`,
                    { title: "Download the models", kind: "info" }))) return;
    tBusy = true;
    tBar = { value: 0, max: 1 };
    const r = await api.translateDownload(langs);
    tBusy = false;
    tLine = r.ok ? "The models are ready." : r.error;
    const s = await api.translateStatus();
    if (s) tStatus = s;
  }

  async function translate(langs: string[], useGame: boolean, force: boolean) {
    if (!$project) return;
    tBusy = true;
    tBar = { value: 0, max: langs.length };
    const r = await api.translateRun($project.info, $project.data, langs, useGame ? game : null, force);
    tBusy = false;
    if (!r.ok) {
      tLine = r.error.startsWith("It stopped") ? r.error : `It stopped: ${r.error}`;
      const p = await api.projectState();            // opened again: the languages written before the stop
      if (p) {
        project.set(p);
        dirty.set(false);
        onDisk(p, true);
        refreshRows();
      }
      return;
    }
    tBar = { value: tBar.max, max: tBar.max };
    project.set(r.value.project);                                  // scmk.json may have new languages
    dirty.set(false);
    onDisk(r.value.project, true);                                 // written outside the undo
    refreshRows();
    const names = r.value.written;
    tLine = names.length ? `Done. Written: ${names.join(", ")}` : "Nothing to do: every language already has its texts.";
    studio.push("info", `Machine translation done: ${names.join(", ") || "nothing new"}. Read it, or ask a player who knows the language to correct it.`);
  }

  async function convert(src: string, out: string, modId: string, write: boolean, skip: string[]) {
    const r = await api.convertRun(src, out, modId, write, skip);
    if (r.ok && r.value.said) studio.push("ok", r.value.said);
    return r as { ok: true; value: Converted } | { ok: false; error: string };
  }

  // Try it on a converted copy: into the chosen game's mods folder, the original switched off there (never deleted)
  async function tryCopy(copy: string, original: string, originalName: string): Promise<string | null> {
    if (!gameProfile) return null;
    if (!(await ask(`Copy the converted ${copy.split(/[\\/]/).pop()} into\n${gameProfile.folder}\\mods,\n` +
                    `switch it on, and start the game?\n\nThe old mod (${originalName}, or a mod there with the same ` +
                    `name or id) is switched off there, never deleted. If the game already has your original under ` +
                    `the copy's folder name, nothing is changed and you're told. ` +
                    `An earlier converted copy there is replaced: make your edits in the copy you made, not in the game.`,
                    { title: "Try it in the game", kind: "info" }))) return null;
    const r = await api.convertTry(copy, original, game);
    if (!r.ok) {
      studio.push("error", r.error);
      return null;
    }
    const line = `Done: ${r.value.said.join("; ")}. The game starts: open Modifications > your mod > Options, and the kit's Keys page.`;
    studio.push("ok", line);
    return line;
  }

  async function openDoc(rel: string) {
    const r = await api.openDoc(rel);
    if (!r.ok) studio.push("error", r.error);
  }

  // ---- the game index (the names of the game's numbers and pictures) ---------------------------------------------
  async function useIndex(path: string, say: boolean) {
    const r = await api.indexLoad(path);
    if (!r.ok) {
      if (say) studio.push("error", r.error);
      return;
    }
    index = r.value;
    localStorage.setItem(INDEX_KEY, path);
    const objects = (index.objects ?? {}) as Record<string, unknown[]>;
    const st = (objects.Status ?? []).map((o) => (o as unknown[])[1]).filter((k) => k).map(String).sort();
    const numbers = Object.keys((index.numbers ?? {}) as object).length;
    indexInfo = `game ${index.game ?? "?"}: ${numbers} numbers, ${st.length} statuses`;
    if (say) studio.push("info", "Game index loaded. Numbers now offers the game's names. Status keys: " + st.slice(0, 60).join(", "));
  }

  async function loadIndex() {
    const f = await open({ title: "game_index.json (made by tools/scmk_game_index.py)",
                           filters: [{ name: "game index", extensions: ["json"] }] });
    if (typeof f === "string") await useIndex(f, true);
  }
</script>

<div class="app" class:wide={current.id === "rigs"}>
  <Toolbar dirty={$dirty} hasMod={!!$project} {games} bind:game tryWhy={tools.tryWhy} zipWhy={tools.zipWhy} {liveState} {liveLine}
           onnew={() => show("mod")} onopen={openPicked} onsave={save} oncheck={check} onaddgame={addGame}
           ontry={tryIt} onzip={makeZip} onundo={undo} onredo={redo}
           canUndo={current.id === "rigs" ? rigCan.undo : modCan.undo}
           canRedo={current.id === "rigs" ? rigCan.redo : modCan.redo}
           undoWhat={current.id === "rigs" ? "the rig" : "the mod"} />
  <Sidebar current={$section} theme={$theme} counts={partCounts} onselect={show} ontheme={studio.setTheme} />
  <main>
    <div class="crumbs">
      <span>{current.label}</span>
      {#if $project}
        <span class="sep">/</span><span class="mod">{$project.id}</span>
        {#if $dirty}<span class="dirty">not saved</span>{/if}
      {/if}
    </div>
    <div class="content">
      {#if current.id === "mod"}
        <ModSection {templates} recent={$recent} onmake={make} onopenfolder={openFolder} onopen={openPicked} />
      {:else if listPart}
        <ListSection part={listPart} {rows} {lang} langs={LANGS} {indexInfo}
                     onlang={(l) => { lang = l; refreshRows(); }} onadd={(k) => openForm(k)} onedit={editRow}
                     onremove={removeRow} onmove={moveRow} onindex={loadIndex} />
      {:else if current.id === "scmk-json"}
        <JsonSection text={jsonText} hasMod={!!$project} onuse={useJson} oncheck={check} />
      {:else if current.id === "pictures"}
        <PicturesSection {rows} folder={$project?.folder ?? ""} {edits} hasGame={!!game} onpictures={setPictures}
                         onadd={(k) => openForm(k)} onedit={(r) => editRow("pictures", r)}
                         onremove={(r) => removeRow("pictures", r)} {loadGame} {loadMine} />
      {:else if current.id === "translate"}
        <TranslateSection status={tStatus} hasMod={!!$project} gameName={gameProfile?.name ?? null} busy={tBusy}
                          bar={tBar} line={tLine} ondownload={downloadModels} ontranslate={translate} />
      {:else if current.id === "convert"}
        <ConvertSection onrun={convert} ontry={tryCopy} ondoc={openDoc} gameName={gameProfile?.name ?? null} />
      {:else if current.id === "rigs"}
        <RigSection bind:this={rigView} {api} {game} {liveDir} push={studio.push}
                    onhistory={(u, r) => (rigCan = { undo: u, redo: r })} />
      {:else}
        <Later section={current} />
      {/if}
    </div>
    <Toasts messages={$messages} ondismiss={studio.dismiss} />
  </main>
  {#if current.id !== "rigs"}
    <Inspector project={$project} counts={partCounts} onedit={edit} oncheck={check} />
  {/if}
</div>

<svelte:window onkeydown={keys} />

{#if asking}
  {#key asking.n}
    <Form spec={asking.spec} values={asking.values} problem={asking.problem} onok={(v) => answer(v)}
          oncancel={() => answer(null)} onpick={pickPicture}
          preview={asking.kind === "link" || asking.kind === "edit"
            ? { kind: asking.kind, hasGame: !!game, loadGame, loadMine } : null}
          browse={game ? { names: gamePictureNames, load: loadGame } : null} />
  {/key}
{/if}

<style>
  .app {
    display: grid;
    grid-template-columns: var(--sidebar) minmax(0, 1fr) var(--inspector);
    grid-template-rows: var(--toolbar) minmax(0, 1fr);
    grid-template-areas: "toolbar toolbar toolbar" "sidebar main inspector";
    height: 100vh;
  }
  .app.wide {
    grid-template-columns: var(--sidebar) minmax(0, 1fr) 0;   /* Rigs: the canvas takes the mod's panel too */
  }
  main {
    grid-area: main;
    position: relative;
    display: flex;
    flex-direction: column;
    min-height: 0;
  }
  .crumbs {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    padding: var(--space-3) var(--space-5) 0;
    font-size: var(--size-small);
    color: var(--muted);
  }
  .crumbs .mod {
    color: var(--text);
  }
  .crumbs .sep {
    color: var(--faint);
  }
  .dirty {
    margin-left: var(--space-2);
    padding: 1px var(--space-2);
    border-radius: 10px;
    background: color-mix(in srgb, var(--warn) 22%, transparent);
    color: var(--warn);
    font-size: 11px;
  }
  .content {
    flex: 1;
    overflow-y: auto;
    padding: var(--space-4) var(--space-5) 120px;
  }
</style>
