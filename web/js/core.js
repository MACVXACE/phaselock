// Replay core: drives the compiled PHASELOCK kernel (WASM) and the C pl_gate_step over the exported replay subject.
// Shared by the Web Worker (worker.js) and the Node parity test, so the tested code is the shipped code.
// The WASM module M is the Emscripten build of src/kernel (build/phaselock.mjs). Nothing here re-implements kernel maths.

export const OUT_BYTES = 20;          // sizeof(pl_out_t)
export const GATE_BYTES = 52;         // sizeof(pl_gate_t); checked against ctypes in the parity test
export const FIRE = 1, ABS_WARMUP = 2, ABS_GATE = 4, ABS_FREQ = 8, ABS_FCAST = 16, ABS_REFRACTORY = 32, ABS_NOCROSS = 64, SAT = 128;
// Byte offsets into pl_gate_t / pl_out_t as written or read by this file; tests/web/layout.test.mjs checks them against offsetof() in C.
export const GATE_OFF = { mode: 0, phi_target: 4, refractory_frac_q8: 6, dphi_min_q8: 8, dphi_max_q8: 12, theta_tol: 36, aci_alpha_q16: 40 };
export const OUT_OFF = { flags: 0, phase_act: 2, amp_q15: 8, dphi_q8: 12 };
export const OFFSET_BIT = 128;        // packed gate byte: low 7 bits = pl_gate_step flags, bit 7 = fire_offset (0 or 1)
export const CHECKPOINT_EVERY = 500;  // samples = 1 s at 500 Hz
const BLOCK = 5;                      // 10 ms at 500 Hz

/** Slice the exported blob into typed arrays using the manifest index. */
export function sliceReplay(manifest, buf) {
  const view = (name, Ctor) => {
    const e = manifest.index[name];
    return new Ctor(buf, e.offset, e.count);
  };
  const out = { input: view("input_q", Int32Array), mask: view("mask_shared", Uint8Array), gt2: view("gt2_angle", Uint16Array),
    cfg: {}, phase: {}, lane: {} };
  for (const d of manifest.d_acts_ms) {
    out.cfg[d] = view(`cfg_d${d}`, Uint8Array);
    for (const m of manifest.baselines) {
      out.phase[`${m}|${d}`] = view(`phase_${m}_d${d}`, Uint16Array);
      for (const g of ["shared", "open"]) out.lane[`${m}|${d}|${g}`] = view(`lane_${m}_d${d}_${g}`, Uint8Array);
    }
  }
  return out;
}

export class Replayer {
  /** @param M Emscripten module, @param manifest replay.json, @param data sliceReplay() result */
  constructor(M, manifest, data) {
    this.M = M; this.man = manifest; this.data = data; this.n = manifest.n_samples;
    this.stateSize = M._pl_state_size();
    this.pOut = M._malloc(OUT_BYTES * 1024);
    this.pX = M._malloc(4 * 1024);
    this.pOff = M._malloc(4);
    this.lanes = {};
  }

  lane(d) {
    if (this.lanes[d]) return this.lanes[d];
    const { M, n } = this;
    const cfgBytes = this.data.cfg[d];
    const pCfg = M._malloc(cfgBytes.length);
    M.HEAPU8.set(cfgBytes, pCfg);
    const pState = M._malloc(this.stateSize);
    const gates = ["shared", "open"].map(() => {
      const p = M._malloc(GATE_BYTES);
      return p;
    });
    const L = { d, pCfg, pState, gates, pos: 0, checkpoints: new Map(),
      kflags: new Uint16Array(n), phase: new Uint16Array(n), amp: new Int32Array(n), dphi: new Int32Array(n),
      gshared: new Uint8Array(n), gopen: new Uint8Array(n) };
    this.initLane(L);
    this.lanes[d] = L;
    return L;
  }

  initGate(p) {
    const { M, man } = this;
    M.HEAPU8.fill(0, p, p + GATE_BYTES);
    const dv = new DataView(M.HEAPU8.buffer);
    dv.setInt32(p + GATE_OFF.mode, 1, true);              // PL_GATE_SHARED (the open lane uses an all-ones mask in the same mode)
    dv.setUint16(p + GATE_OFF.phi_target, man.phi_target, true);
    dv.setUint16(p + GATE_OFF.refractory_frac_q8, man.refractory_frac_q8, true);
    dv.setInt32(p + GATE_OFF.dphi_min_q8, man.dphi_min_q8, true);
    dv.setInt32(p + GATE_OFF.dphi_max_q8, man.dphi_max_q8, true);
    dv.setUint16(p + GATE_OFF.theta_tol, 65535, true);    // theta_tol, as gate_c.CGate defaults (unused in shared mode)
    dv.setUint16(p + GATE_OFF.aci_alpha_q16, 6554, true); // aci_alpha_q16 default
    this.M._pl_gate_init(p);
  }

  initLane(L) {
    const rc = this.M._pl_init(L.pState, L.pCfg);
    if (rc !== 0) throw new Error(`pl_init rejected the exported config (${rc})`);
    L.gates.forEach((p) => this.initGate(p));
    L.pos = 0;
  }

  snapshot(L) {
    const H = this.M.HEAPU8;
    return { pos: L.pos, state: H.slice(L.pState, L.pState + this.stateSize), gates: L.gates.map((p) => H.slice(p, p + GATE_BYTES)) };
  }

  restore(L, cp) {
    const H = this.M.HEAPU8;
    H.set(cp.state, L.pState);
    L.gates.forEach((p, i) => H.set(cp.gates[i], p));
    L.pos = cp.pos;
  }

  /** Process samples [L.pos, upTo) in 10 ms blocks; gate every sample with pl_gate_step (shared mask, and all-open). */
  advance(d, upTo) {
    const L = this.lane(d);
    const { M } = this;
    upTo = Math.min(upTo, this.n);
    const x = this.data.input, mask = this.data.mask;
    while (L.pos < upTo) {
      if (L.pos % CHECKPOINT_EVERY === 0 && !L.checkpoints.has(L.pos / CHECKPOINT_EVERY)) {
        L.checkpoints.set(L.pos / CHECKPOINT_EVERY, this.snapshot(L));
      }
      let nb = Math.min(BLOCK, upTo - L.pos);
      nb = Math.min(nb, CHECKPOINT_EVERY - (L.pos % CHECKPOINT_EVERY));
      M.HEAP32.set(x.subarray(L.pos, L.pos + nb), this.pX >> 2);
      M._pl_process_block(L.pState, this.pX, this.pOut, nb);
      const dv = new DataView(M.HEAPU8.buffer);
      for (let j = 0; j < nb; j++) {
        const i = L.pos + j, o = this.pOut + j * OUT_BYTES;
        const flags = dv.getUint16(o + OUT_OFF.flags, true), dphi = dv.getInt32(o + OUT_OFF.dphi_q8, true), phase = dv.getUint16(o + OUT_OFF.phase_act, true);
        L.kflags[i] = flags; L.phase[i] = phase; L.amp[i] = dv.getInt32(o + OUT_OFF.amp_q15, true); L.dphi[i] = dphi;
        const dq = (flags & (ABS_WARMUP | ABS_FCAST)) === 0 ? dphi : 0;   // pipeline.make_stream: invalid -> dphi = 0
        L.gshared[i] = this.gateStep(L.gates[0], phase, dq, mask[i]);
        L.gopen[i] = this.gateStep(L.gates[1], phase, dq, 1);
      }
      L.pos += nb;
    }
    return L;
  }

  gateStep(p, phase, dq, maskOpen) {
    const f = this.M._pl_gate_step(p, phase, dq, maskOpen, 0, this.pOff);
    if (f & FIRE) return (f & 127) | (new DataView(this.M.HEAPU8.buffer).getInt16(this.pOff, true) === 1 ? OFFSET_BIT : 0);
    return f & 127;
  }

  /** Deterministic re-run: restore the nearest 1 s checkpoint at or before `sample` and process forward to `upTo`. */
  rerun(d, sample, upTo) {
    const L = this.lane(d);
    const sec = Math.floor(sample / CHECKPOINT_EVERY);
    const cp = L.checkpoints.get(sec);
    if (cp) this.restore(L, cp); else this.initLane(L);
    return this.advance(d, upTo);
  }
}

/** Unpack a gate byte into (flags, fire_offset) as pl_gate_step returned them. */
export function unpackGate(b) {
  const fire = (b & FIRE) !== 0;
  return { flags: b & 127, offset: fire && (b & OFFSET_BIT) ? 1 : 0 };
}
