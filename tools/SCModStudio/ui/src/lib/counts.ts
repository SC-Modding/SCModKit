// How many of each part a mod has (the sidebar's counts), from its scmk.json data.
export interface Counts {
  settings: number;
  rules: number;
  statuses: number;
  skills: number;
  numbers: number;
  texts: number;
  pictures: number;
}

type Data = Record<string, unknown> | null | undefined;

function list(v: unknown): number {
  return Array.isArray(v) ? v.length : 0;
}

function keys(v: unknown, skip: string[] = []): number {
  return v && typeof v === "object" && !Array.isArray(v) ? Object.keys(v).filter((k) => !skip.includes(k)).length : 0;
}

export function counts(data: Data): Counts {
  const d = data ?? {};
  const texts = d.texts && typeof d.texts === "object" ? Object.values(d.texts as Record<string, unknown>) : [];
  const pics = (d.pictures ?? {}) as Record<string, unknown>;
  return {
    settings: list(d.settings),
    rules: list(d.rules),
    statuses: list(d.statuses),
    skills: list(d.skills),
    numbers: keys(d.numbers, ["switch"]),           // "switch" names the setting that turns them on, not a number
    texts: texts.filter((t) => keys(t) > 0).length, // languages with words
    pictures: keys(pics.link) + keys(pics.edit),
  };
}
