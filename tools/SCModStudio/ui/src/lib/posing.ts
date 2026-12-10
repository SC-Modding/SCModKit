// Posing by dragging (step 1.3 B): a drag on the Motion view's picture as a pose of one part, measured from the
// drawing. A plain drag turns the part about its pivot; Shift slides it. Picture units: y down, a turn clockwise.
type Point = [number, number];

const RAD = 180 / Math.PI;

/** The turn (degrees, clockwise) a drag from `press` to `now` makes about `pivot`, wrapped to -180..180 so it never
 *  jumps when the drag passes behind the pivot; 0 when either point is on the pivot. */
export function dragTurn(pivot: Point, press: Point, now: Point): number {
  const ax = press[0] - pivot[0], ay = press[1] - pivot[1], bx = now[0] - pivot[0], by = now[1] - pivot[1];
  if (Math.hypot(ax, ay) < 1 || Math.hypot(bx, by) < 1) return 0;
  let d = (Math.atan2(by, bx) - Math.atan2(ay, ax)) * RAD;      // y down: atan2 grows clockwise on screen
  while (d > 180) d -= 360;
  while (d <= -180) d += 360;
  return d === 0 ? 0 : d;
}

/** The slide (px, right and down) a Shift drag from `press` to `now` makes. */
export function dragSlide(press: Point, now: Point): [number, number] {
  return [now[0] - press[0], now[1] - press[1]];
}

/** What the Studio says after a drag set a side. */
export function poseNote(bone: string, side: "up" | "down", bothSet: boolean): string {
  return side === "up" && !bothSet ? `${bone}: up set. Drag again for down.` : `${bone}: ${side} set.`;
}

/** Whether a press moved far enough (4 screen px) to be a drag, not a click with a shake. */
export function isDrag(pressClient: [number, number], nowClient: [number, number]): boolean {
  return Math.hypot(nowClient[0] - pressClient[0], nowClient[1] - pressClient[1]) >= 4;
}
