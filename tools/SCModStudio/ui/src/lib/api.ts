// One typed wrapper per command of the Studio's Rust core. A command's error becomes a message in the bar and the
// wrapper gives null: nothing throws into the interface.
import type { SceneDraw } from "./rigcheck";
import type { Rows, Spec, Values } from "./lists";
import type { Picture, PreviewData, RigModel } from "./rig";
import type { Kind, Project } from "./state";

export type Invoke = (cmd: string, args?: Record<string, unknown>) => Promise<unknown>;
export type Push = (kind: Kind, text: string) => void;

export interface Template {
  id: string;
  name: string;
}

export interface Profile {
  id: string;
  name: string;
  folder: string;
  exe: string;
}

export interface StudioInfo {
  version: string;
  kit: string | null;
  sidecar_error: string | null;
}

type Data = Record<string, unknown>;

/** What a step on the mod gives back: the data (the sidecar may add empty parts, as the Mod Maker's lists do), the
 *  rows of every list, the mistakes; a form's note; whether it changed anything. */
export interface Edited {
  data: Data;
  rows: Rows;
  errors: string[];
  note?: string | null;
  changed?: boolean;
  moved?: boolean;
}

/** One change the converter makes (or would make): its id stays the same between a preview and the copy. */
export interface Change {
  id: string;
  kind: string;
  where: string;
  plain: string;
  before: string;
  after: string;
  applied: boolean;
}

/** Something the converter leaves to the modder, with the page of the kit's docs that says how. */
export interface ManualItem {
  where: string;
  what: string;
  how: string;
  doc: string;
}

export interface Converted {
  report: string;
  mod_id: string;
  converted: number;
  settings: number;
  manual: ManualItem[];
  manual_count: number;
  changes: Change[];
  dst: string | null;
  shown: string;
  said: string | null;
}

export interface TranslateStatus {
  engine: string | null;
  models: string;
  langs: Record<string, { name: string; ready: boolean; mb: number }>;
}

/** A rig opened (or made): its model, its picture's path, the kit's own mistakes, the scene's picture folder. */
export interface RigOpened {
  model: RigModel;
  picture: Picture | null;
  errors: string[];
  scene_files: string | null;
  scene?: SceneInfo | null;       // 1.4.5: the scene's layers as written (none without a scene.json)
  kit_note?: string;              // 1.3 C: a rig with paint in a mod that needs an older kit
}

/** 1.4.5: a rig scene's pictures as scene.json says: its "files" folder, its "images" prefix, its layers. */
export interface SceneInfo {
  files: string | null;
  images: string | null;
  layers: { for?: Record<string, string | undefined>; draw?: unknown }[];
  /** 1.4.5 part 2: the layers as the Pieces list shows them (what each catches and draws, where it's placed) */
  draws?: SceneDraw[];
}

/** A picture's bytes from the core: an ArrayBuffer, or a list of numbers when Tauri sends them as JSON. */
export function toBytes(b: ArrayBuffer | number[]): Uint8Array {
  return b instanceof ArrayBuffer ? new Uint8Array(b) : Uint8Array.from(b);
}

export type Tried<T> = { ok: true; value: T } | { ok: false; error: string };

function message(e: unknown): string {
  if (e && typeof e === "object" && "message" in e) return String((e as { message: unknown }).message);
  return String(e);
}

export function makeApi(invoke: Invoke, push: Push) {
  async function call<T>(cmd: string, args?: Record<string, unknown>): Promise<T | null> {
    try {
      return (await invoke(cmd, args)) as T;
    } catch (e) {
      push("error", message(e));
      return null;
    }
  }
  // a step whose refusal the caller shows itself (a form keeps it open with the words)
  async function attempt<T>(cmd: string, args?: Record<string, unknown>): Promise<Tried<T>> {
    try {
      return { ok: true, value: (await invoke(cmd, args)) as T };
    } catch (e) {
      return { ok: false, error: message(e) };
    }
  }
  return {
    studioInfo: () => call<StudioInfo>("studio_info"),
    templates: () => call<Template[]>("templates"),
    profilesList: () => call<Profile[]>("profiles_list"),
    profileAdd: (folder: string) => call<Profile>("profile_add", { folder }),
    modNew: (template: string, modId: string, name: string, author: string, out: string) =>
      call<Project>("mod_new", { template, modId, name, author, out }),
    modOpen: (folder: string) => call<Project>("mod_open", { folder }),
    modSave: (info: Record<string, unknown>, data: Record<string, unknown>) => call<Project>("mod_save", { info, data }),
    modCheck: (info: Record<string, unknown>, data: Record<string, unknown>) => call<Project>("mod_check", { info, data }),
    projectState: () => call<Project | null>("project_state"),
    modRows: (info: Data, data: Data, lang: string) => call<{ data: Data; rows: Rows }>("mod_rows", { info, data, lang }),
    formSpec: (info: Data, data: Data, kind: string, at: unknown, lang: string, index: Data | null) =>
      call<Spec>("form_spec", { info, data, kind, at, lang, index }),
    formApply: (info: Data, data: Data, kind: string, at: unknown, lang: string, index: Data | null, values: Values) =>
      attempt<Edited>("form_apply", { info, data, kind, at, lang, index, values }),
    listRemove: (info: Data, data: Data, part: string, at: unknown, lang: string) =>
      call<Edited>("list_remove", { info, data, part, at, lang }),
    listMove: (info: Data, data: Data, part: string, at: number, by: number, lang: string) =>
      call<Edited>("list_move", { info, data, part, at, by, lang }),
    jsonText: (info: Data, data: Data) => call<{ text: string }>("json_text", { info, data }),
    jsonUse: (info: Data, data: Data, text: string, lang: string) => call<Edited>("json_use", { info, data, text, lang }),
    pictureTake: (src: string) => attempt<{ name: string }>("picture_take", { src }),
    modTry: (info: Data, data: Data, profileId: string) =>
      call<{ said: string[]; project: Project }>("mod_try", { info, data, profileId }),
    modZip: (out: string) => call<{ path: string }>("mod_zip", { out }),
    convertRun: (src: string, out: string, modId: string, write: boolean, skip: string[] = []) =>
      attempt<Converted>("convert_run", { src, out, modId, write, skip }),
    convertTry: (copy: string, original: string, profileId: string) =>
      attempt<{ said: string[]; off: string[] }>("convert_try", { copy, original, profileId }),
    openDoc: (rel: string) => attempt<null>("open_doc", { rel }),
    translateStatus: () => call<TranslateStatus>("translate_status"),
    translateDownload: (langs: string[]) => attempt<{ said: string[] }>("translate_download", { langs }),
    translateRun: (info: Data, data: Data, langs: string[], profileId: string | null, force: boolean) =>
      attempt<{ written: string[]; project: Project }>("translate_run", { info, data, langs, profileId, force }),
    gamePictures: (profileId: string) => call<string[]>("game_pictures", { profileId }),
    gamePicture: (profileId: string, name: string) => attempt<ArrayBuffer | number[]>("game_picture", { profileId, name }),
    rigOpen: (folder: string) => attempt<RigOpened>("rig_open", { folder }),
    rigNew: (folder: string, picture: Picture, size: number[]) => attempt<RigOpened>("rig_new", { folder, picture, size }),
    rigSave: (folder: string, model: RigModel, picture: Picture | null) =>
      attempt<string[]>("rig_save", { folder, model, picture }),
    rigCheck: (folder: string, model: RigModel) => attempt<string[]>("rig_check", { folder, model }),
    rigPreview: (folder: string, model: RigModel) => attempt<PreviewData>("rig_preview", { folder, model }),
    rigImport: (source: string, folder: string, picture: Picture | null, size: [number, number] | null) =>
      attempt<{ notes: string[] }>("rig_import", { source, folder, picture, size }),
    rigExport: (folder: string, to: string) => attempt<string[]>("rig_export", { folder, to }),
    rigMaskWrite: (folder: string, name: string, w: number, h: number, rgb: [number, number, number], alpha: string) =>
      attempt<null>("rig_mask_write", { folder, name, w, h, rgb, alpha }),
    rigPaintWrite: (folder: string, bone: string, w: number, h: number, alpha: string) =>
      attempt<null>("rig_paint_write", { folder, bone, w, h, alpha }),
    rigPaintRemove: (folder: string, bone: string) => attempt<null>("rig_paint_remove", { folder, bone }),
    // stage 2: a cut part's fill (fill/<name>, from RGBA pixels, base64), and a picture of the person's own used as one
    // (refused unless it's the hole's box's size); the preview reads a fill as any rig file (rigPicture)
    rigFillWrite: (folder: string, name: string, w: number, h: number, rgba: string) =>
      attempt<null>("rig_fill_write", { folder, name, w, h, rgba }),
    rigFillUse: (folder: string, bone: string, name: string, from: string, bx: [number, number, number, number]) =>
      attempt<null>("rig_fill_use", { folder, bone, name, from, bx }),
    // AI fill through the person's own ComfyUI: its checkpoints, a fill (PNGs in base64; progress on "studio://ai"),
    // and a stop
    rigAiModels: (address: string) => attempt<{ checkpoints: string[] }>("rig_ai_models", { address }),
    rigAiFill: (address: string, checkpoint: string, words: string, seed: number, crop: string, mask: string) =>
      attempt<{ png_b64: string; seed: number }>("rig_ai_fill", { address, checkpoint, words, seed, crop, mask }),
    rigAiStop: () => attempt<null>("rig_ai_stop", {}),
    rigMapsWrite: (folder: string, text: string) => attempt<null>("rig_maps_write", { folder, text }),
    rigMapsRemove: (folder: string) => attempt<null>("rig_maps_remove", { folder }),
    rigMeshWrite: (folder: string, text: string) => attempt<null>("rig_mesh_write", { folder, text }),
    rigMeshRemove: (folder: string) => attempt<null>("rig_mesh_remove", { folder }),
    rigPicture: (profileId: string | null, folder: string, picture: Picture) =>
      attempt<ArrayBuffer | number[]>("rig_picture", { profileId, folder, picture }),
    // (1.4.5 part 2) a PSD the modder picked, its bytes for psd.ts (read only)
    psdBytes: (path: string) => attempt<ArrayBuffer | number[]>("psd_bytes", { path }),
    // (1.4.5 part 2) a starting PSD written where the modder chose (base64 bytes; never in a game folder)
    psdWrite: (path: string, data: string) => attempt<null>("psd_write", { path, data }),
    modPicture: (name: string) => attempt<ArrayBuffer | number[]>("mod_picture", { name }),
    indexLoad: (path: string) => attempt<Data>("index_load", { path }),
  };
}

export type Api = ReturnType<typeof makeApi>;
