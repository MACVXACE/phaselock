// Circular statistics and the phase-rose accumulator. Angles: uint16 binary angle (65536 = 2 pi), as in the kernel.
import { FIRE, OFFSET_BIT } from "./core.js";

export const BINS = 36;                  // 10 degree bins, bin 18 centred on 0 (the trough target)
export const MIN_N = 20;                 // rose statistics are shown grey below this many scored triggers
const TARGET = 32768;                    // pi = trough

/** Signed circular error in degrees of a GT2 phase angle against the trough target. */
export const errDeg = (angle) => ((((angle - TARGET + 32768) & 0xffff) - 32768) * 360) / 65536;
export const binOf = (deg) => (Math.floor((deg + 5 + 180) / 10) % BINS + BINS) % BINS;

/** Phase error (degrees) of the trigger fired at sample i of a packed gate lane, or null if i did not fire or its actuation time
 *  (i + offset + dTot) falls outside the scored window. The rose accumulates exactly these values; the UI uses the same function
 *  to point from one raster trigger to its rose wedge (binOf) and back. */
export function fireErr(lane, gt2, i, dTot, validStart, validEnd) {
  const b = lane[i];
  if (!(b & FIRE)) return null;
  const t = i + ((b & OFFSET_BIT) ? 1 : 0) + dTot;
  return t >= validStart && t < validEnd ? errDeg(gt2[t]) : null;
}

export class RoseAcc {
  constructor() { this.reset(); }
  reset() { this.counts = new Int32Array(BINS); this.s = 0; this.c = 0; this.n = 0; this.abs = 0; this.errs = []; this.scanned = 0; }
  add(deg) {
    this.counts[binOf(deg)]++; this.n++; this.abs += Math.abs(deg);
    const r = (deg * Math.PI) / 180; this.s += Math.sin(r); this.c += Math.cos(r); this.errs.push(deg);
  }
  /** Scan a packed gate lane (n-length uint8) from this.scanned up to `upTo` fire samples; actuation = i + offset + dTot. */
  scan(lane, gt2, upTo, dTot, validStart, validEnd) {
    for (let i = this.scanned; i < upTo; i++) {
      const e = fireErr(lane, gt2, i, dTot, validStart, validEnd);
      if (e !== null) this.add(e);
    }
    this.scanned = Math.max(this.scanned, upTo);
  }
  stats() {
    if (!this.n) return { n: 0, bias: null, sd: null, median: null, meanAbs: null };
    const mean = Math.atan2(this.s, this.c);
    const R = Math.min(1, Math.hypot(this.s, this.c) / this.n);
    const sd = Math.sqrt(-2 * Math.log(Math.max(R, 1e-12))) * 180 / Math.PI;
    // circular median: median of the deviations from the circular mean (wrapped), shifted back
    const m = (mean * 180) / Math.PI;
    const dev = this.errs.map((e) => ((e - m + 540) % 360) - 180).sort((a, b) => a - b);
    const med = dev.length % 2 ? dev[(dev.length - 1) / 2] : 0.5 * (dev[dev.length / 2 - 1] + dev[dev.length / 2]);
    return { n: this.n, bias: m, sd, meanAbs: this.abs / this.n, median: ((m + med + 540) % 360) - 180 };
  }
}
