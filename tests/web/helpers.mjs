import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
export const WEB = path.join(ROOT, "web");
export const readJson = (p) => JSON.parse(fs.readFileSync(p, "utf8"));
export const CONFIRM = "20261129T193734Z_bf4a88f_80db4f10_test_confirm";
export const RECOMPUTE = "20261130T020530Z_edd623b_80db4f10_stats_recompute";
export const results = (run, f) => path.join(ROOT, "benchmarks", "results", run, f);

export function walk(dir, out = []) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) walk(p, out); else out.push(p);
  }
  return out;
}
