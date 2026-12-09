// Registration status, docs/GATE_LOG.md (W4-1): update this string when OSF approves the erratum.
export const OSF_ERRATUM = "erratum 1 approved 2026-11-30";
// Pure view builders for the BENCHMARK-class panels: leaderboard, H1a/H1b lines, gating effect, data tables.
// Every number is read from data/benchmark.json (exported from benchmarks/results/*). Builders return HTML/SVG strings so that
// the Node tests can check them without a DOM. Every numeric element carries data-metric and data-source.

export const SRC = {
  leaderboard: "data/benchmark.json#leaderboard",
  hypotheses: "data/benchmark.json#hypotheses",
  gating: "data/benchmark.json#gating",
  brackets: "data/benchmark.json#brackets",
  provenance: "data/benchmark.json#provenance",
  perSubject: "data/benchmark.json#per_subject",
  derived: "data/benchmark.json#derived",
  h1bYield: "data/benchmark.json#h1b_yield",
  gridEdge: "data/benchmark.json#grid_edge",
  subjectRows: "data/benchmark.json#replay_subject_rows",
  replay: "data/replay.json",
  pairwise: "data/pairwise.json",   // verbatim copy of benchmarks/results/*_pairwise_recompute/pairwise_corrected.json (descriptive)
};

/** The registered primary cell (D_act 10 ms, sigma 0 ms): the only cell the per-subject and pairwise files describe. */
export const PRIMARY = { d: 10, s: 0 };

/** Short erratum status for the header tag, derived from OSF_ERRATUM so the two never disagree. */
export const erratumShort = () => OSF_ERRATUM.replace(/ (?:submitted \d{4}-\d{2}-\d{2}, pending OSF approval|approved \d{4}-\d{2}-\d{2})$/, m => m.includes("approved") ? " approved" : " pending");

/** Header tag: OSF id with its erratum status (the full status string is the title). */
export function osfTag(bench) {
  return `<span class="term" tabindex="0" data-tip="Pre-registered on the Open Science Framework (OSF) before the held-out test was run. Registration status: ${esc(OSF_ERRATUM)}.">Pre-registered</span><span class="pre-dot"> &middot;</span> OSF ${num("osf_id", SRC.provenance, bench.provenance.osf_id)} <span class="erratum" title="${esc(OSF_ERRATUM)}">&middot; ${esc(erratumShort())}</span>`;
}

/** Shared degree axis for the leaderboard dots: every benchmark cell fits, so a latency change moves dots, never the axis. */
export function lbDomain(bench) {
  const v = Object.values(bench.leaderboard).flatMap((c) => Object.values(c).map((r) => r.mean_abs_deg)).filter(Number.isFinite);
  return [Math.floor(Math.min(...v) / 5) * 5, Math.ceil(Math.max(...v) / 5) * 5];
}

/** Axis labels for the leaderboard track header. */
export function lbAxis(bench) {
  const [lo, hi] = lbDomain(bench);
  let s = "";
  for (let v = lo; v <= hi; v += 5) {
    const x = (((v - lo) / (hi - lo)) * 100).toFixed(2);
    s += v % 10 === 0 ? `<span style="left:${x}%">${v}&deg;</span>` : `<span class="minor" style="left:${x}%"></span>`;
  }
  return `<span class="axis" aria-hidden="true">${s}</span>`;
}

export const DASH = "—";
export const fmt = (v, digits = 1) => (v === null || v === undefined || Number.isNaN(v) ? DASH : Number(v).toFixed(digits));
export const pct = (v, digits = 1) => (v === null || v === undefined || Number.isNaN(v) ? DASH : (100 * v).toFixed(digits));
const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

/** Number element with its metric name and source. */
export function num(metric, source, text) {
  return `<span class="num" data-metric="${esc(metric)}" data-source="${esc(source)}">${esc(text)}</span>`;
}

export const cellKey = (d, s) => `d${d}_s${s}`;

/** Rows sorted ascending by held-out mean circular error. Returns null when the benchmark has no cell for (d, sigma). */
export function rankRows(bench, d, sigma) {
  const cell = bench.leaderboard[cellKey(d, sigma)];
  if (!cell) return null;
  const order = bench.methods;
  const rows = order.map((m) => ({ method: m, ...cell[m] }));
  rows.sort((a, b) => a.mean_abs_deg - b.mean_abs_deg || order.indexOf(a.method) - order.indexOf(b.method));
  return rows.map((r, i) => ({ rank: i + 1, ...r }));
}

export function phaselockRank(bench, d, sigma) {
  const rows = rankRows(bench, d, sigma);
  return rows ? rows.find((r) => r.method === "PHASELOCK").rank : null;
}

/** Grid-edge mark (text, not colour): methods with at least one tuned parameter at the edge of its pre-registered grid (frozen.json). */
export function edgeMark(bench, method) {
  const e = (bench.grid_edge || {})[method] || [];
  if (!e.length) return "";
  return ` <span class="edge" tabindex="0" data-tip="Tuned at an edge of its pre-registered grid (${esc(e.join(", "))}); direction of any bias unknown.">&dagger;<span class="visually-hidden"> tuned at a tuning-grid edge: ${esc(e.join(", "))}</span></span>`;
}

/** Where each method's code comes from (README, held-out result table and Data and licences). */
export const METHOD_NOTES = {
  PHASELOCK: "PHASELOCK: this repository's fixed-point C11 kernel (OURS), run live here in WebAssembly.",
  "c-ecHT": "c-ecHT: calibrated ecHT, the authors' official code at commit 75cc65b (the H1a comparator).",
  ecHT: "ecHT: meegkit 0.2.0 implementation.",
  "Burg-AR": "Burg-AR: reimplemented from the paper text (arXiv:2611.05374).",
  "phastimate-AR": "phastimate-AR: Python port of the MATLAB original, not numerically validated against it.",
  Fourier: "Fourier: Python port from CL-phase, not numerically validated against the original.",
  ETP: "ETP: Python port from CL-phase with its published settings, not numerically validated against the original.",
};

/** Methods in held-out rank order at the registered cell. */
export const rankOrder = (bench) => (rankRows(bench, PRIMARY.d, PRIMARY.s) || bench.methods.map((method) => ({ method }))).map((r) => r.method);

/** Leaderboard rows. Optional `baseline` marks the baseline lane shown in the live replay (cobalt dot); the track cell draws each
 *  mean error as a dot on the shared degree axis (lbDomain). Numbers stay in their own cells, each with data-metric and data-source. */
export function leaderboardBody(bench, d, sigma, baseline = null) {
  const rows = rankRows(bench, d, sigma);
  const S = SRC.leaderboard;
  const [lo, hi] = lbDomain(bench);
  const cls = (m) => (m === "PHASELOCK" ? ' class="ours"' : m === baseline ? ' class="base"' : "");
  if (!rows) {
    return bench.methods.map((m) => `<tr data-method="${esc(m)}"${cls(m)}><td>${DASH}</td><th scope="row">${esc(m)}</th><td class="track" aria-hidden="true"></td><td>${DASH}</td><td>${DASH}</td><td>${DASH}</td></tr>`).join("");
  }
  return rows.map((r) => {
    const ours = r.method === "PHASELOCK";
    const x = Math.max(0, Math.min(100, ((r.mean_abs_deg - lo) / (hi - lo)) * 100)).toFixed(2);
    // PHASELOCK is one row at its measured rank: marked by a text tag, a tint and a larger dot, never by position or colour alone.
    return `<tr data-method="${esc(r.method)}"${cls(r.method)} data-tip="${esc(METHOD_NOTES[r.method] || r.method)}">` +
      `<td>${num(`rank_${r.method}`, S, String(r.rank))}</td>` +
      `<th scope="row">${esc(r.method)}${ours ? ' <span class="tag">OURS</span>' : ""}${edgeMark(bench, r.method)}</th>` +
      `<td class="track" aria-hidden="true"><span class="trk" style="--x:${x}%"><span class="dot"></span></span></td>` +
      `<td>${num(`err_${r.method}`, S, fmt(r.mean_abs_deg, 2))}</td>` +
      `<td>${num(`yield_${r.method}`, S, fmt(r.yield, 3))}</td>` +
      `<td>${num(`wrong_half_${r.method}`, S, pct(r.wrong_half_rate, 1))}</td></tr>`;
  }).join("");
}

export const INTERVAL = "95% interval (one-sided 97.5% bounds)";

/** Interval phrase from the HL bounds of a contrast whose positive side is "PHASELOCK better". */
export function boundsWords(lcb, ucb, unit, S, tag) {
  const u = unit === "deg" ? "°" : " pp";
  if (ucb < 0) return `${num(`${tag}_lo`, S, fmt(-ucb, 1))}${u} to ${num(`${tag}_hi`, S, fmt(-lcb, 1))}${u} worse`;
  if (lcb > 0) return `${num(`${tag}_lo`, S, fmt(lcb, 1))}${u} to ${num(`${tag}_hi`, S, fmt(ucb, 1))}${u} better`;
  return `${num(`${tag}_lo`, S, fmt(-lcb, 1))}${u} worse to ${num(`${tag}_hi`, S, fmt(ucb, 1))}${u} better`;
}

/** H1a / H1b result line with the sign in words. h = benchmark.hypotheses[id] (corrected bounds). */
export function h1Line(id, h, h1bYield) {
  const S = SRC.hypotheses, t = id.toLowerCase();
  const dir = h.hl < 0 ? "worse" : h.hl > 0 ? "better" : "no different";
  const u = h.unit === "deg" ? "°" : " pp";
  const bounds = boundsWords(h.lcb, h.ucb, h.unit, S, `${t}_bounds`);
  const flag = `<strong class="flag" data-metric="${t}_flag" data-source="${S}">${esc(h.flag)}</strong>`;
  const k = `${num(`${t}_n_positive`, S, String(h.n_positive))} of ${num(`${t}_n`, S, String(h.n))}`;
  if (id === "H1a") {
    return `<span class="h1id">H1a</span> ${flag} PHASELOCK ${num("h1a_hl", S, fmt(Math.abs(h.hl), 1))}${u} ${dir} than c-ecHT ` +
      `(HL estimate; ${INTERVAL} ${bounds}). PHASELOCK better on ${k} subjects.`;
  }
  const y = h1bYield ? ` S3 yield, own gate ${num("h1b_yield_own", SRC.h1bYield, fmt(h1bYield.own, 3))} vs shared gate ${num("h1b_yield_shared", SRC.h1bYield, fmt(h1bYield.shared, 3))}.` : "";
  return `<span class="h1id">H1b</span> ${flag} PHASELOCK own conformal gate (forehead proxy channel, matched S1 trigger count): wrong-half-cycle rate ${num("h1b_hl", S, fmt(Math.abs(h.hl), 1))}${u} ` +
    `${dir} than the shared amplitude gate (${INTERVAL} ${bounds}). Own gate better on ${k} subjects.${y}`;
}

/** Adjacent-rank pairs whose descriptive pairwise interval spans zero, at the primary cell only (the pairwise file describes it).
 *  pairwise = data/pairwise.json, keys "A vs B", contrast err(A) - err(B), positive = B better. */
export function ties(bench, pairwise, d, sigma) {
  if (!pairwise || d !== PRIMARY.d || sigma !== PRIMARY.s) return [];
  const rows = rankRows(bench, d, sigma);
  if (!rows) return [];
  const out = [];
  for (let i = 0; i + 1 < rows.length; i++) {
    const a = rows[i].method, b = rows[i + 1].method;
    const key = pairwise[`${a} vs ${b}`] ? `${a} vs ${b}` : pairwise[`${b} vs ${a}`] ? `${b} vs ${a}` : null;
    if (!key) continue;
    const p = pairwise[key];
    if (p.lcb <= 0 && p.ucb >= 0) out.push({ ranks: [rows[i].rank, rows[i + 1].rank], key, lcb: p.lcb, ucb: p.ucb, hl: p.hl });
  }
  return out;
}

/** One-line note under the leaderboard, by benchmark cell: tie legend at the registered cell, otherwise what that cell shows
 *  (PHASELOCK's 0 ms caveat, the six-baseline latency cost, the jitter cost). Numbers from `derived`; signs in words. */
export function leaderboardNote(bench, d, sigma, tieList, havePairwise = true) {
  const D = bench.derived, S = SRC.derived;
  const r = (a, b) => `${num(`${a}_n`, S, fmt(D[a], 1))}&ndash;${num(`${b}_n`, S, fmt(D[b], 1))}&deg;`;
  if (d === PRIMARY.d && sigma === PRIMARY.s) {
    if (!havePairwise) return `Tie marks unavailable (data/pairwise.json not loaded) &middot; &dagger; tuned at a grid edge`;
    return tieList.length ? `<span class="tie-legend"><b>TIE</b> pairwise interval spans zero (descriptive) &middot; </span>&dagger; tuned at a grid edge` : `&dagger; tuned at a grid edge`;
  }
  const jit = sigma !== PRIMARY.s ? `; &sigma;&nbsp;${sigma}&thinsp;ms adds ${r("jitter_cost_10ms_deg_min", "jitter_cost_10ms_deg_max")}` : "";
  const noTie = `<span class="no-tie">&nbsp;&middot; <span class="nw">ties: 10&thinsp;ms, &sigma;&nbsp;0 only</span></span>`;   // the brackets vanish off the registered cell: say why
  if (d !== PRIMARY.d) {
    if (d < PRIMARY.d && D.phaselock_err_0ms_minus_10ms_deg > 0) return `At ${d}&thinsp;ms PHASELOCK alone gets worse (all tuned at 10&thinsp;ms)${jit}${noTie}`;
    return jit ? `0&rarr;20&thinsp;ms adds ${r("latency_cost_0_to_20ms_deg_min", "latency_cost_0_to_20ms_deg_max")} (six baselines)${jit} (all methods)${noTie}`
      : `0&rarr;20&thinsp;ms adds ${r("latency_cost_0_to_20ms_deg_min", "latency_cost_0_to_20ms_deg_max")} error to the six baselines (yield not matched)${noTie}`;
  }
  return `Jitter &sigma; ${sigma}&thinsp;ms adds ${r("jitter_cost_10ms_deg_min", "jitter_cost_10ms_deg_max")} error at 10&thinsp;ms (all methods)${noTie}`;
}

/** Where a data-source comes from, in words (the export's own mapping, benchmarks/export_demo.py). */
export function sourceOrigin(bench, source) {
  const P = bench.provenance.sources, run = bench.provenance.confirm_run_id;
  const [file, frag] = String(source).split("#");
  if (file === "data/benchmark.json") {
    const m = {
      leaderboard: `${P.leaderboard} (mean over 40 subjects; cross-checked against always_reported.json)`,
      per_subject: P.leaderboard, h1b_yield: P.leaderboard, replay_subject_rows: P.leaderboard,
      gating: `${P.summary} (brackets_mean_abs_deg)`, brackets: `${P.summary} (brackets_mean_abs_deg)`,
      derived: `computed by benchmarks/export_demo.py from per_subject.csv and always_reported.json of ${run}`,
      hypotheses: P.hypotheses, provenance: `run metadata of ${run}`, grid_edge: "benchmarks/configs/frozen.json",
      sigmas_ms: "benchmark cells that exist (export constants)",
    };
    return m[frag] || `web/data/benchmark.json (${frag})`;
  }
  if (file === "data/pairwise.json") return `benchmarks/results/${PAIRWISE_RUN}/pairwise_corrected.json (byte-identical copy)`;
  if (file === "data/replay.json") return frag === "live" ? "computed now in this browser by the compiled kernel (WebAssembly) on the replay export"
    : `web/data/replay.json (${frag || "manifest"}), exported from ${run} config`;
  if (file === "data/build.json") return "web/data/build.json, written by make web";
  return file;
}

/** Audit drawer, per number: [{panel, label, value, source}] from the main view, each with its origin. A keyboard and
 *  screen-reader path for the same lookup the Sources overlay gives on hover. */
export function sourceList(bench, items) {
  const groups = new Map();   // one group per data-source, in the order the main view lists them: the origin is stated once
  for (const it of items) { if (!groups.has(it.source)) groups.set(it.source, []); groups.get(it.source).push(it); }
  const body = [...groups].map(([src, its]) => `<tbody><tr class="src-g"><th colspan="3" scope="rowgroup"><span class="mono">${esc(src)}</span>` +
    `<span class="src-o">${esc(sourceOrigin(bench, src)).replace(/\//g, "/<wbr>")}</span></th></tr>` +
    its.map((it) => `<tr><td>${esc(it.panel)}</td><th scope="row">${esc(it.label)}</th><td class="v"${it.metric ? ` data-m="${esc(it.metric)}"` : ""}>${esc(it.value)}</td></tr>`).join("") + `</tbody>`).join("");
  return `<table class="src-table"><caption class="visually-hidden">Every number on the main view, grouped by its data-source and origin</caption>` +
    `<thead><tr><th scope="col">Panel</th><th scope="col">Number</th><th scope="col">Value</th></tr></thead>${body}</table>`;
}

/** Audit drawer table: every data-source used on the page and its origin. */
export function sourceTable(bench, sources) {
  const rows = [...new Set(sources)].sort().map((s) => `<tr><th scope="row"><span class="mono">${esc(s)}</span></th><td>${esc(sourceOrigin(bench, s))}</td></tr>`).join("");
  return `<table class="src-table"><caption class="visually-hidden">Data sources on this page and where each comes from</caption>` +
    `<thead><tr><th scope="col">data-source</th><th scope="col">Origin</th></tr></thead><tbody>${rows}</tbody></table>`;
}

/** One sentence per tie, sign in words. */
export function tieNote(ties) {
  if (!ties.length) return "";
  const S = SRC.pairwise;
  const one = (t, i) => {
    const [A, B] = t.key.split(" vs ");
    return `${esc(A)} vs ${esc(B)} (ranks ${t.ranks[0]} and ${t.ranks[1]}): from ${num(`tie${i}_lo`, S, fmt(Math.abs(t.lcb), 1))}&deg; in favour of ${esc(A)} ` +
      `to ${num(`tie${i}_hi`, S, fmt(Math.abs(t.ucb), 1))}&deg; in favour of ${esc(B)}`;
  };
  return `<b>Tie</b> marks: descriptive pairwise Hodges&ndash;Lehmann ${INTERVAL} includes zero; not a registered test; primary cell only. ` +
    ties.map(one).join("; ") + ".";
}

/** Verdict callout for the main view: big figure with the sign in words, the comparator, the named interval and the k of N line.
 *  (H1b's k of N and own/shared S3 yield are in the full h1Line statement in the audit drawer.) */
export function verdictCard(id, h) {
  const S = SRC.hypotheses, t = id.toLowerCase(), u = h.unit === "deg" ? "°" : " pp";
  const word = (v) => (v < 0 ? "worse" : v > 0 ? "better" : "no different");
  const flag = `<strong class="flag" data-metric="${t}_flag" data-source="${S}">${esc(h.flag)}</strong>`;
  const bounds = boundsWords(h.lcb, h.ucb, h.unit, S, `${t}_bounds`);
  const k = `${num(`${t}_n_positive`, S, String(h.n_positive))} of ${num(`${t}_n`, S, String(h.n))}`;
  const kb = `<b class="kofn">${k}</b>`;
  const big = (metric, v, label, minor) => `<p class="v-fig${minor ? " minor" : ""}"><span class="v">${num(metric, S, fmt(Math.abs(v), 1))}${u}` +
    `<span class="w">${word(v)}</span></span><span class="k">${label}</span></p>`;
  const TIP = {
    H1a: "Pre-registered hypothesis H1a (SPEC §9.2): on the 40 held-out subjects, PHASELOCK has a lower mean circular absolute error than c-ecHT.",
    H1b: "Pre-registered hypothesis H1b (SPEC §9.2): with its own conformal gate, PHASELOCK has a lower wrong-half-cycle rate than with the shared gate (forehead proxy channel, matched S1 trigger count).",
  };
  const head = (vs) => `<div class="v-head"><span class="v-id term" tabindex="0" data-tip="${esc(TIP[id])}">${id}</span>${flag}<span class="v-vs"><span class="nw">Pre-registered<span class="t-test"> test</span><span class="cell-at">, ${PRIMARY.d}&thinsp;ms</span></span> <span class="nw">${vs}</span></span></div>`;
  if (id === "H1a") {
    return head("vs c-ecHT") +
      `<div class="v-figs">${big("h1a_hl", h.hl, "Hodges&ndash;Lehmann", false)}${big("h1a_mean_diff", h.mean_diff, "mean difference", true)}</div>` +
      `<p class="v-fine">${INTERVAL} ${bounds}; PHASELOCK better on ${kb} subjects.</p>`;
  }
  return head("own vs shared gate") +
    `<div class="v-figs">${big("h1b_hl", h.hl, `${h.hl < 0 ? "more" : "fewer"} wrong-half-cycle pulses, own gate`, false)}</div>` +
    `<p class="v-fine">Forehead proxy channel, matched S1 count. ${INTERVAL} ${bounds}.</p>`;
}

const ARROW = `<span class="m-arrow" aria-hidden="true"><svg viewBox="0 0 18 12"><path d="M1 6h15M11 1.5 16 6l-5 4.5" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/></svg></span>`;

/** Gating gain meter: matched-yield brackets for the PHASELOCK lane, random -> amplitude gate -> oracle, with the gain, the headroom
 *  and the top-3 estimator spread drawn on one degree scale. Every number from brackets / gating / derived. */
export function gatingMeter(bench) {
  const br = bench.brackets, g = bench.gating, d = bench.derived, B = SRC.brackets, G = SRC.gating, S = SRC.derived;
  const rnd = br.random, amp = g[br.method].shared, orc = br.oracle, span = rnd - orc;
  const at = (v) => Math.max(0, Math.min(100, ((rnd - v) / span) * 100)).toFixed(2);
  const fig = (metric, src, v, label, cls) => `<p class="m-fig${cls ? ` ${cls}` : ""}"><span class="v">${num(metric, src, fmt(v, 1))}<span class="u">&deg;</span></span><span class="k">${label}</span></p>`;
  const desc = `${br.method}, matched yield ${fmt(d.matched_yield, 2)}: random ${fmt(rnd, 1)} degrees, amplitude gate ${fmt(amp, 1)}, oracle ${fmt(orc, 1)}. ` +
    `Gain over random ${fmt(d.amp_gate_vs_random_deg, 1)} degrees, oracle headroom ${fmt(d.oracle_headroom_deg, 1)}, spread among the top three estimators ${fmt(d.top3_spread_deg, 1)}.`;
  return `<div class="meter">` +
    `<p class="m-sub">${esc(br.method)} lane &middot; ${PRIMARY.d}&thinsp;ms, &sigma;&nbsp;${PRIMARY.s}<span class="visually-hidden"> &middot; </span><span class="m-yield"><span class="term" tabindex="0" data-tip="All three gates fire on the same share of cycles (yield about ${fmt(d.matched_yield, 2)}), so their errors compare fairly.">matched yield</span><span class="nw"> &asymp;${num("matched_yield", S, fmt(d.matched_yield, 2))}</span><span class="nw"> &middot; lower is better</span></span></p>` +
    `<div class="m-figs">${fig("br_random", B, rnd, `<span class="term" tabindex="0" data-tip="Random gate: fires on randomly chosen cycles at the same trigger rate (the chance floor).">random</span>`)}${ARROW}${fig("br_gate", G, amp, `<span class="term" tabindex="0" data-tip="Amplitude gate: the shared gate every method in the leaderboard uses. PHASELOCK's leaderboard error.">amplitude</span>`, "gate")}${ARROW}${fig("br_oracle", B, orc, `<span class="term" tabindex="0" data-tip="Oracle: a gate that knows the true future amplitude. A ceiling for gating, not a method.">oracle</span>`)}</div>` +
    `<div class="m-scale" role="img" aria-label="${esc(desc)}">` +
    `<span class="m-lab" style="left:0%"><b>${num("amp_vs_random", S, fmt(d.amp_gate_vs_random_deg, 1))}&deg;</b> <span class="term" tabindex="0" data-tip="Gain at matched yield: random gate to amplitude gate, same trigger rate. Not the unmatched all-open minus shared difference in Audit &amp; Provenance, Gating.">gain</span></span>` +
    `<span class="m-lab" style="left:${at(amp)}%"><b>${num("oracle_headroom", S, fmt(d.oracle_headroom_deg, 1))}&deg;</b> <span class="term" tabindex="0" data-tip="How much lower the error would be with an oracle gate that knows the true future amplitude: a ceiling, not a method.">headroom</span></span>` +
    `<span class="rail"></span><span class="gain" style="width:${at(amp)}%"></span><span class="head" style="left:${at(amp)}%;width:${(100 - Number(at(amp))).toFixed(2)}%"></span>` +
    `<span class="tick" style="left:0%"></span><span class="tick" style="left:${at(amp)}%"></span><span class="tick" style="left:100%"></span>` +
    `<span class="spread" style="width:${Math.min(100, (d.top3_spread_deg / span) * 100).toFixed(2)}%"></span>` +
    `<span class="m-lab low" style="left:${Math.min(100, (d.top3_spread_deg / span) * 100).toFixed(2)}%"><b>${num("top3_spread", S, fmt(d.top3_spread_deg, 1))}&deg;</b> spread, top 3 estimators</span></div>` +
    `<p class="m-def"><span class="m-share">Every method shares this gate. </span>${d.amp_gate_vs_random_deg > d.top3_spread_deg && d.oracle_headroom_deg > d.top3_spread_deg ? `<span class="m-take">Gain and headroom both exceed the <span class="nw">top-3 spread.</span></span>` : ""}</p></div>`;
}

export function plainText(html) {
  const ent = { deg: "°", ndash: "–", middot: "·", asymp: "≈", rarr: "→", sigma: "σ", dagger: "†", "#9675": "○", "#9632": "■" };
  return html.replace(/<\/p>/g, " ").replace(/<[^>]*>/g, "").replace(/&(deg|ndash|middot|asymp|rarr|sigma|dagger|#9675|#9632);/g, (_, k) => ent[k]).replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"');
}

export function provenanceFooter(bench) {
  const p = bench.provenance, S = SRC.provenance;
  return `results: <span class="mono">${esc(p.sources.summary.replace(/\/[^/]*$/, "/"))}</span> ` +
    `git <span class="mono" data-metric="confirm_git_sha" data-source="${S}">${esc(p.confirm_git_sha.slice(0, 7))}</span> ` +
    `config <span class="mono" data-metric="config_sha" data-source="${S}">${esc(p.config_sha256.slice(0, 8))}</span> ` +
    `OSF <span class="mono" data-metric="osf_id" data-source="${S}">${esc(p.osf_id)}</span> (${OSF_ERRATUM}); ` +
    `interval bounds: <span class="mono">${esc(p.recompute_run_id)}</span>`;
}

/** Run that produced data/pairwise.json (a verbatim copy of its pairwise_corrected.json; tests/web/v04.test.mjs checks the bytes). */
export const PAIRWISE_RUN = "20261130T080826Z_09b3d91_80db4f10_pairwise_recompute";

/** Audit drawer: every run id, hash and source as a definition list (full values, nothing abbreviated). */
export function provenanceRows(bench, build, man) {
  const p = bench.provenance, S = SRC.provenance, B = "data/build.json", R = SRC.replay;
  const mono = (metric, src, v) => `<span class="mono" data-metric="${esc(metric)}" data-source="${esc(src)}">${esc(v)}</span>`;
  const copy = (v) => `<button type="button" class="copy" data-copy="${esc(v)}" aria-label="Copy ${esc(v)}">Copy</button>`;
  const line = (lead, metric, src, v) => `<span class="hash">${lead ? `<span class="lead">${lead}</span>` : ""}${mono(metric, src, v)}${copy(v)}</span>`;
  const row = (k, v) => `<dt>${k}</dt><dd>${v}</dd>`;
  const rows = [
    row("Registration", `OSF ${mono("osf_id", S, p.osf_id)} &middot; ${esc(OSF_ERRATUM)}`),
    row("Held-out run", line("", "confirm_run_id", S, p.confirm_run_id)),
    row("Results files", `<span class="mono">${esc(p.sources.summary.replace(/\/[^/]*$/, "/"))}</span> always_reported.json, per_subject.csv`),
    row("Git commit", line("", "confirm_git_sha_full", S, p.confirm_git_sha)),
    row("Frozen config", line("sha256", "config_sha_full", S, p.config_sha256)),
    row("Interval bounds", line("", "recompute_run_id", S, p.recompute_run_id)),
    row("Tie marks", `${line("", "pairwise_run_id", SRC.pairwise, PAIRWISE_RUN)} descriptive, not a registered test`),
    row("c-ecHT code", line("commit", "cecht_commit", S, p.cecht_commit)),
  ];
  if (build) rows.push(row("Kernel build", `${line("wasm sha256", "kernel_wasm_sha", B, build.wasm_sha256)}${line("src/kernel sha256", "kernel_src_sha", B, build.src_kernel_sha256)}${build.src_kernel_dirty ? " (src/kernel modified)" : ""}`));
  if (man) rows.push(row("Replay", `${esc(man.dataset)} &middot; ${esc(man.subject)} &middot; ${esc(man.session)} &middot; ${esc(man.channel.replace(" - ", " \u2212 "))} &middot; fs ${num("fs_hz", R, String(man.fs))}&nbsp;Hz &middot; ${num("duration_s", R, String(man.duration_s))}&nbsp;s`));
  rows.push(row("Timing", "HOST only (browser on this machine). No MCU, cycle or power figure exists."));
  return `<dl class="prov-list">${rows.join("")}</dl>`;
}

/** Leaderboard footnotes. The latency/jitter data-metrics live in latencyLine; the PHASELOCK 0 ms caveat appears only when the data show it. */
export function footnotes(bench) {
  const c = bench.provenance.cecht_commit, d = bench.derived;
  const out = [
    "Burg-AR: reimplementation from paper text.",
    `c-ecHT: official code, commit ${esc(String(c).slice(0, 7))}.`,
    "&dagger; Most methods, PHASELOCK included, sit at tuning-grid edges; direction of any bias unknown.",
    "Yield is realised, not matched.",
    "No stimulation artifact or blanking simulated.",
  ];
  if (d.phaselock_err_0ms_minus_10ms_deg > 0) out.splice(2, 0, "PHASELOCK alone gets worse at 0 ms; all methods were tuned at 10 ms; cause not investigated.");
  return out;
}

/** Latency and jitter costs as data-metrics, shown next to the D_act selector. Six baselines only; PHASELOCK is reported separately. */
export function latencyLine(bench) {
  const d = bench.derived, S = SRC.derived;
  return `Six baselines, 0 to 20 ms: ${num("latency_cost_min", S, "+" + fmt(d.latency_cost_0_to_20ms_deg_min, 1))}&ndash;` +
    `${num("latency_cost_max", S, fmt(d.latency_cost_0_to_20ms_deg_max, 1))}&deg; error, yield not matched. ` +
    `Jitter &sigma; 3 ms at 10 ms: ${num("jitter_cost_min", S, "+" + fmt(d.jitter_cost_10ms_deg_min, 1))}&ndash;` +
    `${num("jitter_cost_max", S, fmt(d.jitter_cost_10ms_deg_max, 1))}&deg; (all methods).`;
}

// ---------------- gating effect (SVG dot-pair + words) ----------------
export function gatingSvg(bench, W = 280, H = 148, fontPx = 12) {
  const g = bench.gating, S = SRC.gating, B = SRC.brackets, br = bench.brackets;
  const methods = bench.methods.slice().sort((a, b) => g[a].shared - g[b].shared);
  const all = methods.flatMap((m) => [g[m].all_open, g[m].shared]).concat([br.random, br.oracle]);
  const lo = Math.floor(Math.min(...all) / 5) * 5, hi = Math.ceil(Math.max(...all) / 5) * 5;
  const longest = Math.max(...methods.map((m) => m.length + (m === "PHASELOCK" ? 7 : 0)));
  const left = Math.ceil(longest * 0.66 * fontPx) + 10, right = W - 8, top = 2 * fontPx + 10, bottom = 8 + fontPx, rowH = (H - top - bottom) / methods.length;
  const x = (v) => left + ((v - lo) / (hi - lo)) * (right - left);
  let s = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-labelledby="gating-title gating-desc">` +
    `<title id="gating-title">Gating effect: error with all-open gate versus shared amplitude gate, per method</title>` +
    `<desc id="gating-desc">${esc(methods.map((m) => `${m} ${fmt(g[m].all_open, 1)} to ${fmt(g[m].shared, 1)} degrees`).join("; "))}</desc>`;
  for (let v = lo; v <= hi; v += 5) {
    s += `<line x1="${x(v)}" x2="${x(v)}" y1="${top - 4}" y2="${H - bottom}" class="gridline"/>` +
      `<text x="${x(v)}" y="${H - 4}" class="tick" text-anchor="middle">${v}</text>`;
  }
  for (const [name, v, ly] of [["random", br.random, fontPx], ["oracle", br.oracle, 2 * fontPx + 4]]) {
    const anchor = x(v) + 3 + Math.ceil((name.length + 5) * 0.62 * fontPx) > W ? "end" : "start";   // label "name 00.0" must fit inside W
    s += `<line x1="${x(v)}" x2="${x(v)}" y1="${top - 4}" y2="${H - bottom}" class="bracket"/>` +
      `<text x="${x(v) + (anchor === "start" ? 3 : -3)}" y="${ly}" class="tick" text-anchor="${anchor}">${name} ` +
      `<tspan data-metric="bracket_${name}" data-source="${B}">${fmt(v, 1)}</tspan></text>`;
  }
  methods.forEach((m, i) => {
    const y = top + rowH * (i + 0.5);
    s += `<text x="${left - 6}" y="${y + 4}" class="rowlabel${m === "PHASELOCK" ? " ours" : ""}" text-anchor="end">${esc(m)}${m === "PHASELOCK" ? " (OURS)" : ""}</text>` +
      `<line x1="${x(g[m].shared)}" x2="${x(g[m].all_open)}" y1="${y}" y2="${y}" class="pair"/>` +
      `<circle cx="${x(g[m].all_open)}" cy="${y}" r="4" class="open-dot"><title>${esc(m)} all-open ${fmt(g[m].all_open, 1)}</title></circle>` +
      `<rect x="${x(g[m].shared) - 4}" y="${y - 4}" width="8" height="8" class="shared-dot"><title>${esc(m)} shared ${fmt(g[m].shared, 1)}</title></rect>`;
  });
  return s + "</svg>";
}

/** Words under the gating chart: yield cost, bracket labels at matched yield, the matched-yield statement, and the marker legend. */
export function gatingNotes(bench) {
  const d = bench.derived, br = bench.brackets, g = bench.gating, S = SRC.derived, G = SRC.gating, B = SRC.brackets;
  const ref = bench.methods.includes("c-ecHT") ? "c-ecHT" : bench.methods[0];
  return `<p class="note">Held-out, D_act 10 ms, yield not matched: gating lowers error by ${num("gate_gain_min", S, fmt(d.gating_gain_deg_min, 1))}&ndash;${num("gate_gain_max", S, fmt(d.gating_gain_deg_max, 1))}&deg; ` +
    `but also cuts yield (${esc(ref)} ${num("yield_open_ref", G, fmt(g[ref].yield_all_open, 2))} &rarr; ${num("yield_shared_ref", G, fmt(g[ref].yield_shared, 2))}).</p>` +
    `<p class="note">${esc(br.method)} &middot; matched yield &asymp;${num("matched_yield", S, fmt(d.matched_yield, 2))}: random ${num("br_random", B, fmt(br.random, 1))}&deg; / ` +
    `amplitude gate ${num("br_gate", G, fmt(g[br.method].shared, 1))}&deg; / oracle ${num("br_oracle", B, fmt(br.oracle, 1))}&deg;. ` +
    `Oracle = gate knowing the true future amplitude.</p>` +
    `<p class="note">At matched yield the amplitude gate is ${num("amp_vs_random", S, fmt(d.amp_gate_vs_random_deg, 1))}&deg; better than chance, with ` +
    `${num("oracle_headroom", S, fmt(d.oracle_headroom_deg, 1))}&deg; oracle headroom; both exceed the ${num("top3_spread", S, fmt(d.top3_spread_deg, 1))}&deg; spread among the top three estimators.</p>` +
    `<p class="note legend"><span aria-hidden="true">&#9675;</span> open circle = all-open &middot; <span aria-hidden="true">&#9632;</span> filled square = shared gate &middot; dotted lines = random and oracle gates on the ${esc(br.method)} lane, matched yield</p>`;
}

export function gatingTable(bench) {
  const g = bench.gating, S = SRC.gating;
  const rows = rankOrder(bench).map((m) => `<tr${m === "PHASELOCK" ? ' class="ours"' : ""}><th scope="row">${esc(m)}</th>` +
    `<td>${num(`gate_open_${m}`, S, fmt(g[m].all_open, 2))}</td><td>${num(`gate_shared_${m}`, S, fmt(g[m].shared, 2))}</td>` +
    `<td>${num(`gate_gain_${m}`, S, fmt(g[m].all_open - g[m].shared, 2))}</td></tr>`).join("");
  return `<table><caption>Gating effect, mean circular error in degrees, D_act 10 ms, yield not matched (rank order)</caption><thead><tr><th scope="col">Method</th><th scope="col">All-open</th>` +
    `<th scope="col">Shared gate</th><th scope="col">All-open &minus; shared</th></tr></thead><tbody>${rows}</tbody></table>`;
}

// ---------------- per-subject strip + table (D key) ----------------
export function subjectTable(bench, baseline, replaySubject) {
  const S = SRC.perSubject;
  const rows = bench.per_subject.map((r) => {
    const cells = rankOrder(bench).map((m) => `<td>${num(`ps_${r.subject}_${m}`, S, fmt(r.mean_abs_deg[m], 2))}</td>`).join("");
    const isReplay = r.subject === replaySubject;
    return `<tr${isReplay ? ' class="ours"' : ""}><th scope="row">${esc(r.subject)}${isReplay ? ' <span class="tag">REPLAYED</span>' : ""}</th>${cells}</tr>`;
  }).join("");
  return `<table><caption>Per-subject mean circular error in degrees, held-out S3, primary cell (columns in rank order)</caption><thead><tr><th scope="col">Subject</th>` +
    `${rankOrder(bench).map((m) => `<th scope="col" class="mname">${esc(m)}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table>`;
}

export function pairedStrip(bench, baseline, W = 520, H = 120, replaySubject = null) {
  const rows = bench.per_subject.slice().sort((a, b) => (a.mean_abs_deg.PHASELOCK - a.mean_abs_deg[baseline]) - (b.mean_abs_deg.PHASELOCK - b.mean_abs_deg[baseline]));
  const vals = rows.flatMap((r) => [r.mean_abs_deg.PHASELOCK, r.mean_abs_deg[baseline]]);
  const lo = Math.floor(Math.min(...vals) / 10) * 10, hi = Math.ceil(Math.max(...vals) / 10) * 10;
  const left = 8, right = W - 30, top = 14, bot = H - 20;
  const y = (v) => bot - ((v - lo) / (hi - lo)) * (bot - top);
  const dx = (right - left) / rows.length;
  let s = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Paired dots, one per subject: PHASELOCK versus ${esc(baseline)}, mean circular error in degrees, sorted by difference">`;
  const step = hi - lo > 40 ? 20 : 10;
  for (let v = lo; v <= hi; v += step) s += `<line x1="${left}" x2="${right}" y1="${y(v)}" y2="${y(v)}" class="gridline"/><text x="${W - 2}" y="${y(v) + 4}" class="tick" text-anchor="end">${v}</text>`;
  rows.forEach((r, i) => {
    const cx = left + dx * (i + 0.5);
    if (r.subject === replaySubject) s += `<rect x="${cx - dx / 2}" y="${top - 1}" width="${dx}" height="${bot - top + 5}" class="replay-col"/><text x="${cx}" y="${top - 4}" class="tick replay-t" text-anchor="middle">${esc(r.subject)} (replayed)</text>`;
    s += `<line x1="${cx}" x2="${cx}" y1="${y(r.mean_abs_deg.PHASELOCK)}" y2="${y(r.mean_abs_deg[baseline])}" class="pair"/>` +
      `<circle cx="${cx}" cy="${y(r.mean_abs_deg.PHASELOCK)}" r="3.5" class="pl-dot"><title>${esc(r.subject)} PHASELOCK ${fmt(r.mean_abs_deg.PHASELOCK, 1)}°</title></circle>` +
      `<circle cx="${cx}" cy="${y(r.mean_abs_deg[baseline])}" r="3" class="bl-dot"><title>${esc(r.subject)} ${esc(baseline)} ${fmt(r.mean_abs_deg[baseline], 1)}°</title></circle>`;
  });
  return s + `</svg><p class="strip-legend">filled = PHASELOCK, open = ${esc(baseline)}; mean error per subject, degrees</p>`;   // HTML, so it never scales below 12 px
}
