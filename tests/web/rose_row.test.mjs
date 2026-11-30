// The in-browser rose accumulator (circ.js RoseAcc over the live WASM + C gate stream) scores the replay subject at D_act 10 ms,
// shared gate, the way benchmarks per_subject.csv does, and so reproduces that subject's PHASELOCK row.
// Differences between the two scorers, all tiny: the rose reads GT2 phase as a uint16 binary angle (resolution 360/65536 = 0.0055 deg)
// at integer sample times, while pipeline.score_fires interpolates the unwrapped float GT2 phase; D_tot is a whole number of samples
// at 10 ms, so no fractional interpolation arises. Tolerance: 0.01 deg on the mean absolute error; the fire count must match exactly.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { WEB, readJson } from "./helpers.mjs";
import createModule from "../../web/wasm/phaselock.mjs";
import { Replayer, sliceReplay } from "../../web/js/core.js";
import { RoseAcc } from "../../web/js/circ.js";

const man = readJson(path.join(WEB, "data", "replay.json"));
const bench = readJson(path.join(WEB, "data", "benchmark.json"));
const buf = fs.readFileSync(path.join(WEB, "data", "replay.bin"));
const ab = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
const TOL_DEG = 0.01;

test("benchmark.json carries the replay subject's per_subject.csv rows", () => {
  assert.equal(bench.replay_subject, man.subject);
  for (const m of bench.methods) assert.ok(Number.isFinite(bench.replay_subject_rows[m].mean_abs_deg) && bench.replay_subject_rows[m].n_fired > 0, m);
});

test(`live PHASELOCK replay at D_act 10 ms, shared gate: mean |error| within ${TOL_DEG} deg and n fired equal to the per_subject.csv row`, async () => {
  const M = await createModule();
  const R = new Replayer(M, man, sliceReplay(man, ab));
  const L = R.advance(10, man.n_samples);
  const acc = new RoseAcc();
  acc.scan(L.gshared, sliceReplay(man, ab).gt2, man.n_samples, man.configs.d10.d_tot_samples, man.valid_start, man.valid_end);
  const row = bench.replay_subject_rows.PHASELOCK, st = acc.stats();
  assert.equal(acc.n, row.n_fired, "fired count");
  assert.ok(Math.abs(st.meanAbs - row.mean_abs_deg) < TOL_DEG, `live ${st.meanAbs} vs csv ${row.mean_abs_deg}`);
});
