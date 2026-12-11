// The key bar's helpers (1.3.1) that don't need a window.
import { keyRows, type MotionAnim } from "./motion";
import { typingInto } from "./typing";

/** Delete or Backspace removes the bar's selected key: not while a text box, a list or an editable text has the focus
 *  (then the key types into it). */
export function deletesKey(target: EventTarget | null): boolean {
  return !typingInto(target);
}

/** Whether the key picked on the bar is still there: in this animation, at its time (an undo, or another animation
 *  chosen, leaves a pick pointing at nothing, or at another animation's key). */
export function keyStillThere(a: MotionAnim, picked: { anim: string; bone: string; time: number } | null): boolean {
  if (!picked || picked.anim !== a.name) return false;
  return keyRows(a, picked.bone).some((r) => Math.abs(r.time - picked.time) < 1e-9);
}
