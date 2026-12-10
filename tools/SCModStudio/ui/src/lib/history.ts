// Undo and redo (1.2.1): what something was just before each change. Changes with the same key a moment apart (a
// drag, typing in one field) are one step, whose undo goes back to before the first of them.

interface Step<T> {
  state: T;
  key: string | undefined;
  t: number;
}

export class History<T> {
  private past: Step<T>[] = [];
  private future: T[] = [];

  constructor(private limit = 100, private now: () => number = () => Date.now(), private within = 700) {}

  /** `before` is what it was just before this change. */
  record(before: T, key?: string): void {
    const t = this.now();
    const last = this.past[this.past.length - 1];
    if (key !== undefined && last && last.key === key && t - last.t <= this.within) {
      last.t = t;                                   // the same drag or typing: still one step
    } else {
      this.past.push({ state: before, key, t });
      if (this.past.length > this.limit) this.past.shift();
    }
    this.future = [];
  }

  /** What to go back to (null: nothing to undo); `current` is kept for a redo. */
  undo(current: T): T | null {
    const step = this.past.pop();
    if (!step) return null;
    this.future.push(current);
    return step.state;
  }

  /** What to go forward to (null: nothing to redo); `current` is kept for an undo. */
  redo(current: T): T | null {
    if (!this.future.length) return null;
    this.past.push({ state: current, key: undefined, t: 0 });
    return this.future.pop()!;
  }

  clear(): void {
    this.past = [];
    this.future = [];
  }

  get canUndo(): boolean {
    return this.past.length > 0;
  }

  get canRedo(): boolean {
    return this.future.length > 0;
  }
}

/** Whether Ctrl+Z belongs to the text box the key was pressed in (its own typing): only once something was typed in
 *  it. An untouched box (a new bone's Name field, given the cursor) leaves it to the Studio's undo (1.3). */
export function textBoxOwnsUndo(t: HTMLElement | null): boolean {
  const box = t?.closest?.("input, textarea, select, [contenteditable]");
  if (!box) return false;
  const f = t as HTMLElement & { tagName?: string; value?: unknown; defaultValue?: unknown };
  if ((f.tagName === "INPUT" || f.tagName === "TEXTAREA") && typeof f.value === "string" && f.value === f.defaultValue) {
    return false;
  }
  return true;
}
