// Every [data-metric] carries a data-source that points at a shipped results-derived file; static templates and rendered builders.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { WEB, walk, readJson } from "./helpers.mjs";
import * as R from "../../web/js/report.js";

const bench = readJson(path.join(WEB, "data", "benchmark.json"));
const tags = (text) => [...text.matchAll(/<[^<>]*data-metric[^<>]*>/g)].map((m) => m[0]);

test("static scan: every tag with data-metric in index.html and js templates has data-source", () => {
  const files = [path.join(WEB, "index.html"), ...walk(path.join(WEB, "js")).filter((f) => f.endsWith(".js"))];
  let n = 0;
  for (const f of files) for (const t of tags(fs.readFileSync(f, "utf8"))) { n++; assert.match(t, /data-source="[^"]+"/, `${path.basename(f)}: ${t}`); }
  assert.ok(n >= 10, `only ${n} metric tags found`);
  assert.deepEqual(tags('<span data-metric="x">1</span>').filter((t) => !/data-source/.test(t)).length, 1, "checker detects a missing data-source");
});

test("no script sets data-metric without data-source through setAttribute", () => {
  for (const f of walk(path.join(WEB, "js"))) {
    const t = fs.readFileSync(f, "utf8");
    assert.equal((t.match(/setAttribute\(["']data-metric/g) || []).length, 0, f);
  }
});

function check(html, label, allowEmpty = false) {
  const ts = tags(html);
  assert.ok(allowEmpty || ts.length > 0, label);
  for (const t of ts) {
    const src = /data-source="([^"]+)"/.exec(t);
    assert.ok(src, `${label}: ${t}`);
    const [file, frag] = src[1].split("#");
    assert.ok(fs.existsSync(path.join(WEB, file)), `${label}: ${file} does not exist`);
    if (file.endsWith("benchmark.json")) assert.ok(frag in bench, `${label}: no key ${frag} in benchmark.json`);
  }
}

test("rendered builders: all metrics carry a source that exists", () => {
  for (const d of [0, 10, 20]) for (const s of [0, 1, 3]) check(R.leaderboardBody(bench, d, s), `leaderboard ${d}/${s}`, s === 1);   // sigma 1 ms: no benchmark cell, dashes only
  check(R.h1Line("H1a", bench.hypotheses.H1a), "H1a");
  check(R.h1Line("H1b", bench.hypotheses.H1b), "H1b");
  check(R.provenanceFooter(bench), "provenance");
  check(R.gatingSvg(bench), "gating svg");
  check(R.gatingTable(bench), "gating table");
  check(R.subjectTable(bench, "c-ecHT", "sub-36"), "subject table");
});

test("provenance carries run ids, git sha, config hash and the OSF id", () => {
  const p = bench.provenance;
  assert.equal(p.osf_id, "4r79m");
  assert.match(p.confirm_run_id, /_test_confirm$/);
  assert.match(p.confirm_git_sha, /^[0-9a-f]{40}$/);
  assert.match(p.config_sha256, /^[0-9a-f]{64}$/);
  assert.match(p.recompute_run_id, /stats_recompute$/);
});
