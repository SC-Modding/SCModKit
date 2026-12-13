// A number field's edit: Svelte redraws a field only when the value it shows changes, so a refused edit (the model
// left as it was) would keep the typed text in the field; it is put back to what it shows.

/** After a field's edit: refused (taken false), the field shows `shown` again. Gives taken back. */
export function putBack(input: { value: string }, shown: string, taken: boolean): boolean {
  if (!taken) input.value = shown;
  return taken;
}

/** The clock's seconds a stroke from its field: 0.2 to 5, else null and the field shows the clock again. */
export function periodFrom(input: { value: string }, period: number): number | null {
  const v = Number(input.value);
  return putBack(input, String(period), v >= 0.2 && v <= 5) ? v : null;
}

/** The "Add a key" field's time: null when there's none to add (a number field cleared after typing binds null,
 *  not "", and Number(null) is 0). */
export function addingTime(v: unknown): number | null {
  if (v === "" || v === null || v === undefined) return null;
  const t = Number(v);
  return Number.isFinite(t) ? t : null;
}
