<script lang="ts">
  import { invoke } from "@tauri-apps/api/core";
  import { ask, open } from "@tauri-apps/plugin-dialog";
  import { makeApi, type Profile, type Template } from "./lib/api";
  import { counts as countParts } from "./lib/counts";
  import { getCurrentWindow } from "@tauri-apps/api/window";
  import { guarded, mayClose } from "./lib/flow";
  import Inspector from "./lib/Inspector.svelte";
  import { SECTIONS } from "./lib/sections";
  import Sidebar from "./lib/Sidebar.svelte";
  import { createState, type Project } from "./lib/state";
  import Toasts from "./lib/Toasts.svelte";
  import Toolbar from "./lib/Toolbar.svelte";
  import Later from "./sections/Later.svelte";
  import ModSection from "./sections/ModSection.svelte";

  const studio = createState();
  const api = makeApi(invoke, studio.push);
  const { section, theme, messages, project, dirty, recent } = studio;

  let templates = $state<Template[]>([]);
  let games = $state<Profile[]>([]);

  // the look: light or dark, the PC's when "system"
  const darkQuery = window.matchMedia("(prefers-color-scheme: dark)");
  let pcDark = $state(darkQuery.matches);
  darkQuery.addEventListener("change", (e) => (pcDark = e.matches));
  $effect(() => {
    document.documentElement.dataset.theme = $theme === "system" ? (pcDark ? "dark" : "light") : $theme;
  });

  $effect(() => {
    api.projectState().then((p) => p && project.set(p));   // the mod the core already has open (after a reload)
    api.templates().then((t) => t && (templates = t));
    api.profilesList().then((g) => g && (games = g));
    api.studioInfo().then((i) => {
      if (i?.sidecar_error) studio.push("error", i.sidecar_error);
      else if (i) studio.push("info", `SC Mod Studio ${i.version}, SC Mod Kit ${i.kit}`);
    });
  });

  // closing the window with unsaved changes asks first
  getCurrentWindow().onCloseRequested(async (event) => {
    if (!(await mayClose($dirty, askUser))) event.preventDefault();
  });

  const current = $derived(SECTIONS.find((s) => s.id === $section) ?? SECTIONS[0]);
  const partCounts = $derived($project ? countParts($project.data) : null);

  function askUser(q: string) {
    return ask(q, { title: "SC Mod Studio", kind: "warning" });
  }

  function opened(p: Project, verb: string) {
    project.set(p);
    dirty.set(false);
    studio.addRecent(p.folder);
    studio.push(p.errors.length ? "error" : "ok",
      p.errors.length ? `${verb} ${p.id}: ${p.errors.length} mistake(s)` : `${verb} ${p.id}`);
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
    project.set({ ...$project, [part]: { ...$project[part], [key]: value } });
    dirty.set(true);
  }

  async function save() {
    if (!$project) return;
    const p = await api.modSave($project.info, $project.data);
    if (p) {
      project.set(p);
      if (p.errors.length) studio.push("error", `Not saved: ${p.errors.length} mistake(s)`);
      else {
        dirty.set(false);
        studio.push("ok", `Saved ${p.id}`);
      }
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
      studio.push("ok", `Added ${g.name}: the Studio never writes in its folder`);
    }
  }
</script>

<div class="app">
  <Toolbar dirty={$dirty} hasMod={!!$project} {games} onnew={() => section.set("mod")} onopen={openPicked}
           onsave={save} oncheck={check} onaddgame={addGame} />
  <Sidebar current={$section} theme={$theme} counts={partCounts} onselect={(id) => section.set(id)}
           ontheme={studio.setTheme} />
  <main>
    <div class="crumbs">
      <span>{current.label}</span>
      {#if $project}
        <span class="sep">/</span><span class="mod">{$project.id}</span>
        {#if $dirty}<span class="dirty">not saved</span>{/if}
      {/if}
    </div>
    <div class="content">
      {#if current.comes === "now"}
        <ModSection {templates} recent={$recent} onmake={make} onopenfolder={openFolder} onopen={openPicked} />
      {:else}
        <Later section={current} />
      {/if}
    </div>
    <Toasts messages={$messages} ondismiss={studio.dismiss} />
  </main>
  <Inspector project={$project} counts={partCounts} onedit={edit} oncheck={check} />
</div>

<style>
  .app {
    display: grid;
    grid-template-columns: var(--sidebar) minmax(0, 1fr) var(--inspector);
    grid-template-rows: var(--toolbar) minmax(0, 1fr);
    grid-template-areas: "toolbar toolbar toolbar" "sidebar main inspector";
    height: 100vh;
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
