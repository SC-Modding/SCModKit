// The lists and the forms without a window: a form's starting values from the sidecar's spec (as the Mod Maker's
// ask_form shows them), a bad number caught before it is sent, Cancel, and the selection after a move or a delete.
import { describe, expect, it, vi } from "vitest";

import { formValues, numberProblem, runForm, selectAfterMove, selectAfterRemove, type Spec } from "./lists";

const STATUS: Spec = {
  title: "Status",
  fields: [
    { key: "key", label: "Key (empty: from the name)", kind: "text", choices: null },
    { key: "icon", label: "Icon", kind: "pic", choices: ["buff", "debuff"] },
    { key: "turns", label: "Turns", kind: "int", choices: null },
    { key: "infinite", label: "Until something takes it off", kind: "check", choices: null },
    { key: "battle_only", label: "Comes off when the battle ends", kind: "check", choices: null },
    { key: "1", label: "Every turn: how, what, by", kind: "change", choices: [["add", "sub"], ["stamina"]] },
    { key: "2", label: "Every turn: how, what, by", kind: "change", choices: [["add", "sub"], ["stamina"]] },
    { key: "cost", label: "Cost", kind: "num", choices: null },
  ],
  values: { icon: "debuff", turns: 3, battle_only: true, how1: "add", what1: "stamina", by1: 5, cost: 2.5, key: null },
};

describe("forms", () => {
  it("form_values_from_spec", () => {
    expect(formValues(STATUS)).toEqual({
      key: "", icon: "debuff", turns: "3", infinite: false, battle_only: true,
      how1: "add", what1: "stamina", by1: "5", how2: "", what2: "", by2: "", cost: "2.5",
    });
  });

  it("values_shown_as_the_mod_maker_shows_them", () => {
    const spec: Spec = { title: "T", fields: [{ key: "a", label: "A", kind: "text", choices: null },
      { key: "b", label: "B", kind: "check", choices: null }, { key: "c", label: "C", kind: "check", choices: null }],
      values: { a: true, b: "x", c: 0 } };
    expect(formValues(spec)).toEqual({ a: "True", b: true, c: false });       // Python's str() and bool()
  });

  it("a_bad_number_is_shown_not_sent", async () => {
    expect(numberProblem(STATUS.fields, { turns: " 4 ", cost: "" })).toBe("");
    expect(numberProblem(STATUS.fields, { turns: "4", cost: "1.5e2" })).toBe("");
    expect(numberProblem(STATUS.fields, { turns: "x" })).toBe('"Turns" must be a number.');
    expect(numberProblem(STATUS.fields, { cost: "nan" })).toBe('"Cost" must be a number.');
    const apply = vi.fn(async () => null);
    const problems: string[] = [];
    const answers = [{ ...formValues(STATUS), cost: "two" }, null];
    const ask = vi.fn(async (_s: Spec, _v: unknown, problem: string) => {
      problems.push(problem);
      return answers.shift() ?? null;
    });
    expect(await runForm(STATUS, ask, apply)).toBe(false);
    expect(apply).not.toHaveBeenCalled();
    expect(problems).toEqual(["", '"Cost" must be a number.']);
  });

  it("cancel_changes_nothing", async () => {
    const apply = vi.fn(async () => null);
    expect(await runForm(STATUS, async () => null, apply)).toBe(false);
    expect(apply).not.toHaveBeenCalled();
  });

  it("a_refused_answer_keeps_the_form_open_with_its_words", async () => {
    const typed = { ...formValues(STATUS), key: "taken" };
    const seen: [unknown, string][] = [];
    const answers = [typed, typed];
    const results: (string | null)[] = ['This mod already has a status "taken". Give it another name or key.', null];
    const apply = vi.fn(async () => results.shift() ?? null);
    const ok = await runForm(STATUS, async (_s, v, p) => {
      seen.push([v, p]);
      return answers.shift() ?? null;
    }, apply);
    expect(ok).toBe(true);
    expect(apply).toHaveBeenCalledTimes(2);
    expect(seen[1]).toEqual([typed, 'This mod already has a status "taken". Give it another name or key.']);
  });
});

describe("lists", () => {
  it("selection_follows_move_and_remove", () => {
    expect(selectAfterMove(0, 1, 3)).toBe(1);
    expect(selectAfterMove(0, -1, 3)).toBe(0);
    expect(selectAfterMove(2, 1, 3)).toBe(2);
    expect(selectAfterRemove(2, 2)).toBe(1);
    expect(selectAfterRemove(0, 2)).toBe(0);
    expect(selectAfterRemove(0, 0)).toBeNull();
  });
});

describe("choices", () => {
  it("a_switch_without_a_name_or_twice_gives_each_choice_once", async () => {
    const { choiceList, unique } = await import("./lists");
    // a switch saved without a name (the Mod Maker allows it; check() reports it): ["", "", "!"]
    expect(choiceList({ key: "show_if", label: "Shown while", kind: "combo", choices: ["", "", "!"] })).toEqual(["", "!"]);
    expect(choiceList({ key: "1", label: "C", kind: "change", choices: [["add", "add"], ["a", "a", "b"]] }, 1)).toEqual(["a", "b"]);
    expect(choiceList({ key: "x", label: "X", kind: "text", choices: null })).toEqual([]);
    expect(unique(["", "", "sw", "sw"])).toEqual(["", "sw"]);
  });
});
