// The Studio's state: the section shown, the theme and the recent mods (remembered when the browser storage allows
// it), the messages and the mod being worked on.
import { derived, writable, type Readable, type Writable } from "svelte/store";

export type Theme = "light" | "dark" | "system";
export type Kind = "info" | "ok" | "error";

export interface Message {
  id: number;
  kind: Kind;
  text: string;
}

export interface Project {
  folder: string;
  id: string;
  info: Record<string, unknown>;
  data: Record<string, unknown>;
  errors: string[];
  dirty: boolean;
}

interface Storage {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
}

const THEME_KEY = "scmk.studio.theme";
const RECENT_KEY = "scmk.studio.recent";
const KEEP = 5;
const RECENT = 6;

export interface State {
  section: Writable<string>;
  theme: Readable<Theme>;
  setTheme(t: Theme): void;
  messages: Readable<Message[]>;
  push(kind: Kind, text: string): void;
  dismiss(id: number): void;
  recent: Readable<string[]>;
  addRecent(folder: string): void;
  project: Writable<Project | null>;
  dirty: Writable<boolean>;
}

function read(storage: Storage | null, key: string): string | null {
  try {
    return storage?.getItem(key) ?? null;
  } catch {
    return null;
  }
}

function write(storage: Storage | null, key: string, value: string): void {
  try {
    storage?.setItem(key, value);
  } catch {
    // no storage here (a private window): it holds until the Studio closes
  }
}

function storedTheme(storage: Storage | null): Theme {
  const t = read(storage, THEME_KEY);
  return t === "light" || t === "dark" || t === "system" ? t : "dark";   // the Studio starts dark
}

function storedRecent(storage: Storage | null): string[] {
  try {
    const v = JSON.parse(read(storage, RECENT_KEY) ?? "[]");
    return Array.isArray(v) ? v.filter((x) => typeof x === "string").slice(0, RECENT) : [];
  } catch {
    return [];
  }
}

export function createState(storage: Storage | null = browserStorage()): State {
  const theme = writable<Theme>(storedTheme(storage));
  const recent = writable<string[]>(storedRecent(storage));
  const all = writable<Message[]>([]);
  let n = 0;
  return {
    section: writable("mod"),
    theme: { subscribe: theme.subscribe },
    setTheme(t) {
      theme.set(t);
      write(storage, THEME_KEY, t);
    },
    messages: derived(all, (m) => m),
    push(kind, text) {
      all.update((m) => [{ id: ++n, kind, text }, ...m].slice(0, KEEP));
    },
    dismiss(id) {
      all.update((m) => m.filter((x) => x.id !== id));
    },
    recent: { subscribe: recent.subscribe },
    addRecent(folder) {
      recent.update((r) => {
        const next = [folder, ...r.filter((f) => f !== folder)].slice(0, RECENT);
        write(storage, RECENT_KEY, JSON.stringify(next));
        return next;
      });
    },
    project: writable<Project | null>(null),
    dirty: writable(false),
  };
}

function browserStorage(): Storage | null {
  try {
    return typeof localStorage === "undefined" ? null : localStorage;
  } catch {
    return null;
  }
}
