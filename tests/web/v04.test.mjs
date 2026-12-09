// DESIGN v0.4 visual overhaul: the new main-view builders (verdict callouts, gating meter, tie marks, header OSF tag, audit-drawer
// provenance list) state the same numbers and disclosures as the results files, signs in words, every metric with a source.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { ROOT, WEB, readJson, results, RECOMPUTE } from "./helpers.mjs";
import * as R from "../../web/js/report.js";

const bench = readJson(path.join(WEB, "data", "benchmark.json"));
const pairwise = readJson(path.join(WEB, "data", "pairwise.json"));
const man = readJson(path.join(WEB, "data", "replay.json"));
const build = readJson(path.join(WEB, "data", "build.json"));
const hc = readJson(results(RECOMPUTE, "hypotheses_corrected.json"));
const T = (h) => R.plainText(h).replace(/&thinsp;|&nbsp;/g, " ");
const sha = (p) => crypto.createHash("sha256").update(fs.readFileSync(p)).digest("hex");
const tags = (text) => [...text.matchAll(/<[^<>]*data-metric[^<>]*>/g)].map((m) => m[0]);

test("web/data/pairwise.json is a byte-identical copy of the pairwise recompute results file", () => {
  const src = path.join(ROOT, "benchmarks", "results", R.PAIRWISE_RUN, "pairwise_corrected.json");
  assert.equal(sha(path.join(WEB, "data", "pairwise.json")), sha(src));
});

test("tie marks: adjacent ranks whose descriptive interval spans zero, primary cell only (ranks 1-2 and 4-5)", () => {
  const t = R.ties(bench, pairwise, 10, 0);
  assert.deepEqual(t.map((x) => x.ranks), [[1, 2], [4, 5]]);
  for (const x of t) assert.ok(x.lcb <= 0 && x.ucb >= 0);
  for (const [d, s] of [[0, 0], [20, 0], [10, 3]]) assert.deepEqual(R.ties(bench, pairwise, d, s), [], `no ties outside the primary cell (${d}/${s})`);
  assert.deepEqual(R.ties(bench, null, 10, 0), [], "no pairwise file: no ties");
  const note = T(R.tieNote(t));
  assert.match(note, /not a registered test/);
  assert.match(note, new RegExp(R.INTERVAL.replace(/[()]/g, "\\$&")));
  assert.ok(!/[-−]\d/.test(note), "tie note has no bare signed numbers");
});

test("verdict callouts: H1a and H1b numbers from hypotheses_corrected.json, sign in words, named interval", () => {
  const a = T(R.verdictCard("H1a", bench.hypotheses.H1a)), b = T(R.verdictCard("H1b", bench.hypotheses.H1b));
  assert.equal(bench.hypotheses.H1a.mean_diff, hc.H1a.mean_diff);
  assert.match(a, /^H1a\s*LOSS/);
  assert.match(a, /4\.2°\s*worse\s*Hodges–Lehmann/);
  assert.match(a, /4\.7°\s*worse\s*mean difference/);
  assert.match(a, /95% interval \(one-sided 97\.5% bounds\) 3\.5° to 5\.0° worse/);
  assert.match(a, /PHASELOCK better on 1 of 40 subjects/);
  assert.match(b, /^H1b\s*LOSS/);
  assert.match(b, /1\.2 pp\s*worse\s*more wrong-half-cycle pulses, own gate/);
  assert.match(b, /Forehead proxy channel, matched S1 count/);
  assert.match(b, /95% interval \(one-sided 97\.5% bounds\) 0\.4 pp to 2\.1 pp worse/);
  assert.ok(!/[-−]\d/.test(a + b), "no bare signed numbers");
  assert.ok(!/ better than/.test(a + b));
});

test("gating meter: matched-yield brackets, gain, headroom, top-3 spread and the oracle definition", () => {
  const m = T(R.gatingMeter(bench));
  assert.match(m, /PHASELOCK lane · 10 ms, σ 0 · matched yield ≈0\.34/);   // the meter names its cell (always the registered one)
  assert.match(m, /40\.0°.*31\.8°.*25\.8°/s);
  assert.match(m, /8\.2° gain/);
  assert.match(m, /6\.0° headroom/);
  assert.match(m, /2\.1° spread, top 3 estimators/);
  assert.match(R.gatingMeter(bench), /data-tip="Oracle: a gate that knows the true future amplitude/);   // the oracle term's own definition
  assert.match(m, /Every method shares this gate\. Gain and headroom both exceed the top-3 spread\./);   // takeaway only when the card's numbers support it
  assert.ok(bench.derived.amp_gate_vs_random_deg > bench.derived.top3_spread_deg && bench.derived.oracle_headroom_deg > bench.derived.top3_spread_deg);
  assert.ok(!/bracket/i.test(m), "no export jargon on the main view");
  assert.ok(Math.abs(bench.brackets.random - bench.gating.PHASELOCK.shared - bench.derived.amp_gate_vs_random_deg) < 1e-9);
});

test("header OSF tag and drawer provenance carry the erratum status; drawer shows full run ids and hashes", () => {
  assert.match(R.erratumShort(), /^erratum \d+ (pending|approved)/);
  assert.ok(R.osfTag(bench).includes(R.OSF_ERRATUM), "full status in the tag's title");
  assert.match(T(R.osfTag(bench)), /OSF 4r79m · erratum 1 approved/);
  const p = R.provenanceRows(bench, build, man);
  assert.ok(p.includes(R.OSF_ERRATUM));
  for (const v of [bench.provenance.confirm_run_id, bench.provenance.confirm_git_sha, bench.provenance.config_sha256, bench.provenance.recompute_run_id,
    R.PAIRWISE_RUN, build.wasm_sha256, build.src_kernel_sha256]) assert.ok(p.includes(v), v);
  assert.match(T(p), /No MCU, cycle or power figure exists/);
});

test("new builders: every data-metric carries a data-source that exists", () => {
  const html = [R.verdictCard("H1a", bench.hypotheses.H1a), R.verdictCard("H1b", bench.hypotheses.H1b), R.gatingMeter(bench), R.osfTag(bench),
    R.provenanceRows(bench, build, man), R.tieNote(R.ties(bench, pairwise, 10, 0)), R.leaderboardBody(bench, 10, 0, "c-ecHT")].join("");
  const ts = tags(html);
  assert.ok(ts.length > 20);
  for (const t of ts) {
    const src = /data-source="([^"]+)"/.exec(t);
    assert.ok(src, t);
    const [file, frag] = src[1].split("#");
    assert.ok(fs.existsSync(path.join(WEB, file)), file);
    if (file.endsWith("benchmark.json")) assert.ok(frag in bench, frag);
  }
});

test("leaderboard rows carry the method and mark the selected baseline; dots sit on the shared axis", () => {
  const body = R.leaderboardBody(bench, 10, 0, "ecHT");
  assert.match(body, /<tr data-method="PHASELOCK" class="ours"[^>]*>/);
  assert.match(body, /<tr data-method="ecHT" class="base"[^>]*>/);
  for (const m of bench.methods) assert.match(body, new RegExp(`<tr data-method="${m}"[^>]*data-tip="${m}: [^"]+"`), `${m} carries its provenance note`);
  const [lo, hi] = R.lbDomain(bench);
  for (const cell of Object.values(bench.leaderboard)) for (const r of Object.values(cell)) assert.ok(r.mean_abs_deg >= lo && r.mean_abs_deg <= hi);
});

test("the replay starts on load (opt out with ?autoplay=0); the audit drawer holds every disclosure section", () => {
  const main = fs.readFileSync(path.join(WEB, "js", "main.js"), "utf8"), html = fs.readFileSync(path.join(WEB, "index.html"), "utf8");
  assert.match(main, /const AUTOPLAY = params\.get\("autoplay"\) !== "0";/);
  for (const id of ["a-runs", "a-hyp", "a-notes", "a-gating", "a-latency", "a-live", "a-data"]) assert.match(html, new RegExp(`<section id="${id}"`));
  assert.match(html, /<dialog id="audit" class="drawer"/);
});

test("leaderboard note follows the benchmark cell: tie legend, 0 ms caveat, latency and jitter costs from derived", () => {
  const t = R.ties(bench, pairwise, 10, 0), D = bench.derived;
  assert.match(T(R.leaderboardNote(bench, 10, 0, t)), /^TIE pairwise interval spans zero \(descriptive\)/);
  assert.match(T(R.leaderboardNote(bench, 10, 0, t, false)), /Tie marks unavailable/);
  assert.ok(D.phaselock_err_0ms_minus_10ms_deg > 0);
  assert.match(T(R.leaderboardNote(bench, 0, 0, [])), /At 0 ms PHASELOCK alone gets worse \(all tuned at 10 ms\)/);
  assert.match(T(R.leaderboardNote(bench, 0, 3, [])), new RegExp(`PHASELOCK alone gets worse \\(all tuned at 10 ms\\); σ 3 ms adds ${R.fmt(D.jitter_cost_10ms_deg_min, 1)}–${R.fmt(D.jitter_cost_10ms_deg_max, 1)}°`));
  assert.match(T(R.leaderboardNote(bench, 20, 3, [])), /0→20 ms adds .* \(six baselines\); σ 3 ms adds .* \(all methods\)/);
  assert.match(T(R.leaderboardNote(bench, 20, 0, [])), new RegExp(`0→20 ms adds ${R.fmt(D.latency_cost_0_to_20ms_deg_min, 1)}–${R.fmt(D.latency_cost_0_to_20ms_deg_max, 1)}° error to the six baselines \\(yield not matched\\)`));
  assert.match(T(R.leaderboardNote(bench, 10, 3, [])), new RegExp(`Jitter σ 3 ms adds ${R.fmt(D.jitter_cost_10ms_deg_min, 1)}–${R.fmt(D.jitter_cost_10ms_deg_max, 1)}° error at 10 ms \\(all methods\\)`));
  for (const [d, s] of [[10, 0], [0, 0], [20, 0], [10, 3]]) {
    const h = R.leaderboardNote(bench, d, s, d === 10 && s === 0 ? t : []);
    assert.ok(!/[-−]\d/.test(T(h)), "no bare signed numbers");
    for (const tag of tags(h)) assert.match(tag, /data-source="data\/benchmark\.json#derived"/);
  }
});

test("source origins name the real results files (export_demo.py mapping)", () => {
  const P = bench.provenance.sources;
  assert.match(R.sourceOrigin(bench, "data/benchmark.json#leaderboard"), new RegExp(P.leaderboard.replace(/[.]/g, "\\.")));
  assert.equal(R.sourceOrigin(bench, "data/benchmark.json#hypotheses"), P.hypotheses);
  assert.match(R.sourceOrigin(bench, "data/benchmark.json#brackets"), /always_reported\.json/);
  assert.match(R.sourceOrigin(bench, "data/benchmark.json#grid_edge"), /frozen\.json/);
  assert.match(R.sourceOrigin(bench, "data/pairwise.json"), new RegExp(R.PAIRWISE_RUN));
  assert.match(R.sourceOrigin(bench, "data/replay.json#live"), /computed now in this browser/);
});

test("per-number source list: grouped by data-source, each origin stated once, every value listed", () => {
  const items = [
    { panel: "Leaderboard", label: "PHASELOCK error", value: "31.78", source: "data/benchmark.json#leaderboard" },
    { panel: "Leaderboard", label: "c-ecHT error", value: "27.10", source: "data/benchmark.json#leaderboard" },
    { panel: "Verdicts", label: "H1a HL", value: "4.2", source: "data/benchmark.json#hypotheses" },
  ];
  const h = R.sourceList(bench, items);
  assert.equal((h.match(/class="src-g"/g) || []).length, 2, "one group per data-source");
  for (const s of ["data/benchmark.json#leaderboard", "data/benchmark.json#hypotheses"]) {
    assert.equal(h.split(`<span class="mono">${s}</span>`).length - 1, 1, `${s} named once`);
    assert.ok(T(h).includes(R.plainText(R.sourceOrigin(bench, s)).replace(/&thinsp;|&nbsp;/g, " ")), `${s} origin stated`);
  }
  for (const it of items) assert.ok(h.includes(`<td class="v">${it.value}</td>`), it.value);
  assert.match(R.sourceList(bench, [{ ...items[0], metric: "err_PHASELOCK" }]), /<td class="v" data-m="err_PHASELOCK">31\.78<\/td>/, "rows keep their metric so live values can be refreshed");
});
