// node wasm_run.mjs cfg.bin in.bin out.bin : same contract as build/golden_tool, over the WASM build.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
const here = path.dirname(fileURLToPath(import.meta.url));
const mod = await import(pathToFileURL(path.join(here, "..", "..", "build", "phaselock.mjs")).href);
const M = await mod.default();
const [cfgPath, inPath, outPath] = process.argv.slice(2);
const cfg = fs.readFileSync(cfgPath), xin = fs.readFileSync(inPath);
const n = xin.length / 4;
const pCfg = M._malloc(cfg.length), pX = M._malloc(xin.length), pO = M._malloc(n * 20), pS = M._malloc(M._pl_state_size());
M.HEAPU8.set(cfg, pCfg); M.HEAPU8.set(xin, pX);
if (M._pl_init(pS, pCfg) !== 0) { console.error("pl_init failed"); process.exit(3); }
M._pl_process_block(pS, pX, pO, n);
const o = M.HEAPU8.subarray(pO, pO + n * 20), out = Buffer.alloc(n * 18);
for (let i = 0; i < n; i++) {
  const s = i * 20, d = i * 18;
  out.set(o.subarray(s, s + 6), d);          // flags, phase, offset
  out.set(o.subarray(s + 8, s + 20), d + 6); // amp, dphi, score (skip pad)
}
fs.writeFileSync(outPath, out);
console.log("wasm bytes", fs.statSync(path.join(here, "..", "..", "build", "phaselock.wasm")).size);
