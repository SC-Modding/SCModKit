// The preview's clock: the kit's scmk.motion.Clock (scmk_66_motion.rpy: t, set_speed with no jump, phase), plus what
// only a preview needs: a stroke length changed in place, pause and play, and seeking to a place in the stroke.
import { pymod } from "./kitrig";

export class Clock {
  speed = 1.0;
  private baseNow: number;
  private baseT = 0.0;
  private held: number | null = null;          // the clock's seconds while paused

  constructor(public period = 0.8, private readonly time: () => number = () => performance.now() / 1000) {
    if (!(period > 0)) throw new Error("a clock's period is a number of seconds above 0");
    this.baseNow = this.time();
  }

  /** The clock's own seconds. */
  t(): number {
    return this.held !== null ? this.held : this.baseT + (this.time() - this.baseNow) * this.speed;
  }

  /** From now on it runs speed times as fast, with no jump (the kit's set_speed). */
  setSpeed(speed: number): void {
    if (typeof speed !== "number" || !(speed > 0)) throw new Error("a clock's speed is a number above 0 (1 = as made)");
    this.baseT = this.t();
    this.baseNow = this.time();
    this.speed = speed;
  }

  /** Where in the stroke it is, 0 to 1. */
  phase(): number {
    return pymod(this.t(), this.period) / this.period;
  }

  /** A new stroke length, at the same place in the stroke. */
  setPeriod(period: number): void {
    if (typeof period !== "number" || !(period > 0)) throw new Error("a clock's period is a number of seconds above 0");
    const at = this.phase();
    this.period = period;
    this.seek(at);
  }

  get paused(): boolean {
    return this.held !== null;
  }

  pause(): void {
    if (this.held === null) this.held = this.t();
  }

  play(): void {
    if (this.held === null) return;
    this.baseT = this.held;
    this.baseNow = this.time();
    this.held = null;
  }

  /** Goes to a place in the stroke (0 to 1), paused or playing. */
  seek(phase: number): void {
    const t = phase * this.period;
    if (this.held !== null) {
      this.held = t;
    } else {
      this.baseT = t;
      this.baseNow = this.time();
    }
  }
}
