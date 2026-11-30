// Leaderboard order and numbers equal the benchmark results; H1 lines state the sign in words.
import test from "node:test";
import assert from "node:assert/strict";
import { readJson, results, WEB, CONFIRM, RECOMPUTE } from "./helpers.mjs";
import path from "node:path";
import { rankRows, leaderboardBody, h1Line, plainText, phaselockRank, fmt, pct } from "../../web/js/report.js";

const bench = readJson(path.join(WEB, "data", "benchmark.json"));
const ar = readJson(results(CONFIRM, "always_reported.json"));
const hc = readJson(results(RECOMPUTE, "hypotheses_corrected.json"));

function parseBody(html) {
  return [...html.matchAll(/<tr[^>]*>(.*?)<\/tr>/gs)].map((m) => {
    const metrics = {};
    for (const c of m[1].matchAll(/data-metric="([^"]+)"[^>]*>([^<]*)</g)) metrics[c[1]] = c[2];
    return { method: /<th scope="row">([^<]*)/.exec(m[1])[1].trim(), metrics };
  });
}

for (const d of [0, 10, 20]) {
  for (const s of [0, 3]) {
    test(`leaderboard D_act ${d} ms, sigma ${s} ms: order and numbers equal always_reported.json`, () => {
      const src = ar.d_act_sweep_x_jitter[`d_act=${d}ms,sigma=${s}ms`].methods;
      const expected = Object.keys(src).sort((a, b) => src[a].mean_abs_deg - src[b].mean_abs_deg);
      const rows = rankRows(bench, d, s);
      assert.deepEqual(rows.map((r) => r.method), expected);
      const html = parseBody(leaderboardBody(bench, d, s));
      assert.deepEqual(html.map((r) => r.method), expected);
      html.forEach((r, i) => {
        const m = r.method;
        assert.equal(r.metrics[`rank_${m}`], String(i + 1));
        assert.equal(r.metrics[`err_${m}`], fmt(src[m].mean_abs_deg, 2));
        assert.equal(r.metrics[`yield_${m}`], fmt(src[m].yield_mean, 3));
        if (d === 10 && s === 0) {
          const pm = ar.method_means_primary_cell[m];
          assert.equal(r.metrics[`err_${m}`], fmt(pm.mean_abs_deg, 2));
          assert.equal(r.metrics[`wrong_half_${m}`], pct(pm.wrong_half_rate, 1));
        }
      });
    });
  }
}

test("PHASELOCK is one row at its measured rank (5 of 7 at the registered cell)", () => {
  assert.equal(phaselockRank(bench, 10, 0), 5);
  assert.equal(rankRows(bench, 10, 0).length, 7);
});

test("a sigma without a benchmark cell renders dashes, not numbers", () => {
  assert.equal(rankRows(bench, 10, 1), null);
  const html = leaderboardBody(bench, 10, 1);
  assert.ok(!/\d\.\d/.test(plainText(html)));
});

test("H1a / H1b lines use the corrected bounds and state the sign in words", () => {
  const a = plainText(h1Line("H1a", bench.hypotheses.H1a)), b = plainText(h1Line("H1b", bench.hypotheses.H1b, bench.h1b_yield));
  for (const k of ["H1a", "H1b"]) {
    for (const f of ["hl", "lcb", "ucb", "n_positive", "flag"]) assert.equal(bench.hypotheses[k][f], hc[k][f], `${k}.${f}`);
  }
  assert.match(a, /^H1a LOSS PHASELOCK 4\.2° worse than c-ecHT \(HL estimate;/);
  assert.match(a, /95% interval \(one-sided 97\.5% bounds\) 3\.5° to 5\.0° worse/);
  assert.match(a, /PHASELOCK better on 1 of 40 subjects/);
  assert.ok(!/ better than/.test(a));
  assert.ok(!/\b97\.5% bounds [0-9]/.test(a + b), "an interval is never called plain 97.5% bounds");
  assert.match(b, /^H1b LOSS /);
  assert.match(b, /1\.2 pp worse than the shared amplitude gate/);
  assert.match(b, /95% interval \(one-sided 97\.5% bounds\) 0\.4 pp to 2\.1 pp worse/);
  assert.match(b, /\(forehead proxy channel, matched S1 trigger count\)/);
  assert.match(b, new RegExp(`S3 yield, own gate ${bench.h1b_yield.own.toFixed(3)} vs shared gate ${bench.h1b_yield.shared.toFixed(3)}`));
  assert.match(b, /Own gate better on 10 of 40 subjects/);
  assert.ok(!/[-−]\d/.test(a + b), "no bare signed numbers");
});

test("sign phrasing is driven by the data (positive, negative, spanning zero)", () => {
  const base = { n: 40, n_positive: 30, flag: "WIN", unit: "deg" };
  assert.match(plainText(h1Line("H1a", { ...base, hl: 3, lcb: 1, ucb: 5 })), /3\.0° better than c-ecHT .* 1\.0° to 5\.0° better/);
  assert.match(plainText(h1Line("H1a", { ...base, hl: -3, lcb: -5, ucb: -1 })), /3\.0° worse than c-ecHT .* 1\.0° to 5\.0° worse/);
  assert.match(plainText(h1Line("H1a", { ...base, hl: 0.5, lcb: -1, ucb: 2, flag: "TIE" })), /1\.0° worse to 2\.0° better/);
  assert.match(plainText(h1Line("H1b", { ...base, unit: "pp", hl: 2, lcb: 1, ucb: 3 })), /2\.0 pp better than the shared amplitude gate/);
});
