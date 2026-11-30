// Registration status, docs/GATE_LOG.md (W4-1): update this string when OSF approves the erratum.
export const OSF_ERRATUM = "erratum 1 submitted 2026-11-30, pending OSF approval";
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
};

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
  return ` <span class="edge" title="tuned at a grid edge: ${esc(e.join(", "))}">&dagger;<span class="visually-hidden"> tuned at a tuning-grid edge: ${esc(e.join(", "))}</span></span>`;
}

export function leaderboardBody(bench, d, sigma) {
  const rows = rankRows(bench, d, sigma);
  const S = SRC.leaderboard;
  if (!rows) {
    return bench.methods.map((m, i) => `<tr><td>${DASH}</td><th scope="row">${esc(m)}</th><td>${DASH}</td><td>${DASH}</td><td>${DASH}</td></tr>`).join("");
  }
  return rows.map((r) => {
    const ours = r.method === "PHASELOCK";
    // PHASELOCK is one row at its measured rank: marked by a text tag and a left rule, never by position or colour alone.
    return `<tr${ours ? ' class="ours"' : ""}>` +
      `<td>${num(`rank_${r.method}`, S, String(r.rank))}</td>` +
      `<th scope="row">${esc(r.method)}${ours ? ' <span class="tag">OURS</span>' : ""}${edgeMark(bench, r.method)}</th>` +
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
  const left = Math.round(8 * fontPx), right = W - 8, top = 2 * fontPx + 10, bottom = 8 + fontPx, rowH = (H - top - bottom) / methods.length;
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
    s += `<text x="${left - 6}" y="${y + 4}" class="rowlabel" text-anchor="end">${esc(m)}</text>` +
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
    `<p class="note legend"><span aria-hidden="true">&#9675;</span> open circle = all-open &middot; <span aria-hidden="true">&#9632;</span> filled square = shared gate &middot; dotted line = ${esc(br.method)} bracket at matched yield</p>`;
}

export function gatingTable(bench) {
  const g = bench.gating, S = SRC.gating;
  const rows = bench.methods.map((m) => `<tr><th scope="row">${esc(m)}</th>` +
    `<td>${num(`gate_open_${m}`, S, fmt(g[m].all_open, 2))}</td><td>${num(`gate_shared_${m}`, S, fmt(g[m].shared, 2))}</td>` +
    `<td>${num(`gate_gain_${m}`, S, fmt(g[m].all_open - g[m].shared, 2))}</td></tr>`).join("");
  return `<table><caption>Gating effect, mean circular error in degrees</caption><thead><tr><th scope="col">Method</th><th scope="col">All-open</th>` +
    `<th scope="col">Shared gate</th><th scope="col">Gate gain</th></tr></thead><tbody>${rows}</tbody></table>`;
}

// ---------------- per-subject strip + table (D key) ----------------
export function subjectTable(bench, baseline, replaySubject) {
  const S = SRC.perSubject;
  const rows = bench.per_subject.map((r) => {
    const cells = bench.methods.map((m) => `<td>${num(`ps_${r.subject}_${m}`, S, fmt(r.mean_abs_deg[m], 2))}</td>`).join("");
    const isReplay = r.subject === replaySubject;
    return `<tr${isReplay ? ' class="ours"' : ""}><th scope="row">${esc(r.subject)}${isReplay ? ' <span class="tag">REPLAYED</span>' : ""}</th>${cells}</tr>`;
  }).join("");
  return `<table><caption>Per-subject mean circular error in degrees, held-out S3, primary cell</caption><thead><tr><th scope="col">Subject</th>` +
    `${bench.methods.map((m) => `<th scope="col" class="mname">${esc(m)}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table>`;
}

export function pairedStrip(bench, baseline, W = 520, H = 120) {
  const rows = bench.per_subject.slice().sort((a, b) => (a.mean_abs_deg.PHASELOCK - a.mean_abs_deg[baseline]) - (b.mean_abs_deg.PHASELOCK - b.mean_abs_deg[baseline]));
  const vals = rows.flatMap((r) => [r.mean_abs_deg.PHASELOCK, r.mean_abs_deg[baseline]]);
  const lo = Math.floor(Math.min(...vals) / 10) * 10, hi = Math.ceil(Math.max(...vals) / 10) * 10;
  const left = 8, right = W - 8, top = 8, bot = H - 20;
  const y = (v) => bot - ((v - lo) / (hi - lo)) * (bot - top);
  const dx = (right - left) / rows.length;
  let s = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Paired dots, one per subject: PHASELOCK versus ${esc(baseline)}, mean circular error in degrees, sorted by difference">`;
  for (let v = lo; v <= hi; v += 10) s += `<line x1="${left}" x2="${right}" y1="${y(v)}" y2="${y(v)}" class="gridline"/><text x="${right}" y="${y(v) - 2}" class="tick" text-anchor="end">${v}</text>`;
  rows.forEach((r, i) => {
    const cx = left + dx * (i + 0.5);
    s += `<line x1="${cx}" x2="${cx}" y1="${y(r.mean_abs_deg.PHASELOCK)}" y2="${y(r.mean_abs_deg[baseline])}" class="pair"/>` +
      `<rect x="${cx - 3}" y="${y(r.mean_abs_deg.PHASELOCK) - 3}" width="6" height="6" class="shared-dot"><title>${esc(r.subject)} PHASELOCK ${fmt(r.mean_abs_deg.PHASELOCK, 1)}</title></rect>` +
      `<circle cx="${cx}" cy="${y(r.mean_abs_deg[baseline])}" r="3" class="open-dot"><title>${esc(r.subject)} ${esc(baseline)} ${fmt(r.mean_abs_deg[baseline], 1)}</title></circle>`;
  });
  return s + `<text x="${left}" y="${H - 4}" class="tick">filled square = PHASELOCK, open circle = ${esc(baseline)}</text></svg>`;
}
