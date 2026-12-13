// The live link (1.1): the watch in the Studio's core sends "studio://live" events while a game Try it started is
// linked; this turns each into the indicator's state and one line in the Studio's words.

export type LiveState = "linked" | "not linked" | "waiting";

/** The kit's answer to a note (done-<n>.json). */
export interface LiveAnswer {
  n: number;
  state: "applied" | "waiting" | "failed";
  files?: Record<string, string>;
  said?: string[];
}

/** One event of the watch. */
export interface LiveEvent {
  state: LiveState;
  n?: number;
  sent?: string[];
  held?: string[];
  mistake?: string;
  /** the kit's answer; null: none came, the game didn't answer */
  answer?: LiveAnswer | null;
  error?: string;
}

const KIT_NEEDED = "The game's SC Mod Kit must be 1.1.0 or later to link";

function named(files: string[]): string {
  return files.length > 1 ? `${files[0]} and ${files.length - 1} more` : files[0];
}

function answered(a: LiveAnswer): string {
  if (a.state === "failed") return `Not applied: ${a.said?.[0] ?? "the game didn't say why"}`;
  if (a.state === "waiting") return "Waiting: leave the gallery and it reloads";
  const files = Object.entries(a.files ?? {});
  if (files.some(([, k]) => k === "reload")) return "In the game: reloaded";
  const rigs = files.filter(([, k]) => k === "rig").map(([f]) => f);
  if (rigs.length) return `In the game: the rig changed (${named(rigs)})`;
  const pictures = files.filter(([, k]) => k === "picture").map(([f]) => f);
  if (pictures.length) return `In the game: the picture changed (${named(pictures)})`;
  return "In the game: done";
}

/** The indicator's state and the line beside it for one event. linked: the game has linked since it started (false:
 *  it never has, and a kit older than 1.1.0 never does: the line says so). */
export function liveText(ev: LiveEvent, linked = true): { state: LiveState; line: string } {
  const state = ev.state;
  if (ev.answer === null) return { state, line: "The game didn't answer" };
  if (ev.answer) return { state, line: answered(ev.answer) };
  if (ev.held?.length) {
    const what = ev.held.join(" and ");
    return { state, line: `Not sent: ${what} ${ev.held.length > 1 ? "have" : "has"} mistakes (${ev.mistake ?? ""})` };
  }
  if (ev.error) return { state, line: `Not sent: ${ev.error}` };
  if (ev.sent?.length) return { state, line: `Sent to the game: ${ev.sent.join(", ")}` };
  if (state === "linked") return { state, line: "Linked to the game" };
  if (state === "waiting") return { state, line: linked ? "Waiting for the game" : KIT_NEEDED };
  return { state, line: linked ? "Not linked: the game was closed" : "Never linked: the game's SC Mod Kit must be 1.1.0 or later" };
}

function folderKey(p: string): string {
  return p.replace(/\\/g, "/").replace(/\/+$/, "").toLowerCase();
}

/** A rig saved from a folder outside the linked mod: what it changes doesn't go to the game (no link: false). */
export function outsideLink(rigFolder: string, modDir: string | null): boolean {
  if (!modDir) return false;
  const rig = folderKey(rigFolder);
  const mod = folderKey(modDir);
  return rig !== mod && !rig.startsWith(mod + "/");
}
