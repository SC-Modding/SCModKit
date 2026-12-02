// One typed wrapper per command of the Studio's Rust core. A command's error becomes a message in the bar and the
// wrapper gives null: nothing throws into the interface.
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
  };
}

export type Api = ReturnType<typeof makeApi>;
