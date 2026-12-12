// SC Mod Kit 1.4.5: the pictures of a scene that its rig bends by the skin (and so cuts), as SC Mod Studio can see them:
// the game's files in the rig's own picture's folder and in the scene's "files" folder, caught by a layer whose draw
// bends "self" (a "skin", a "ride" with "bend", in a group or an "else" too). An image layer is matched by the file's
// name (the Studio never reads the game's image definitions). The rig's own picture first, then by path.

import type { RigWarning } from "./rigcheck";

type Node = Record<string, unknown>;
type Scene = { files?: string | null; layers?: { for?: Record<string, string | undefined>; draw?: unknown }[] } | null;

function bendsSelf(node: unknown): boolean {
  if (!node || typeof node !== "object") return false;
  const n = node as Node;
  if (n.skin === "self" || (typeof n.ride === "string" && n.bend === true && (n.picture ?? "self") === "self")) return true;
  if (Array.isArray(n.group) && n.group.some(bendsSelf)) return true;
  return ["else", "mask", "shape"].some((k) => bendsSelf(n[k]));
}

function catches(f: Record<string, string | undefined>, file: string, stem: string): boolean {
  if (f.file !== undefined) return file === f.file;
  if (f.file_prefix !== undefined) return file.startsWith(f.file_prefix);
  if (f.image !== undefined) return stem === f.image;
  if (f.image_prefix !== undefined) return stem.startsWith(f.image_prefix);
  return false;
}

export function scenePictures(scene: Scene, files: string[], own: string): string[] {
  const folderOf = (p: string) => p.slice(0, p.lastIndexOf("/") + 1);
  const folders = new Set([folderOf(own), ...(scene?.files ? [scene.files] : [])]);
  const skinned = (scene?.layers ?? []).filter((l) => l.for && bendsSelf(l.draw)).map((l) => l.for!);
  const out = files.filter((p) => {
    if (p === own || !folders.has(folderOf(p))) return false;
    const file = p.slice(folderOf(p).length);
    const stem = file.replace(/\.[^.]*$/, "");
    return skinned.some((f) => catches(f, file, stem));
  });
  return [own, ...[...new Set(out)].sort()];
}

/** Check the rig, with cuts on (1.4.5): a game file in the scene's folders that no layer catches but that is named like
 *  the ones they do (the same first word): the game would draw it among the rig's pictures, and the kit's stack, which
 *  draws only those it catches, would leave it above the rig's parts. */
export function uncaughtWarnings(scene: Scene, files: string[], own: string): RigWarning[] {
  if (!scene?.layers?.length) return [];
  const folderOf = (p: string) => p.slice(0, p.lastIndexOf("/") + 1);
  const folders = new Set([folderOf(own), ...(scene.files ? [scene.files] : [])]);
  const layers = scene.layers.filter((l) => l.for).map((l) => l.for!);
  const mine = files.filter((p) => folders.has(folderOf(p)));
  const word = (p: string) => p.slice(folderOf(p).length).replace(/\.[^.]*$/, "").split("_")[0];
  const caught = (p: string) => {
    const file = p.slice(folderOf(p).length);
    return layers.some((f) => catches(f, file, file.replace(/\.[^.]*$/, "")));
  };
  const words = new Set(mine.filter(caught).map(word));
  return mine.filter((p) => !caught(p) && words.has(word(p))).sort().map((p) => ({
    kind: "uncaught" as const, bones: [], fix: null,
    text: `${p.slice(folderOf(p).length)} isn't caught by the scene but is named like its pictures: it would show above `
      + "the rig's parts. Catch it with a layer.",
  }));
}

/** The picture Cut it out works on: the rig's own (`url`), or the picked one once its own pixels are loaded
 *  (`loaded`, for the name it was loaded for); null while it loads or if it couldn't be read, so no fill is ever made
 *  from another picture's pixels. */
export function pickedUrl(on: string | null, own: string | null, url: string | null,
                          loaded: { name: string; url: string | null } | null): string | null {
  if (!on) return null;
  if (on === own) return url;
  return loaded && loaded.name === on ? loaded.url : null;
}

/** Check the rig (1.4.5, a part 1 minor): a picture "fills" or "skip" names that isn't one of the scene's pictures the
 *  rig bends (`pictures`, scenePictures: the rig's own first): never used. Said only when the game's pictures are
 *  known (a picture list longer than the rig's own); a rig without cuts says nothing. */
export function unmatchedWarnings(cuts: { fills?: Record<string, unknown>; skip?: string[] } | null | undefined,
                                  pictures: string[]): RigWarning[] {
  if (!cuts || pictures.length < 2) return [];
  const name = (p: string) => p.slice(p.lastIndexOf("/") + 1);
  return [...Object.keys(cuts.fills ?? {}).map((p) => [p, "fills"] as const), ...(cuts.skip ?? []).map((p) => [p, "skip"] as const)]
    .filter(([p]) => !pictures.includes(p))
    .map(([p, key]) => ({
      kind: "unmatched" as const, bones: [], fix: null,
      text: `"${key}" names ${name(p)}, which isn't one of the scene's pictures the rig bends: it's never used ` +
            `(a picture renamed or gone? ${p}).`,
    }));
}
