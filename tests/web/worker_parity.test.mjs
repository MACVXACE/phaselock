// The worker's per-sample outputs (core.js Replayer over the WASM build, exactly as worker.js drives it) hash-match the ctypes build
// of the same C kernel and C gate for the same exported input and config.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { spawnSync } from "node:child_process";
import { ROOT, WEB, readJson } from "./helpers.mjs";
import createModule from "../../web/wasm/phaselock.mjs";
import { Replayer, sliceReplay, GATE_BYTES, OUT_BYTES, CHECKPOINT_EVERY } from "../../web/js/core.js";

const man = readJson(path.join(WEB, "data", "replay.json"));
const buf = fs.readFileSync(path.join(WEB, "data", "replay.bin"));
const ab = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
const M = await createModule();

function record(L, n) {
  const out = Buffer.alloc(n * 14), dv = new DataView(out.buffer, out.byteOffset, out.byteLength);
  for (let i = 0; i < n; i++) {
    const o = i * 14;
    dv.setUint16(o, L.kflags[i], true); dv.setUint16(o + 2, L.phase[i], true); dv.setInt32(o + 4, L.amp[i], true); dv.setInt32(o + 8, L.dphi[i], true);
    out[o + 12] = L.gshared[i]; out[o + 13] = L.gopen[i];
  }
  return out;
}
const sha = (b) => crypto.createHash("sha256").update(b).digest("hex");

const ref = (() => {
  const py = path.join(ROOT, ".venv", "bin", "python");
  const r = spawnSync(py, [path.join(ROOT, "tests", "web", "ref_hash.py")], { cwd: ROOT, encoding: "utf8", maxBuffer: 1 << 26 });
  assert.equal(r.status, 0, r.stderr);
  return JSON.parse(r.stdout);
})();

test("shipped wasm is the current build output", () => {
  const a = fs.readFileSync(path.join(WEB, "wasm", "phaselock.wasm")), b = fs.readFileSync(path.join(ROOT, "build", "phaselock.wasm"));
  assert.equal(sha(a), sha(b), "web/wasm is stale: run make web");
});

test("struct layout assumed by the browser matches ctypes", () => {
  assert.equal(ref.sizeof.Gate, GATE_BYTES);
  assert.equal(ref.sizeof.Out, OUT_BYTES);
  assert.equal(ref.sizeof.Config, man.index.cfg_d10.count);
  assert.equal(M._pl_state_size() > 0, true);
});

for (const d of man.d_acts_ms) {
  test(`D_act ${d} ms: worker per-sample outputs hash-match ctypes (kernel + shared and open gates), ${man.n_samples} samples`, () => {
    const R = new Replayer(M, man, sliceReplay(man, ab));
    const L = R.advance(d, man.n_samples);
    assert.equal(L.pos, man.n_samples);
    assert.equal(sha(record(L, man.n_samples)), ref.sha256[String(d)]);
  });
}

test("segmentation-independent and deterministic re-run from a 1 s checkpoint reproduces the stream", () => {
  const d = 10, n = man.n_samples;
  const R = new Replayer(M, man, sliceReplay(man, ab));
  let p = 0;
  while (p < n) { p = Math.min(n, p + 777); R.advance(d, p); }            // odd chunking, different from the 5-sample blocks
  const L = R.lanes[d];
  const first = sha(record(L, n));
  assert.equal(first, ref.sha256[String(d)]);
  const from = 60 * CHECKPOINT_EVERY + 123;                               // re-run from the nearest checkpoint, as on a latency change
  R.rerun(d, from, n);
  assert.equal(sha(record(L, n)), first);
});

test("the replay input is the pipeline's int32 stream and the config bytes are the frozen pl_config_t", () => {
  const data = sliceReplay(man, ab);
  assert.equal(data.input.length, man.n_samples);
  assert.equal(data.cfg[10].length, 2176);
  assert.equal(crypto.createHash("sha256").update(data.cfg[10]).digest("hex"), man.configs.d10.sha256);
  assert.equal(crypto.createHash("sha256").update(Buffer.from(ab)).digest("hex"), man.bin_sha256);
  assert.deepEqual(man.frozen_phaselock, { D: 2, L: 16, P: 9, half_bw: 2 });
});
