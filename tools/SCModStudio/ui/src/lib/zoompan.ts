// Zoom and move the Rigs page's view (1.3.1), on the box that holds the canvas (Edit) or the preview (Motion,
// Preview): the mouse wheel zooms around the point under the pointer, a drag with the middle button (or with Space
// held and the left button) moves the view, a double-click with the middle button brings back Fit. A drag that moves
// the view never reaches the tools under it.
import { fit } from "./rig";
import { typingInto } from "./typing";
import { fitView, panBy, zoomAt, type View } from "./view";

export interface ZoomPan {
  W: number;
  H: number;
  get: () => View;
  set: (v: View) => void;
}

/** Space pressed to move the view: not while it types into a text box, a list or an editable text. */
export function panKeyFrom(e: KeyboardEvent): boolean {
  return e.key === " " && !typingInto(e.target);
}

/** A wheel event as zoom steps (positive: in). A mouse notch is one step whatever pixels the display reports for it
 *  (scaled displays report more than 100); a touchpad's small moves are parts of a step; lines and pages, one step. */
export function wheelNotches(deltaY: number, deltaMode: number): number {
  if (!deltaY) return 0;
  if (deltaMode !== 0) return -Math.sign(deltaY);
  return Math.max(-1, Math.min(1, -deltaY / 100));
}

/** Space's part in moving the view: whether it's on now, and whether this key event is kept from the page (every
 *  keydown while it's on, repeats too, and its release: else Space would press the button that has the focus). */
export function spaceKey(e: KeyboardEvent, panning: boolean, overPicture: boolean): { panning: boolean; prevent: boolean } {
  if (e.key !== " ") return { panning, prevent: false };
  if (e.type === "keyup") return { panning: false, prevent: panning };
  if (panning) return { panning: true, prevent: true };
  if (overPicture && panKeyFrom(e)) return { panning: true, prevent: true };
  return { panning: false, prevent: false };
}

export function zoomPan(node: HTMLElement, first: ZoomPan) {
  let p = first;
  let space = false;
  let drag: { id: number; last: [number, number] } | null = null;

  // the picture's fit in the box the canvas draws in (its SVG, which both the canvas and the preview have)
  function box() {
    const r = (node.querySelector("svg") ?? node).getBoundingClientRect();
    const v = p.get();
    return { r, v, f: fit(v.w, v.h, r.width, r.height) };
  }
  function toPicture(cx: number, cy: number): [number, number] {
    const { r, v, f } = box();
    return [v.x + (cx - r.left - f.dx) / f.scale, v.y + (cy - r.top - f.dy) / f.scale];
  }

  function wheel(e: WheelEvent) {
    e.preventDefault();
    const notches = wheelNotches(e.deltaY, e.deltaMode);
    if (!notches) return;
    p.set(zoomAt(p.get(), p.W, p.H, toPicture(e.clientX, e.clientY), notches));
  }
  function down(e: PointerEvent) {
    if (!(e.button === 1 || (e.button === 0 && space))) return;
    e.preventDefault();
    e.stopPropagation();
    drag = { id: e.pointerId, last: [e.clientX, e.clientY] };
    node.setPointerCapture(e.pointerId);
    node.style.cursor = "grabbing";
  }
  function move(e: PointerEvent) {
    if (!drag || e.pointerId !== drag.id) return;
    e.preventDefault();
    e.stopPropagation();
    const { f } = box();
    const dx = (e.clientX - drag.last[0]) / f.scale, dy = (e.clientY - drag.last[1]) / f.scale;
    drag.last = [e.clientX, e.clientY];
    p.set(panBy(p.get(), p.W, p.H, -dx, -dy));
  }
  function up(e: PointerEvent) {
    if (!drag || e.pointerId !== drag.id) return;
    e.stopPropagation();
    drag = null;
    node.style.cursor = space ? "grab" : "";
  }
  function aux(e: MouseEvent) {
    if (e.button === 1 && e.detail === 2) p.set(fitView(p.W, p.H));
  }
  function middleDown(e: MouseEvent) {
    // no autoscroll: pointerdown's preventDefault already keeps the middle button's mousedown away in WebView2; this
    // stays for a webview that still sends it
    if (e.button === 1) e.preventDefault();
  }
  // Space only over the picture (it keeps its other uses elsewhere)
  function keyDown(e: KeyboardEvent) {
    const r = spaceKey(e, space, node.matches(":hover"));
    if (r.prevent) e.preventDefault();
    if (r.panning !== space) {
      space = r.panning;
      node.style.cursor = space ? "grab" : drag ? "grabbing" : "";
    }
  }
  function keyUp(e: KeyboardEvent) {
    const r = spaceKey(e, space, false);
    if (r.prevent) e.preventDefault();
    if (r.panning !== space) {
      space = false;
      if (!drag) node.style.cursor = "";
    }
  }
  function blur() {                                  // Space let go in another window: not still held here
    space = false;
    if (!drag) node.style.cursor = "";
  }

  node.addEventListener("wheel", wheel, { passive: false });
  node.addEventListener("pointerdown", down, true);
  node.addEventListener("pointermove", move, true);
  node.addEventListener("pointerup", up, true);
  node.addEventListener("pointercancel", up, true);
  node.addEventListener("auxclick", aux);
  node.addEventListener("mousedown", middleDown);
  window.addEventListener("keydown", keyDown);
  window.addEventListener("keyup", keyUp);
  window.addEventListener("blur", blur);
  return {
    update(next: ZoomPan) {
      p = next;
    },
    destroy() {
      node.removeEventListener("wheel", wheel);
      node.removeEventListener("pointerdown", down, true);
      node.removeEventListener("pointermove", move, true);
      node.removeEventListener("pointerup", up, true);
      node.removeEventListener("pointercancel", up, true);
      node.removeEventListener("auxclick", aux);
      node.removeEventListener("mousedown", middleDown);
      window.removeEventListener("keydown", keyDown);
      window.removeEventListener("keyup", keyUp);
      window.removeEventListener("blur", blur);
    },
  };
}
