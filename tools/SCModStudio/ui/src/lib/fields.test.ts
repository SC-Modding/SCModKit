// A number field's edit without a window: a refused one shows the value it had again, the clock's field, and the
// "Add a key" field after it was cleared.
import { describe, expect, it } from "vitest";

import { addingTime, periodFrom, putBack } from "./fields";

describe("a refused field shows its value again", () => {
  // 0.9.12 M2: Svelte redraws a field only when its value changes, and a refused edit leaves the model as it was
  it("a refused key cell shows the key's value again, a taken one is left to the redraw", () => {
    const cell = { value: "abc" };
    expect(putBack(cell, "5", false)).toBe(false);
    expect(cell.value).toBe("5");
    const taken = { value: "7" };
    expect(putBack(taken, "5", true)).toBe(true);
    expect(taken.value).toBe("7");
  });

  // 0.9.11 M4: a clock value outside 0.2 to 5 is refused with a message, and the box shows the clock again
  it("a refused clock value puts the clock back in its box", () => {
    const box = { value: "9" };
    expect(periodFrom(box, 0.8)).toBe(null);
    expect(box.value).toBe("0.8");
    const ok = { value: "1.5" };
    expect(periodFrom(ok, 0.8)).toBe(1.5);
    expect(ok.value).toBe("1.5");
  });
});

describe("the Add a key field", () => {
  // 0.9.12 M3: a number field cleared after typing binds null (not ""), and Number(null) is 0
  it("a cleared field adds no key at 0 s", () => {
    expect(addingTime(null)).toBe(null);
    expect(addingTime("")).toBe(null);
    expect(addingTime(undefined)).toBe(null);
    expect(addingTime(0.4)).toBe(0.4);
    expect(addingTime(0)).toBe(0);
  });
});
