// Jury fix list: the UI text agrees with the benchmark data and the README findings; derived values are recomputed from the results files.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { ROOT, WEB, readJson, results, CONFIRM } from "./helpers.mjs";
import * as R from "../../web/js/report.js";

const bench = readJson(path.join(WEB, "data", "benchmark.json"));
const ar = readJson(results(CONFIRM, "always_reported.json"));
const frozen = readJson(path.join(ROOT, "benchmarks", "configs", "frozen.json"));
const html = fs.readFileSync(path.join(WEB, "index.html"), "utf8");
const js = ["main.js", "report.js", "draw.js"].map((f) => fs.readFileSync(path.join(WEB, "js", f), "utf8")).join("\n");
const T = (h) => R.plainText(h);
const BASELINES = bench.baselines;
const cell = (d, s, m) => ar.d_act_sweep_x_jitter[`d_act=${d}ms,sigma=${s}ms`].methods[m].mean_abs_deg;

test("latency cost is over the six baselines only (PHASELOCK excluded) and equals always_reported.json", () => {
  const lat = BASELINES.map((m) => cell(20, 0, m) - cell(0, 0, m));
  assert.equal(BASELINES.length, 6);
  assert.ok(!BASELINES.includes("PHASELOCK"));
  assert.ok(Math.abs(bench.derived.latency_cost_0_to_20ms_deg_min - Math.min(...lat)) < 1e-9);
  assert.ok(Math.abs(bench.derived.latency_cost_0_to_20ms_deg_max - Math.max(...lat)) < 1e-9);
  const jit = bench.methods.map((m) => cell(10, 3, m) - cell(10, 0, m));
  assert.ok(Math.abs(bench.derived.jitter_cost_10ms_deg_min - Math.min(...jit)) < 1e-9);
  assert.ok(Math.abs(bench.derived.jitter_cost_10ms_deg_max - Math.max(...jit)) < 1e-9);
  const line = T(R.latencyLine(bench));
  assert.match(line, /Six baselines, 0 to 20 ms: \+4\.0.6\.7° error, yield not matched/);
  assert.match(line, new RegExp(`Jitter σ 3 ms at 10 ms: \\+${R.fmt(bench.derived.jitter_cost_10ms_deg_min, 1)}.${R.fmt(bench.derived.jitter_cost_10ms_deg_max, 1)}°`));
});

test("matched-yield derived values equal the bracket numbers in always_reported.json", () => {
  const b = ar.brackets_mean_abs_deg.PHASELOCK;
  assert.ok(Math.abs(bench.derived.amp_gate_vs_random_deg - (b.bracket_random - b.primary)) < 1e-9);
  assert.ok(Math.abs(bench.derived.oracle_headroom_deg - (b.primary - b.bracket_oracle)) < 1e-9);
  assert.ok(Math.abs(bench.derived.matched_yield - (b.yield_bracket_random + b.yield_primary + b.yield_bracket_oracle) / 3) < 1e-9);
  assert.ok(bench.derived.amp_gate_vs_random_deg > bench.derived.top3_spread_deg && bench.derived.oracle_headroom_deg > bench.derived.top3_spread_deg);
});

test("gating notes: yield cost, bracket labels at matched yield, oracle definition, matched statement, legend", () => {
  const t = T(R.gatingNotes(bench));
  assert.match(t, /but also cuts yield \(c-ecHT 0\.74 → 0\.40\)/);
  assert.match(t, /PHASELOCK · matched yield ≈0\.34: random 40\.0° \/ amplitude gate 31\.8° \/ oracle 25\.8°/);
  assert.match(t, /Oracle = gate knowing the true future amplitude/);
  assert.match(t, /amplitude gate is 8\.2° better than chance, with 6\.0° oracle headroom; both exceed the 2\.1° spread among the top three estimators/);
  assert.match(t, /open circle = all-open/);
  assert.match(t, /filled square = shared gate/);
  assert.ok(!/worth more than the choice/.test(t + html + js));
});

test("footnotes: grid-edge and no-blanking statements; no 'tuned at 10 ms' footnote claiming PHASELOCK alone", () => {
  const f = R.footnotes(bench).map(T).join("\n");
  assert.match(f, /Most methods, PHASELOCK included, sit at tuning-grid edges; direction of any bias unknown\./);
  assert.match(f, /No stimulation artifact or blanking simulated\./);
  assert.match(f, /PHASELOCK alone gets worse at 0 ms; all methods were tuned at 10 ms; cause not investigated\./);
  assert.ok(!/PHASELOCK was tuned at 10 ms/.test(f + js + html));
  assert.ok(!/lower bounds/.test(f));
});

test("grid-edge marks come from frozen.json (PHASELOCK included, ETP not)", () => {
  assert.deepEqual(bench.grid_edge, frozen.tuning.edge_of_grid);
  const body = R.leaderboardBody(bench, 10, 0);
  const row = (m) => new RegExp(`<tr[^>]*>(?:(?!</tr>).)*<th scope="row">${m}\\b(?:(?!</tr>).)*</tr>`, "s").exec(body)[0];
  for (const m of bench.methods) assert.equal(/class="edge"/.test(row(m)), frozen.tuning.edge_of_grid[m].length > 0, m);
  assert.ok(/class="edge"/.test(row("PHASELOCK")));
});

test("method-neutral title, OURS tag, headline reads PHASELOCK: rank of 7, no THIS REPO", () => {
  assert.match(html, /<title>Causal alpha-trough trigger benchmark · 7 methods<\/title>/);
  assert.match(html, /<h1>Causal alpha-trough trigger benchmark &middot; 7 methods<\/h1>/);
  assert.equal(bench.methods.length, 7);
  assert.ok(!/THIS REPO/.test(html + js));
  assert.match(R.leaderboardBody(bench, 10, 0), /<span class="tag">OURS<\/span>/);
  assert.match(html, /id="hl-name">PHASELOCK:</);
});

test("scope: 2 s sweep in the aria-label; the dotted trace is described as a sinusoid, not the AR forecast", () => {
  assert.match(html, /aria-label="Scope: 2 second sweep/);
  assert.ok(!/10 second sweep/.test(html));
  assert.match(js, /a sinusoid at the tracked frequency, not the AR forecast/);
});

test("CMP segment is the 1-sample scoring convention, never labelled HOST; no sigma = 1 ms stop", () => {
  assert.match(html, /CMP 1 sample \(convention\)/);
  assert.ok(!/CMP\(HOST\)/.test(html + js));
  assert.deepEqual(bench.sigmas_ms, [0, 3]);
  assert.ok(!/\[0, 1, 3\]/.test(js));
});

test("build.json: wasm sha256 equals the shipped wasm; src/kernel hash equals the files", () => {
  const b = readJson(path.join(WEB, "data", "build.json"));
  const sha = (x) => crypto.createHash("sha256").update(x).digest("hex");
  assert.equal(b.wasm_sha256, sha(fs.readFileSync(path.join(WEB, "wasm", "phaselock.wasm"))));
  const h = crypto.createHash("sha256");
  const dir = path.join(ROOT, "src", "kernel");
  for (const f of fs.readdirSync(dir).sort()) h.update(Buffer.concat([Buffer.from(f), Buffer.from([0]), fs.readFileSync(path.join(dir, f)), Buffer.from([0])]));
  assert.equal(b.src_kernel_sha256, h.digest("hex"));
});

test("interval wording: every [lcb, ucb] display is named 95% interval (one-sided 97.5% bounds)", () => {
  assert.equal(R.INTERVAL, "95% interval (one-sided 97.5% bounds)");
  assert.ok(!/97\.5% bounds \$\{bounds\}/.test(js));
});

test("every on-screen OSF citation carries the erratum status (Gate 5 jury)", async () => {
  const { OSF_ERRATUM, provenanceFooter } = await import("../../web/js/report.js");
  const { readFileSync } = await import("node:fs");
  const assert = (await import("node:assert/strict")).default;
  assert.match(OSF_ERRATUM, /erratum .*(pending|approved)/);
  const bench = JSON.parse(readFileSync(new URL("../../web/data/benchmark.json", import.meta.url), "utf8"));
  assert.ok(provenanceFooter(bench).includes(OSF_ERRATUM));
  const main = readFileSync(new URL("../../web/js/main.js", import.meta.url), "utf8");
  for (const line of main.split("\n").filter((l) => /`OSF /.test(l))) assert.ok(line.includes("OSF_ERRATUM"), line);
});
