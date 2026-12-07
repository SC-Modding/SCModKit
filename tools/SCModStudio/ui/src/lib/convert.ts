// The guided Convert's logic, without a window: the converter's changes grouped by kind in plain words, the ids the
// modder left unticked, where the window stands after each answer, and the lines a change touches.
import type { Change, Converted, ManualItem } from "./api";

export const KIND_WORDS: Record<string, { title: string; about: string }> = {
  hook: { title: "Game functions your mod patches",
          about: "They become kit hooks: they get along with other mods' patches, and an error switches off only that one." },
  setting: { title: "Numbers and switches",
             about: "They become settings on your mod's options page, with your value as the default." },
  persistent: { title: "Settings the player chooses",
                about: "Rows on your options page with the same key, so the player's value and your code stay as they are." },
  key: { title: "Keys",
         about: "Kit keys: on the kit's Keys page, the player can change them, and two mods never take the same key." },
  callback: { title: "Things that run at the game's moments",
              about: "Kit events, at the same moment: an error switches off only that one." },
  folder: { title: "Your mod's folder",
            about: "Your folder's name in code works wherever the player puts the mod." },
  text: { title: "Texts",
          about: "They go through the kit's texts: translation/en/mod_<id>.json holds them, other languages are a file away." },
  "mod.json": { title: "mod.json",
                about: "The format SC Mod Kit and SCModStore both read, with what your mod needs." },
};

const ORDER = Object.keys(KIND_WORDS);

export interface ChangeGroup {
  kind: string;
  title: string;
  about: string;
  items: Change[];
}

/** The changes by kind, in the window's order; a kind the window doesn't know comes last, under its own name. */
export function groupChanges(changes: Change[]): ChangeGroup[] {
  const kinds = [...new Set(changes.map((c) => c.kind))];
  kinds.sort((a, b) => (ORDER.indexOf(a) < 0 ? ORDER.length : ORDER.indexOf(a)) -
                       (ORDER.indexOf(b) < 0 ? ORDER.length : ORDER.indexOf(b)));
  return kinds.map((kind) => ({
    kind,
    title: KIND_WORDS[kind]?.title ?? kind,
    about: KIND_WORDS[kind]?.about ?? "",
    items: changes.filter((c) => c.kind === kind),
  }));
}

/** The ids of the changes not ticked: the copy leaves those as they were. */
export function skipList(changes: Change[], ticked: Set<string>): string[] {
  return changes.filter((c) => !ticked.has(c.id)).map((c) => c.id);
}

export type Answer = { ok: true; value: Converted } | { ok: false; error: string };

/** Where the window stands: 1 choose and preview, 2 tick and make the copy, 3 the copy is made (try it); bad when
 *  the answer is an error (shown as one, at any step). */
export function convertView(r: Answer): { step: 1 | 2 | 3; line: string; bad: boolean } {
  if (!r.ok) return { step: 1, line: r.error, bad: true };
  if (r.value.dst) return { step: 3, line: r.value.said ?? `The copy is in ${r.value.dst}.`, bad: false };
  const n = r.value.changes.length;
  return { step: 2, bad: false,
           line: n ? `${n} change(s) to make. Untick any you don't want, then Make the copy.`
                   : "Nothing to convert here: the report says what's left by hand." };
}

export interface Made {
  copy: string;
  original: string;
  originalName: string;
}

/** The copy just made and its original, as they were when the copy was made (Try it uses these, never the folder
 *  field as it is later); null when no copy was made. */
export function madeCopy(r: Answer, src: string): Made | null {
  if (!r.ok || !r.value.dst) return null;
  const original = src.trim().replace(/[\\/]+$/, "");
  return { copy: r.value.dst, original, originalName: original.split(/[\\/]/).pop() || original };
}

/** What the window holds between answers (the folder, id and output fields aside). */
export interface Progress {
  step: 1 | 2 | 3;
  changes: Change[];
  manual: ManualItem[];
  ticked: Set<string>;
  open: Set<string>;
  copy: string | null;
  made: Made | null;
  tried: string;
  previewFor: string | null;
  report: string;
}

/** The window as at the start: after Choose..., before a preview's answer, after the changed-since refusal. The
 *  report goes too, so "The whole report" never shows the mod before's. */
export function fresh(): Progress {
  return { step: 1, changes: [], manual: [], ticked: new Set(), open: new Set(), copy: null, made: null, tried: "",
           previewFor: null, report: "" };
}

/** The window after Make the copy's answer: a refusal changes nothing (a copy made before stays for Try it, with its
 *  report); a copy made moves to step 3. */
export function afterMake(p: Progress, r: Answer, src: string): Progress {
  if (!r.ok) return p;
  return { ...p, step: convertView(r).step, made: madeCopy(r, src), copy: r.value.dst, report: r.value.report,
           changes: r.value.changes, manual: r.value.manual };
}

/** The line over "Left for you": most items are optional, but not an unreadable block or a compiled-only script. */
export const LEFT_FOR_YOU = "The converter leaves these as they are. The copy runs without most of them; a block it " +
  "couldn't read, or a script it has only compiled, may need you before the copy works.";

export interface Line {
  text: string;
  changed: boolean;
}

/** Before and after, line by line, the lines not shared by both marked (a longest common run of lines). */
export function diffLines(before: string, after: string): { before: Line[]; after: Line[] } {
  const a = before.replace(/\r?\n$/, "").split(/\r?\n/);
  const b = after.replace(/\r?\n$/, "").split(/\r?\n/);
  const n = a.length;
  const m = b.length;
  const len: number[][] = Array.from({ length: n + 1 }, () => new Array<number>(m + 1).fill(0));
  for (let i = n - 1; i >= 0; i--) {
    for (let j = m - 1; j >= 0; j--) {
      len[i][j] = a[i] === b[j] ? len[i + 1][j + 1] + 1 : Math.max(len[i + 1][j], len[i][j + 1]);
    }
  }
  const keepA = new Array<boolean>(n).fill(false);
  const keepB = new Array<boolean>(m).fill(false);
  let i = 0;
  let j = 0;
  while (i < n && j < m) {
    if (a[i] === b[j]) {
      keepA[i++] = true;
      keepB[j++] = true;
    } else if (len[i + 1][j] >= len[i][j + 1]) {
      i++;
    } else {
      j++;
    }
  }
  return {
    before: a.map((text, k) => ({ text, changed: !keepA[k] })),
    after: b.map((text, k) => ({ text, changed: !keepB[k] })),
  };
}
