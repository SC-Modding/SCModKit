// The lists and the forms: what the sidecar describes (scmk_maker_forms, the Mod Maker's own forms), shown and
// asked here. The sidecar reads the answer and does what the Mod Maker does with it; the window only draws.

export type FieldKind = "text" | "int" | "num" | "check" | "combo" | "pic" | "change";

export interface Field {
  key: string;
  label: string;
  kind: FieldKind;
  choices: unknown;
  hint?: string;                        // what it does, shown when the mouse is over its name (1.2.1)
  browse?: "game" | "status_icon";      // names one of the game's pictures: a Browse button (1.2.1)
}

export interface Spec {
  title: string;
  fields: Field[];
  values: Record<string, unknown>;
}

/** What is typed in a form: text as typed, checks as true or false (a change row: howN, whatN, byN). */
export type Values = Record<string, string | boolean>;

export interface Row {
  cells: unknown[];
  form: string | null;
  at: unknown;
}

export interface PicturesState {
  on: boolean;
  switch: string;
  switches: string[];
  folder: string;
  files: string[];
}

export interface Rows {
  settings: Row[];
  rules: Row[];
  statuses: Row[];
  skills: Row[];
  numbers: Row[];
  texts: Row[];
  pictures: Row[];
  pictures_state: PicturesState;
}

/** Each value once, in order (a list's keys must be unique to be drawn). */
export function unique(values: unknown[]): string[] {
  return [...new Set(values.map(String))];
}

/** A field's choices, each once: two switches of one name, or one with none, still give a form that opens. A change
 *  row has two lists (i 0: how, 1: what). */
export function choiceList(f: Field, i = 0): string[] {
  const c = f.choices as unknown;
  if (f.kind === "change") return unique(((c as unknown[][])?.[i] ?? []) as unknown[]);
  return Array.isArray(c) ? unique(c) : [];
}

/** Python's str(): how the Mod Maker writes a value into a text box. */
export function pyStr(v: unknown): string {
  if (v === null || v === undefined) return "";
  if (v === true) return "True";
  if (v === false) return "False";
  if (typeof v === "string") return v;
  if (typeof v === "number") return String(v);
  return JSON.stringify(v);
}

/** Python's bool(). */
export function pyBool(v: unknown): boolean {
  if (Array.isArray(v)) return v.length > 0;
  if (v && typeof v === "object") return Object.keys(v).length > 0;
  return Boolean(v);
}

/** A form's starting values, as the Mod Maker's ask_form fills its boxes. */
export function formValues(spec: Spec): Values {
  const out: Values = {};
  for (const f of spec.fields) {
    if (f.kind === "check") out[f.key] = pyBool(spec.values[f.key] ?? false);
    else if (f.kind === "change") for (const part of ["how", "what", "by"]) out[part + f.key] = pyStr(spec.values[part + f.key]);
    else out[f.key] = pyStr(spec.values[f.key]);
  }
  return out;
}

const NUMBER = /^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$/;

/** The Mod Maker's "<label>" must be a number., before anything is sent ("" when the numbers are fine). */
export function numberProblem(fields: Field[], values: Values): string {
  for (const f of fields) {
    if (f.kind !== "int" && f.kind !== "num") continue;
    const s = String(values[f.key] ?? "").trim();
    if (s !== "" && !NUMBER.test(s)) return `"${f.label}" must be a number.`;
  }
  return "";
}

/** Asks until the answer is done or cancelled. ask: shows the form (with a problem to say) and gives what was typed,
 *  or null for Cancel. apply: sends it; null when done, else the words of why not (the form stays open). */
export async function runForm(spec: Spec,
                              ask: (spec: Spec, values: Values, problem: string) => Promise<Values | null>,
                              apply: (values: Values) => Promise<string | null>): Promise<boolean> {
  let values = formValues(spec);
  let problem = "";
  for (;;) {
    const got = await ask(spec, values, problem);
    if (!got) return false;
    values = got;
    problem = numberProblem(spec.fields, got);
    if (problem) continue;
    const refused = await apply(got);
    if (refused === null) return true;
    problem = refused;
  }
}

/** The row selected after moving row i by -1 or 1 in a list of n (a move past either end does nothing). */
export function selectAfterMove(i: number, by: number, n: number): number {
  const j = i + by;
  return j >= 0 && j < n ? j : i;
}

/** The row selected after deleting row i, n rows left (none when the list is empty). */
export function selectAfterRemove(i: number, n: number): number | null {
  return n === 0 ? null : Math.min(i, n - 1);
}
