// Trigger -> rose wedge: the helper the UI uses to link a raster trigger to its rose wedge (circ.js fireErr + binOf) must put every
// scored trigger in the same wedge RoseAcc counts it in, on the real replay lanes, and must skip non-fires and unscored actuations.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { WEB, readJson } from "./helpers.mjs";
import { sliceReplay, FIRE, OFFSET_BIT } from "../../web/js/core.js";
import { RoseAcc, fireErr, binOf, errDeg, BINS } from "../../web/js/circ.js";

const man = readJson(path.join(WEB, "data", "replay.json"));
const buf = fs.readFileSync(path.join(WEB, "data", "replay.bin"));
const data = sliceReplay(man, buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength));

test("fireErr + binOf reproduce RoseAcc's wedge counts on every precomputed baseline lane at every latency", () => {
  let lanes = 0;
  for (const [key, bytes] of Object.entries(data.lane)) {
    const d = Number(key.split("|")[1]), dTot = man.configs[`d${d}`].d_tot_samples;
    const acc = new RoseAcc(), counts = new Int32Array(BINS);
    acc.scan(bytes, data.gt2, man.n_samples, dTot, man.valid_start, man.valid_end);
    for (let i = 0; i < man.n_samples; i++) { const e = fireErr(bytes, data.gt2, i, dTot, man.valid_start, man.valid_end); if (e !== null) counts[binOf(e)]++; }
    assert.deepEqual([...counts], [...acc.counts], key);
    assert.ok(acc.n > 0, `${key} has scored triggers`);
    lanes++;
  }
  assert.ok(lanes >= 6, "expected the baseline lanes to be present");
});

test("fireErr: null for a non-fire and outside the scored window; the offset bit adds one sample", () => {
  const gt2 = new Uint16Array(10).map((_, i) => i * 4096), lane = new Uint8Array(10);
  assert.equal(fireErr(lane, gt2, 2, 1, 0, 10), null, "no fire");
  lane[2] = FIRE;
  assert.equal(fireErr(lane, gt2, 2, 1, 0, 10), errDeg(gt2[3]));
  lane[2] = FIRE | OFFSET_BIT;
  assert.equal(fireErr(lane, gt2, 2, 1, 0, 10), errDeg(gt2[4]));
  assert.equal(fireErr(lane, gt2, 2, 1, 5, 10), null, "actuation before the scored window");
  assert.equal(fireErr(lane, gt2, 2, 1, 0, 4), null, "actuation at the window end (exclusive)");
});
