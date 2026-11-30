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
      `<th scope="row">${esc(r.method)}${ours ? ' <span class="tag">THIS REPO</span>' : ""}</th>` +
      `<td>${num(`err_${r.method}`, S, fmt(r.mean_abs_deg, 2))}</td>` +
      `<td>${num(`yield_${r.method}`, S, fmt(r.yield, 3))}</td>` +
      `<td>${num(`wrong_half_${r.method}`, S, pct(r.wrong_half_rate, 1))}</td></tr>`;
  }).join("");
}

/** Interval phrase from the HL bounds of a contrast whose positive side is "PHASELOCK better". */
export function boundsWords(lcb, ucb, unit, S, tag) {
  const u = unit === "deg" ? "°" : " pp";
  if (ucb < 0) return `${num(`${tag}_lo`, S, fmt(-ucb, 1))}${u} to ${num(`${tag}_hi`, S, fmt(-lcb, 1))}${u} worse`;
  if (lcb > 0) return `${num(`${tag}_lo`, S, fmt(lcb, 1))}${u} to ${num(`${tag}_hi`, S, fmt(ucb, 1))}${u} better`;
  return `${num(`${tag}_lo`, S, fmt(-lcb, 1))}${u} worse to ${num(`${tag}_hi`, S, fmt(ucb, 1))}${u} better`;
}

/** H1a / H1b result line with the sign in words. h = benchmark.hypotheses[id] (corrected bounds). */
export function h1Line(id, h) {
  const S = SRC.hypotheses, t = id.toLowerCase();
  const dir = h.hl < 0 ? "worse" : h.hl > 0 ? "better" : "no different";
  const u = h.unit === "deg" ? "°" : " pp";
  const bounds = boundsWords(h.lcb, h.ucb, h.unit, S, `${t}_bounds`);
  const flag = `<strong class="flag" data-metric="${t}_flag" data-source="${S}">${esc(h.flag)}</strong>`;
  const k = `${num(`${t}_n_positive`, S, String(h.n_positive))} of ${num(`${t}_n`, S, String(h.n))}`;
  if (id === "H1a") {
    return `<span class="h1id">H1a</span> ${flag} PHASELOCK ${num("h1a_hl", S, fmt(Math.abs(h.hl), 1))}${u} ${dir} than c-ecHT ` +
      `(HL estimate; 97.5% bounds ${bounds}). PHASELOCK better on ${k} subjects.`;
  }
  return `<span class="h1id">H1b</span> ${flag} PHASELOCK own conformal gate: wrong-half-cycle rate ${num("h1b_hl", S, fmt(Math.abs(h.hl), 1))}${u} ` +
    `${dir} than the shared amplitude gate (97.5% bounds ${bounds}). Own gate better on ${k} subjects.`;
}

export function plainText(html) {
  return html.replace(/<[^>]*>/g, "").replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"');
}

export function provenanceFooter(bench) {
  const p = bench.provenance, S = SRC.provenance;
  return `results: <span class="mono">${esc(p.sources.summary.replace(/\/[^/]*$/, "/"))}</span> ` +
    `git <span class="mono" data-metric="confirm_git_sha" data-source="${S}">${esc(p.confirm_git_sha.slice(0, 7))}</span> ` +
    `config <span class="mono" data-metric="config_sha" data-source="${S}">${esc(p.config_sha256.slice(0, 8))}</span> ` +
    `OSF <span class="mono" data-metric="osf_id" data-source="${S}">${esc(p.osf_id)}</span>; ` +
    `bounds: <span class="mono">${esc(p.recompute_run_id)}</span>`;
}

export function footnotes(bench) {
  const c = bench.provenance.cecht_commit;
  return [
    "PHASELOCK was tuned at 10 ms.",
    "Burg-AR: reimplementation from paper text.",
    `c-ecHT: official code, commit ${esc(String(c).slice(0, 7))}.`,
    "Several baselines sit at tuning-grid edges: their rankings are lower bounds.",
    "Yield is realised, not matched.",
  ];
}

// ---------------- gating effect (SVG dot-pair) ----------------
export function gatingSvg(bench, W = 280, H = 148) {
  const g = bench.gating, S = SRC.gating, B = SRC.brackets, br = bench.brackets;
  const methods = bench.methods.slice().sort((a, b) => g[a].shared - g[b].shared);
  const all = methods.flatMap((m) => [g[m].all_open, g[m].shared]).concat([br.random, br.oracle]);
  const lo = Math.floor(Math.min(...all) / 5) * 5, hi = Math.ceil(Math.max(...all) / 5) * 5;
  const left = 96, right = W - 8, top = 34, rowH = (H - top - 14) / methods.length;
  const x = (v) => left + ((v - lo) / (hi - lo)) * (right - left);
  let s = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-labelledby="gating-title gating-desc">` +
    `<title id="gating-title">Gating effect: error with all-open gate versus shared amplitude gate, per method</title>` +
    `<desc id="gating-desc">${esc(methods.map((m) => `${m} ${fmt(g[m].all_open, 1)} to ${fmt(g[m].shared, 1)} degrees`).join("; "))}</desc>`;
  for (let v = lo; v <= hi; v += 5) {
    s += `<line x1="${x(v)}" x2="${x(v)}" y1="${top - 4}" y2="${H - 14}" class="gridline"/>` +
      `<text x="${x(v)}" y="${H - 2}" class="tick" text-anchor="middle">${v}</text>`;
  }
  for (const [name, v, ly] of [["random", br.random, 12], ["oracle", br.oracle, 26]]) {
    const anchor = x(v) + 80 > W ? "end" : "start";
    s += `<line x1="${x(v)}" x2="${x(v)}" y1="${top - 4}" y2="${H - 14}" class="bracket"/>` +
      `<text x="${x(v) + (anchor === "start" ? 3 : -3)}" y="${ly}" class="tick" text-anchor="${anchor}">${name} ` +
      `<tspan data-metric="bracket_${name.split(" ")[0]}" data-source="${B}">${fmt(v, 1)}</tspan></text>`;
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
    `${bench.methods.map((m) => `<th scope="col">${esc(m)}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table>`;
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
