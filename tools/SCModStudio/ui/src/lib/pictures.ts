// What a list you can type in offers, and the game's pictures by folder for the Browse window (1.2.1). The WebView's
// own list (<datalist>) showed only what matched what was typed, and stopped after about 500 of the game's 1234
// pictures, so the Studio draws its own.

/** Where the game keeps its status icons: a status names one by its file's name, without .png. */
export const STATUS_ICONS = "images/interface/status/";

/** The rows of a list you can type in: what matches the typed text first, then every other choice. Nothing typed,
 * or one of the choices exactly, shows them all. No cap. */
export function comboRows(options: string[], typed: string): { matches: string[]; others: string[] } {
  const q = typed.trim().toLowerCase();
  if (!q || options.includes(typed.trim())) return { matches: [], others: options.slice() };
  const matches: string[] = [];
  const others: string[] = [];
  for (const o of options) (o.toLowerCase().includes(q) ? matches : others).push(o);
  return { matches, others };
}

export interface Folder {
  path: string;
  name: string;
  depth: number;
  count: number;      // pictures in it and in the folders under it
}

/** Every folder the pictures are in, each once, sorted by path, with its picture count. */
export function folderTree(names: string[]): Folder[] {
  const counts = new Map<string, number>();
  for (const n of names) {
    const parts = n.split("/").slice(0, -1);
    for (let i = 1; i <= parts.length; i++) {
      const p = parts.slice(0, i).join("/");
      counts.set(p, (counts.get(p) ?? 0) + 1);
    }
  }
  return [...counts.keys()].sort().map((path) => {
    const parts = path.split("/");
    return { path, name: parts[parts.length - 1], depth: parts.length - 1, count: counts.get(path)! };
  });
}

/** The pictures in `folder` and under it ("" for all), narrowed by `query` anywhere in the path, any case. */
export function browseList(names: string[], folder: string, query: string): string[] {
  const q = query.trim().toLowerCase();
  const under = folder ? folder.replace(/\/+$/, "") + "/" : "";
  return names.filter((n) => n.startsWith(under) && (!q || n.toLowerCase().includes(q))).sort();
}

/** A status icon's name ("debuff") from the game's file for it, or null for any other picture. */
export function iconName(path: string): string | null {
  if (!path.startsWith(STATUS_ICONS)) return null;
  const leaf = path.slice(STATUS_ICONS.length);
  return leaf.includes("/") ? null : leaf.replace(/\.[^.]+$/, "");
}
