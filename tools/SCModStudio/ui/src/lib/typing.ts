// Whether a key goes into something being typed in (1.3.1): a text box, a text area, a list or an editable text. A
// slider, a checkbox or a button doesn't type, so Space and Delete keep their Rigs-page uses while one has the focus.
const NOT_TYPING = new Set(["range", "checkbox", "radio", "button", "submit", "reset", "color", "file", "image"]);

export function typingInto(target: EventTarget | null): boolean {
  const t = target as { tagName?: string; type?: string; isContentEditable?: boolean } | null;
  if (!t) return false;
  if (t.isContentEditable) return true;
  if (t.tagName === "TEXTAREA" || t.tagName === "SELECT") return true;
  return t.tagName === "INPUT" && !NOT_TYPING.has((t.type ?? "").toLowerCase());
}
