// The toolbar's Try it and Make the zip (refused while the mod has mistakes, as the Mod Maker), and the progress
// bar of a long job from the sidecar's progress lines.

export function toolState(s: { hasMod: boolean; errors: string[]; game: string }): { tryWhy: string; zipWhy: string } {
  const why = !s.hasMod ? "Open a mod first, or make a new one."
    : s.errors.length ? "It has mistakes: fix them first (the game would keep it off)." : "";
  return { tryWhy: why || (s.game ? "" : "Add the game first (the + by the game list)."), zipWhy: why };
}

export interface Progress {
  step: string;
  lang?: string;
  text?: string;
  done: number;
  total: number;
}

/** The bar and its line, as the Mod Maker's Translate window shows them. */
export function progressView(p: Progress, names: Record<string, string>): { value: number; max: number; text: string } {
  if (p.step === "download") {
    return { value: p.done, max: Math.max(p.total, 1),
             text: `Downloading ${names[p.lang ?? ""] ?? p.lang}: ${Math.round(p.done)} of ${Math.round(p.total)} MB` };
  }
  return { value: p.done, max: Math.max(p.total, 1), text: p.text ?? "" };
}
