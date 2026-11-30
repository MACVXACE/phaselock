// The byte offsets core.js uses for pl_gate_t and pl_out_t equal offsetof() from the C header (compiled here), and ctypes agrees.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { ROOT } from "./helpers.mjs";
import { GATE_OFF, OUT_OFF, GATE_BYTES, OUT_BYTES } from "../../web/js/core.js";

const dir = fs.mkdtempSync(path.join(os.tmpdir(), "pl-layout-"));
const exe = path.join(dir, "layout");
const cc = spawnSync("cc", ["-std=c11", "-I", path.join(ROOT, "src", "kernel"), "-o", exe, path.join(ROOT, "tests", "web", "layout.c")], { encoding: "utf8" });
assert.equal(cc.status, 0, cc.stderr);
const C = JSON.parse(spawnSync(exe, { encoding: "utf8" }).stdout);

test("core.js GATE_OFF equals offsetof(pl_gate_t, ...) and sizes match", () => {
  assert.deepEqual(GATE_OFF, C.gate);
  assert.equal(GATE_BYTES, C.sizeof.gate);
});
test("core.js OUT_OFF equals offsetof(pl_out_t, ...) and sizes match", () => {
  assert.deepEqual(OUT_OFF, C.out);
  assert.equal(OUT_BYTES, C.sizeof.out);
});
test("ctypes field offsets agree with the C header", () => {
  const py = path.join(ROOT, ".venv", "bin", "python");
  const code = "import sys,json;sys.path.insert(0,'src/py');from phaselock import kernel as K;" +
    "print(json.dumps({'gate':{n:getattr(K.Gate,n).offset for n,_ in K.Gate._fields_},'out':{n:getattr(K.Out,n).offset for n,_ in K.Out._fields_}}))";
  const r = spawnSync(py, ["-c", code], { cwd: ROOT, encoding: "utf8" });
  assert.equal(r.status, 0, r.stderr);
  const P = JSON.parse(r.stdout);
  for (const k of Object.keys(C.gate)) assert.equal(P.gate[k], C.gate[k], `gate.${k}`);
  for (const k of Object.keys(C.out)) assert.equal(P.out[k], C.out[k], `out.${k}`);
});
