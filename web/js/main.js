// Workbench UI (DESIGN.md v0.4). BENCHMARK panels read data/benchmark.json (+ data/pairwise.json for tie marks); LIVE REPLAY
// panels are fed by the WASM kernel in worker.js. Same-origin files only. No mock data: if a file is missing the page says so and
// shows nothing in its place. The replay starts on load at 1x (add ?autoplay=0 to open paused).
import { SRC, DASH, fmt, num, rankRows, phaselockRank, leaderboardBody, h1Line, provenanceFooter, footnotes, latencyLine,
  gatingSvg, gatingNotes, gatingTable, subjectTable, pairedStrip, osfTag, lbAxis, ties, tieNote, verdictCard, gatingMeter, provenanceRows, PRIMARY,
  leaderboardNote, sourceOrigin, sourceList, lbDomain } from "./report.js";
import { sliceReplay, ABS_WARMUP, SAT, FIRE } from "./core.js";
import { Scope, Raster, Rose, reasonText } from "./draw.js";
import { RoseAcc, MIN_N, BINS, fireErr } from "./circ.js";

// ---- instrumentation for the QA harness: fps, frames, samples processed, console errors, time to the live frame ----
const stats = { fps: 0, fpsMin: null, frames: 0, samples: 0, consoleErrors: 0, longFrames: 0, frameMsMax: 0, ready: false, cursor: 0,
  playing: false, speed: 1, metricsWithoutSource: 0, reducedMotion: false, liveFrameMs: null };
window.__plStats = stats;
{
  const ce = console.error.bind(console);
  console.error = (...a) => { stats.consoleErrors++; ce(...a); };
  window.addEventListener("error", () => { stats.consoleErrors++; });
  window.addEventListener("unhandledrejection", () => { stats.consoleErrors++; });
}

const $ = (id) => document.getElementById(id);
const NUM_SEL = "#main [data-metric], #header [data-metric]";   // every number on the main view (each carries a data-source)
const esc = (t) => String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const params = new URLSearchParams(location.search);
const AUTOPLAY = params.get("autoplay") !== "0";
const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
stats.reducedMotion = reduced.matches;
reduced.addEventListener("change", () => { stats.reducedMotion = reduced.matches; });

async function getJson(path) {
  const r = await fetch(path);
  if (!r.ok) throw new Error(`${path}: ${r.status}`);
  return r.json();
}

const S = { dAct: 10, sigma: 0, gate: "shared", baseIdx: 0, playing: false, speed: 1, cursor: 0, head: { head: 0, t: 0 }, ready: false,
  hot: null, hotFire: null };   // linked highlights: the hovered leaderboard method, the hovered raster trigger
const SPEEDS = [1, 8];
// Replay starts where scoring starts (valid_start) plus a pre-roll: triggers are scored from valid_start, so at valid_start itself the
// rose has n = 0 until a trigger is scored. 20 s in, both lanes hold n >= 20 (MIN_N) from the opening frame.
const PREROLL_S = 20;
const autoStart = () => Math.min(man.valid_start + PREROLL_S * man.fs, man.valid_end - 1);
let bench, man, data, build, pairwise, worker, scope, raster, rose;
const lanes = {};                    // d -> main-thread copies of the worker's per-sample outputs
const roseAcc = { pl: new RoseAcc(), bl: new RoseAcc() };
let roseKey = "";
const sat = {};                      // d -> samples flagged PL_SAT by the kernel (clamp / saturation diagnostic)
const fade = { scope: null, raster: null };   // crossfades on a latency or gate change: {from, t0}
const FADE_MS = 280;
const motion = () => !reduced.matches;

function announce(text) {            // polite live region, at most once per 5 s
  const el = $("live"), now = performance.now();
  announce.pending = text;
  if (announce.timer) return;
  const wait = Math.max(0, 5000 - (now - (announce.last || -1e9)));
  announce.timer = setTimeout(() => { el.textContent = announce.pending; announce.last = performance.now(); announce.timer = null; }, wait);
}

function laneStore(d, n) {
  return (lanes[d] ??= { kflags: new Uint16Array(n), phase: new Uint16Array(n), amp: new Int32Array(n), dphi: new Int32Array(n),
    gshared: new Uint8Array(n), gopen: new Uint8Array(n), avail: 0 });
}

function onChunk(m) {
  const L = laneStore(m.d, man.n_samples);
  L.kflags.set(m.kflags, m.start); L.phase.set(m.phase, m.start); L.amp.set(m.amp, m.start); L.dphi.set(m.dphi, m.start);
  L.gshared.set(m.gshared, m.start); L.gopen.set(m.gopen, m.start);
  if (m.end > L.avail) {
    for (let i = Math.max(0, L.avail - m.start); i < m.kflags.length; i++) if (m.kflags[i] & SAT) sat[m.d] = (sat[m.d] || 0) + 1;
    L.avail = m.end;
  }
  stats.samples = m.processed;
  if (L.avail - (L.refAt || 0) >= 2500 || !L.ampRef) updateAmpRef(L);
}

/** Display scale for the PL trace, per latency lane: the 99.9th percentile of the kernel amplitude seen so far (every 3rd valid
 *  sample), so peaks almost never clip. Each latency has its own kernel state, so each lane keeps its own reference. */
function updateAmpRef(L) {
  const v = [];
  for (let i = 0; i < L.avail; i += 3) if (!(L.kflags[i] & ABS_WARMUP) && L.amp[i] > 0) v.push(L.amp[i]);
  if (v.length < 50) return;
  v.sort((a, b) => a - b);
  L.ampRef = v[Math.min(v.length - 1, Math.floor(0.999 * v.length))];
  L.refAt = L.avail;
}

function baseline() { return bench.baselines[S.baseIdx]; }   // same order as replay.json (checked); the benchmark renders without the replay
function plBytesFor(d, gate) { const L = lanes[d]; return L ? (gate === "shared" ? L.gshared : L.gopen) : new Uint8Array(0); }
function plBytes() { return plBytesFor(S.dAct, S.gate); }
function blBytes() { return data.lane[`${baseline()}|${S.dAct}|${S.gate}`]; }
const dTotSamples = (d = S.dAct) => man.configs[`d${d}`].d_tot_samples;
const mmss = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

// ---------------- static renders ----------------
function renderBenchHeader() {
  $("hdr-osf").innerHTML = osfTag(bench);
  $("rec-osf").innerHTML = osfTag(bench);   // the sealed record carries the same registration line
  $("prov-list").innerHTML = provenanceRows(bench, build, man);
  $("lb-class").innerHTML = `Benchmark, ${num("n_subjects", SRC.provenance, String(bench.n_subjects))} subjects`;
  $("hero-n").innerHTML = num("n_subjects", SRC.provenance, String(bench.n_subjects));
  $("lb-axis").insertAdjacentHTML("beforeend", lbAxis(bench));
  const [lo, hi] = lbDomain(bench);
  $("lb-table").style.setProperty("--gstep", `${((5 / (hi - lo)) * 100).toFixed(3)}%`);   // dot-plot gridlines every 5 degrees, as the axis
}
function renderHeader() {
  $("prov-list").innerHTML = provenanceRows(bench, build, man);
  $("replay-rule").innerHTML = `Replay subject ${esc(man.subject)}, chosen by rule: ${esc(bench.replay_subject_choice.rule)}`;
  $("scope-sub").textContent = `· ${man.subject} · ${man.session}`;
  $("rose-note").textContent = `${man.subject} only. 0° = trough. Grey: n < ${MIN_N}. Held-out row: whole S3 session, 10 ms, shared gate. ` +
    "Scope: raw EEG as fed to the kernel; PHASELOCK trace reconstructed from kernel amplitude and phase. Dotted: a sinusoid at the tracked frequency, not the AR forecast.";
  $("tl-dur").textContent = mmss(man.n_samples / man.fs);
  const tr = $("tl-track"), n = man.n_samples - 1;   // the scored window and a tick every 60 s on the fader
  tr.style.setProperty("--w0", (man.valid_start / n).toFixed(4));
  tr.style.setProperty("--ww", ((Math.min(man.valid_end, n) - man.valid_start) / n).toFixed(4));
  tr.style.setProperty("--tick", `${(((60 * man.fs) / n) * 100).toFixed(3)}%`);
}

function renderStatic() {   // BENCHMARK text that does not depend on the controls
  $("h1a").innerHTML = h1Line("H1a", bench.hypotheses.H1a);
  $("h1b").innerHTML = h1Line("H1b", bench.hypotheses.H1b, bench.h1b_yield);
  $("v-h1a").innerHTML = verdictCard("H1a", bench.hypotheses.H1a);
  $("v-h1b").innerHTML = verdictCard("H1b", bench.hypotheses.H1b);
  $("lat-line").innerHTML = latencyLine(bench);
  $("lb-notes").innerHTML = footnotes(bench).map((t) => `<li>${t}</li>`).join("");
  $("lb-foot").innerHTML = provenanceFooter(bench);
  $("tie-note").innerHTML = tieNote(ties(bench, pairwise, PRIMARY.d, PRIMARY.s));
  $("gate-meter").innerHTML = gatingMeter(bench);
  $("gate-notes").innerHTML = gatingNotes(bench);
  $("gate-table").innerHTML = gatingTable(bench);
}

/** The hero's error axis: the seven methods as dots on the shared degree axis, PHASELOCK in orange. The dots are kept and moved
 *  (CSS slides them) when the latency or jitter cell changes; a missing cell empties the axis. */
function heroAxis(rows) {
  const ax = $("hero-axis");
  if (!rows) { ax.innerHTML = ""; return; }
  if (!ax.querySelector(".ha-trk")) {
    ax.innerHTML = `<span class="ha-trk">${bench.methods.map((m) => `<span class="ha-dot${m === "PHASELOCK" ? " ours" : ""}" data-m="${m}"></span>`).join("")}<span class="ha-lab">PHASELOCK</span></span>${lbAxis(bench)}`;
  }
  const [lo, hi] = lbDomain(bench), X = (v) => Math.max(0, Math.min(100, ((v - lo) / (hi - lo)) * 100));
  for (const r of rows) {
    const x = `${X(r.mean_abs_deg).toFixed(2)}%`;
    ax.querySelector(`.ha-dot[data-m="${r.method}"]`).style.setProperty("--x", x);
    if (r.method === "PHASELOCK") ax.querySelector(".ha-lab").style.setProperty("--x", x);
  }
}

/** Leaderboard with a FLIP re-rank: rows slide to their new rank and dots slide along the shared axis. */
function renderLeaderboard() {
  const body = $("lb-body"), animate = motion() && body.children.length > 0;
  const before = new Map([...body.children].map((tr) => [tr.dataset.method, {
    top: tr.getBoundingClientRect().top, dot: tr.querySelector(".dot")?.getBoundingClientRect().left }]));
  const prevRank = $("hl-rank").textContent;
  const rows = rankRows(bench, S.dAct, S.sigma);
  body.innerHTML = leaderboardBody(bench, S.dAct, S.sigma, baseline());
  if (animate) {
    const dots = [];
    for (const tr of body.children) {
      const b = before.get(tr.dataset.method), dot = tr.querySelector(".dot");
      if (!b) continue;
      const dy = b.top - tr.getBoundingClientRect().top;
      if (dy) tr.style.transform = `translateY(${dy}px)`;
      if (dot && b.dot !== undefined) { const dx = b.dot - dot.getBoundingClientRect().left; if (dx) { dot.style.transform = `translateX(${dx}px)`; dots.push(dot); } }
    }
    body.offsetHeight;   // commit the inverted positions before playing
    for (const tr of body.children) { tr.classList.add("flip"); tr.style.transform = ""; }
    for (const dot of dots) dot.style.transform = "";
  }
  const rank = phaselockRank(bench, S.dAct, S.sigma);
  const hl = $("hl-rank");
  hl.textContent = rank === null ? DASH : String(rank);
  if (animate && hl.textContent !== prevRank) { hl.classList.remove("tick"); void hl.offsetWidth; hl.classList.add("tick"); }
  $("hl-of").textContent = String(bench.methods.length);
  heroAxis(rows);
  const primary = S.dAct === PRIMARY.d && S.sigma === PRIMARY.s;
  $("hero-cell").innerHTML = rows ? `Held-out mean error at the trough, <span class="nw">${primary ? "registered cell:" : "not the registered cell:"} <span class="num">${S.dAct}</span>&thinsp;ms, &sigma;&nbsp;<span class="num">${S.sigma}</span>&thinsp;ms</span>`
    : `No benchmark cell at <span class="num">${S.dAct}</span>&thinsp;ms, &sigma;&nbsp;<span class="num">${S.sigma}</span>&thinsp;ms`;
  document.body.classList.toggle("offcell", !primary);
  document.body.classList.toggle("gateoff", S.gate !== "shared");   // the well legend and the rose say so too   // gating and verdicts then say they show the registered cell
  $("hl-label").innerHTML = `<span class="nw">${rows ? "at" : "no benchmark cell at"} <span class="num">${S.dAct}&thinsp;ms</span>, &sigma;&nbsp;<span class="num">${S.sigma}&thinsp;ms</span>;</span> ` +
    (primary ? `<span class="nw">lower error is better</span>` : `<button type="button" class="linkish" id="btn-reset" title="Back to the registered cell (0)">Registered cell <kbd>0</kbd></button>`);
  drawTies(); sourceTabs();
  for (const tr of body.children) {   // a baseline row is a key: click or Enter puts that method in the live baseline lane
    if (!bench.baselines.includes(tr.dataset.method) || tr.dataset.method === baseline()) continue;
    tr.tabIndex = 0; tr.dataset.tip += " Click (or Enter) to put it in the live baseline lane.";
  }
  applyHot(); preview(null);
  document.querySelectorAll("#dact-seg button").forEach((b) => b.setAttribute("aria-pressed", String(Number(b.dataset.d) === S.dAct)));
  document.querySelectorAll("#sig-seg button").forEach((b) => b.setAttribute("aria-pressed", String(Number(b.dataset.s) === S.sigma)));
  if (rows) {
    const me = rows.find((r) => r.method === "PHASELOCK");
    announce(`PHASELOCK ranks ${me.rank} of ${rows.length}, mean error ${fmt(me.mean_abs_deg, 2)} degrees, at actuation latency ${S.dAct} milliseconds.`);
  }
}

/** Hovering a latency or jitter key previews that benchmark cell on the leaderboard: a dashed ghost where each method would sit, a
 *  hairline from its current dot, and PHASELOCK's rank there. Nothing changes until the key is pressed. */
function preview(d, s) {
  const rows = d === null || d === undefined ? null : rankRows(bench, d, s);
  const on = !!rows && !(d === S.dAct && s === S.sigma);
  if (!on) $("leaderboard").classList.remove("previewing");
  $("hl-label").hidden = on; $("lb-preview").hidden = !on;
  if (!on) return;
  const [lo, hi] = lbDomain(bench), X = (v) => Math.max(0, Math.min(100, ((v - lo) / (hi - lo)) * 100));
  for (const tr of $("lb-body").children) {
    const r = rows.find((x) => x.method === tr.dataset.method), trk = tr.querySelector(".trk");
    if (!r || !trk) continue;
    if (!trk.querySelector(".ghost")) trk.insertAdjacentHTML("beforeend", `<span class="gline"></span><span class="ghost"></span>`);
    const x = parseFloat(trk.style.getPropertyValue("--x")), gx = X(r.mean_abs_deg);
    trk.style.setProperty("--gx", `${gx.toFixed(2)}%`); trk.style.setProperty("--g0", `${Math.min(x, gx).toFixed(2)}%`); trk.style.setProperty("--gw", `${Math.abs(gx - x).toFixed(2)}%`);
  }
  void $("lb-body").offsetWidth;   // new ghosts start on their dots, then slide to the previewed cell
  $("leaderboard").classList.add("previewing");
  const me = rows.find((r) => r.method === "PHASELOCK");
  $("lb-preview").innerHTML = `<span class="nw">Preview <span class="num">${d}</span>&thinsp;ms, &sigma;&nbsp;<span class="num">${s}</span>&thinsp;ms:</span> ` +
    `<span class="nw">would rank ${num("preview_rank", SRC.leaderboard, String(me.rank))} of ${rows.length}</span>`;
}

/** Leaderboard rows and live lanes are the same methods: the hovered row lights its lane and rose layer and dims the other. */
function applyHot() {
  for (const tr of $("lb-body").children) tr.classList.toggle("hot", tr.dataset.method === S.hot);
  $("lb-body").classList.toggle("has-hot", !!S.hot);
  if (rose) rose.hotLane = S.hot === "PHASELOCK" ? "pl" : S.hot && S.hot === baseline() ? "bl" : null;
}
function setHot(m) {
  if (m === S.hot) return;
  S.hot = m; applyHot();
  if (!S.ready) return;
  if (!m) { idleStatus(); return; }
  reading(m === "PHASELOCK" ? "PHASELOCK: the solid lane and the filled rose, computed now by the kernel"
    : m === baseline() ? `${m}: the dashed lane and the rose outline, precomputed for this subject`
    : `${m} is not in the live lanes: click its row to put it in the baseline lane`);
}
const hotLane = () => (S.hot === "PHASELOCK" ? "pl" : S.hot && S.hot === baseline() ? "bl" : null);
/** The line under the screen: a reading (trigger, wedge, row) while something is hovered, the idle hint otherwise. */
function reading(text) { const t = $("raster-status"); t.parentElement.classList.add("reading"); t.textContent = text; }
function idleStatus() { const t = $("raster-status"); t.parentElement.classList.remove("reading"); t.textContent = status.idle; }
const phaseWords = (e) => (Math.abs(e) < 0.5 ? "at the trough" : `${fmt(Math.abs(e), 0)}° ${e < 0 ? "before" : "after"} the trough`);
function spanWords(a, b) {
  const side = (v) => `${Math.abs(v)}° ${v < 0 ? "before" : "after"}`;
  if (a < -180) return `${180 - (b - a) / 2}° to 180° either side (the peak)`;
  if (a < 0 && b > 0) return `${side(a)} to ${side(b)} the trough`;
  return a < 0 ? `${-b}° to ${-a}° before the trough` : `${a}° to ${b}° after the trough`;
}
/** Hovered rose wedge: how many live triggers of each lane landed in it (the raster keeps those triggers bright). */
function wedgeStatus() {
  const k = rose.hotKey;
  const inW = (acc) => { let n = 0; for (let b = 0; b < BINS; b++) if (rose.wedgeOfBin(b) === k) n += acc.counts[b]; return n; };
  const [a, b] = rose.wedgeSpan(k);
  reading(`Wedge ${spanWords(a, b)}: PHASELOCK ${inW(roseAcc.pl)}, ${baseline()} ${inW(roseAcc.bl)} live triggers so far (bright in the raster)`);
}

/** Tie brackets beside the method names (primary cell only; elsewhere the note says why there are none). */
function drawTies() {
  const svg = $("lb-ties"), T = ties(bench, pairwise, S.dAct, S.sigma);
  const wrap = $("lb-wrap").getBoundingClientRect();
  const rowsByRank = new Map([...$("lb-body").children].map((tr) => [Number(tr.querySelector("[data-metric^=rank_]")?.textContent), tr]));
  let s = "";
  for (const el of $("lb-body").querySelectorAll(".tie-sr")) el.remove();
  for (const t of T) {
    const a = rowsByRank.get(t.ranks[0]), b = rowsByRank.get(t.ranks[1]);
    if (!a || !b) continue;
    for (const [row, other] of [[a, t.ranks[1]], [b, t.ranks[0]]]) row.querySelector("th")?.insertAdjacentHTML("beforeend", `<span class="visually-hidden tie-sr">, tied with rank ${other} (descriptive)</span>`);
    const ya = a.offsetTop + a.offsetHeight / 2 + $("lb-table").offsetTop, yb = b.offsetTop + b.offsetHeight / 2 + $("lb-table").offsetTop;
    const cell = a.children[2], x = cell.offsetLeft + 6;   // left edge of the track column (dots never sit this low: axis minimum)
    s += `<path d="M${x + 6} ${ya}H${x}V${yb}H${x + 6}"/><text x="${x - 5}" y="${(ya + yb) / 2 + 4}" text-anchor="end">TIE</text>`;
  }
  svg.setAttribute("viewBox", `0 0 ${wrap.width} ${wrap.height}`);
  svg.innerHTML = s;
  $("lb-note").innerHTML = leaderboardNote(bench, S.dAct, S.sigma, T, !!pairwise);
}

function renderControls() {
  if (!man) return;
  const cfg = man.configs[`d${S.dAct}`];
  const cmpMs = Math.round((cfg.d_tot_s - S.dAct / 1000) * 10000) / 10, dtotMs = Math.round(cfg.d_tot_s * 10000) / 10;
  $("seg-cmp").textContent = String(cmpMs); $("seg-act").textContent = String(S.dAct);
  $("seg-total").textContent = String(dtotMs); $("seg-total-mini").textContent = String(dtotMs);
  $("sig-val").textContent = String(S.sigma);
  document.querySelectorAll("#gate-seg button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.gate === S.gate)));
  document.querySelectorAll("#speed-seg button").forEach((b) => b.setAttribute("aria-pressed", String(Number(b.dataset.speed) === S.speed)));
  $("base-select").value = baseline();
  $("lg-base").textContent = baseline();
  $("play-label").textContent = S.playing ? "Pause" : "Play";
  $("badge-paused").hidden = S.playing;
  $("btn-play").setAttribute("aria-label", S.playing ? "Pause" : "Play");
  document.body.classList.toggle("playing", S.playing);
  const sb = $("badge-speed");
  sb.hidden = S.speed === 1 || !S.playing;   // one state badge at a time: PAUSED wins
  document.body.classList.toggle("fast", S.speed !== 1);
  document.body.classList.toggle("state-badge", S.speed !== 1 || !S.playing);
  document.body.classList.toggle("paused", !S.playing);   // a PAUSED or 8× badge is in the header
  sb.textContent = `${S.speed}× replay`;
}

function renderDataView() {
  $("strip").innerHTML = pairedStrip(bench, baseline(), 700, 170, man?.subject);
  $("subj-table").innerHTML = subjectTable(bench, baseline(), man.subject);
  $("gate-svg").innerHTML = gatingSvg(bench, 700, 190, 12);
  $("src-table").innerHTML = sourceList(bench, mainViewNumbers());
}

/** Every number on the main view with a readable label, for the drawer's per-number source list. */
function mainViewNumbers() {
  const out = [];
  for (const el of document.querySelectorAll(NUM_SEL)) {
    if (!el.getClientRects().length) continue;
    const plate = el.closest("section, header"), panel = plate?.querySelector("h2")?.textContent || (plate?.id === "header" ? "Header" : "");
    const tr = el.closest("tr"), td = el.closest("td");
    const NAMES = { d_tot_ms: "D_tot, ms", kernel_sat_count: "kernel SAT count", replay_time_s: "replay time, s", headline_rank: "PHASELOCK rank",
      n_methods: "methods", n_subjects: "held-out subjects", osf_id: "OSF registration", matched_yield: "matched yield", amp_vs_random: "gain over random",
      oracle_headroom: "oracle headroom", top3_spread: "top-3 spread", br_random: "random gate error", br_gate: "amplitude gate error", br_oracle: "oracle gate error",
      rose_pl_n: "live triggers, PHASELOCK", rose_bl_n: `live triggers, ${baseline()}`, rose_pl_abs: "live so far, PHASELOCK", rose_bl_abs: `live so far, ${baseline()}`,
      rose_pl_row_abs: "held-out, PHASELOCK (10 ms)", rose_bl_row_abs: `held-out, ${baseline()} (10 ms)` };
    let label = NAMES[el.dataset.metric] || el.dataset.metric.replace(/^(h1[ab])_/, (m, h) => `${h.toUpperCase()} `).replace(/^rose_(pl|bl)_/, (m, l) => `rose ${l === "pl" ? "PHASELOCK" : baseline()} `).replace(/_/g, " ");
    if (tr && td && tr.dataset.method) label = `${tr.dataset.method} · ${$("lb-table").tHead.rows[0].cells[td.cellIndex]?.textContent.trim()}`;
    else { const k = el.closest(".m-fig, .v-fig")?.querySelector(".k"); if (k) label = k.textContent.trim(); }
    out.push({ panel, label, value: el.textContent.trim(), source: el.dataset.source, metric: el.dataset.metric });
  }
  return out;
}

// ---------------- actions ----------------
function setLatency(d) {
  if (!bench.d_acts_ms.includes(d) || d === S.dAct) return;
  if (motion()) { fade.scope = { from: S.dAct, t0: performance.now() }; fade.raster = { from: { d: S.dAct, gate: S.gate, base: baseline() }, t0: performance.now() }; }
  S.dAct = d; roseKey = ""; raster.resetPulses();
  worker?.postMessage({ type: "latency", d });
  renderLeaderboard(); renderControls(); syncUrl();
}
function stepLatency(dir) { const g = bench.d_acts_ms, i = g.indexOf(S.dAct) + dir; if (i >= 0 && i < g.length) setLatency(g[i]); }
function setSigma(s) {
  if (!bench.sigmas_ms.includes(s) || s === S.sigma) return;   // only the sigma cells the benchmark has
  S.sigma = s; renderLeaderboard(); renderControls(); syncUrl();
}
function play(on) {
  S.playing = on; stats.playing = on;
  worker.postMessage({ type: on ? "play" : "pause" });
  if (on) S.head = { head: S.cursor, t: performance.now() };
  renderControls();
}
function seek(sample) {
  S.cursor = Math.max(0, Math.min(sample, man.n_samples - 1));
  S.head = { head: S.cursor, t: performance.now() };
  raster.resetPulses();
  worker.postMessage({ type: "seek", sample: S.cursor });
}
function restart() {
  S.cursor = 0; S.head = { head: 0, t: performance.now() }; roseKey = ""; raster.resetPulses();
  worker.postMessage({ type: "restart" }); announce("Restarted.");
  seek(autoStart());     // restart where scoring has begun (plus the pre-roll), so the rose never sits at n = 0
}
function setBaseline(i) {
  if (i === S.baseIdx) return;
  if (motion()) fade.raster = { from: { d: S.dAct, gate: S.gate, base: baseline() }, t0: performance.now() };
  S.baseIdx = i; roseKey = ""; raster.resetPulses(); renderControls(); renderLeaderboard(); syncUrl();
  if ($("audit").open) renderDataView();
  announce(`Baseline lane: ${baseline()}.`);
}
function cycleBaseline() { setBaseline((S.baseIdx + 1) % man.baselines.length); }
function setGate(gate) {
  if (gate === S.gate) return;
  if (motion()) fade.raster = { from: { d: S.dAct, gate: S.gate, base: baseline() }, t0: performance.now() };
  S.gate = gate; roseKey = ""; raster.resetPulses(); renderControls(); syncUrl();
  document.body.classList.toggle("gateoff", S.gate !== "shared");
  announce(`Gate ${S.gate === "shared" ? "shared" : "off"}, applied to every lane.`);
}
function toggleGate() { setGate(S.gate === "shared" ? "open" : "shared"); }
function registeredCell() {     // 10 ms, sigma 0, shared gate, c-ecHT, 1x: the registered primary cell and the default view
  setGate("shared"); setBaseline(Math.max(0, man.baselines.indexOf("c-ecHT"))); setSpeed(1);
  if (S.sigma !== PRIMARY.s) setSigma(PRIMARY.s);
  if (S.dAct !== PRIMARY.d) setLatency(PRIMARY.d);
  status("Registered cell: 10 ms, σ 0 ms, gate shared, c-ecHT, 1×.");
}
function toggleSources(on) {
  const v = on ?? !document.body.classList.contains("show-sources");
  document.body.classList.toggle("show-sources", v);
  $("btn-sources").setAttribute("aria-pressed", String(v));
  sourceTabs(); syncUrl();
  status(v ? "Sources on: hover any number to see its results file." : "Sources off.");
}
/** While Sources is on, every number on the main view takes focus, so the keyboard reaches the same lookup as the pointer. */
function sourceTabs() {
  const on = document.body.classList.contains("show-sources");
  for (const el of document.querySelectorAll(NUM_SEL)) {
    if (on && !el.hasAttribute("tabindex")) { el.setAttribute("tabindex", "0"); el.dataset.srcTab = "1"; }
    else if (!on && el.dataset.srcTab) { el.removeAttribute("tabindex"); delete el.dataset.srcTab; }
  }
}
/** Transient status as a toast under the header (a polite live region): visible to the room and above the drawer. */
function status(text) {
  const t = $("toast");
  t.textContent = text; t.hidden = false;
  placeToast();
  requestAnimationFrame(() => t.classList.add("on"));
  clearTimeout(status.t);
  status.t = setTimeout(() => { t.classList.remove("on"); setTimeout(() => { if (!t.classList.contains("on")) t.hidden = true; }, 260); }, 2800);
}
/** The toast sits over the bottom of the live well (clamped to the viewport), or in the drawer head while the drawer is open; called again whenever either moves. */
function placeToast() {
  const t = $("toast");
  if (t.hidden) return;
  if ($("audit").open) {
    const a = $("audit-title").getBoundingClientRect(), c = $("audit-close").getBoundingClientRect(), hd = $("audit").querySelector(".drawer-head").getBoundingClientRect();
    t.classList.add("in-drawer"); t.style.maxWidth = `${Math.round(c.left - a.right - 24)}px`;
    t.style.left = `${Math.round((a.right + c.left) / 2)}px`;
    t.style.top = `${Math.round(hd.top + (hd.height - t.offsetHeight) / 2)}px`;
  } else {
    const w = $("well").getBoundingClientRect();
    t.classList.remove("in-drawer"); t.style.maxWidth = "";
    t.style.left = `${Math.round(w.left + w.width / 2)}px`;
    const top = $("header").getBoundingClientRect().bottom + 12;   // the page scrolls: keep the toast on screen when the scope is not
    t.style.top = `${Math.round(Math.max(top, Math.min(w.bottom - t.offsetHeight - 48, innerHeight - t.offsetHeight - 16)))}px`;
  }
}
/** The view is citable: cell, gate, baseline, speed, Sources and the open drawer section live in the URL (defaults omitted). */
function syncUrl() {
  if (!bench) return;
  const q = new URLSearchParams();
  if (!AUTOPLAY) q.set("autoplay", "0");
  if (S.dAct !== PRIMARY.d) q.set("d", S.dAct);
  if (S.sigma !== PRIMARY.s) q.set("sigma", S.sigma);
  if (S.gate !== "shared") q.set("gate", "off");
  if (baseline() !== "c-ecHT") q.set("base", baseline());
  if (S.speed !== 1) q.set("speed", S.speed);
  if (document.body.classList.contains("show-sources")) q.set("sources", "1");
  if ($("audit").open) q.set("audit", openAudit.section || "runs");
  const qs = q.toString();
  history.replaceState(null, "", qs ? `?${qs}` : location.pathname);
}
function readUrl() {
  const d = Number(params.get("d")), sg = Number(params.get("sigma")), b = bench.baselines.indexOf(params.get("base"));
  if (params.has("d") && bench.d_acts_ms.includes(d)) S.dAct = d;   // Number(null) is 0, a valid latency: require the parameter
  if (params.has("sigma") && bench.sigmas_ms.includes(sg)) S.sigma = sg;
  if (params.get("gate") === "off") S.gate = "open";
  if (b >= 0) S.baseIdx = b;
}
function setSpeed(sp) { S.speed = sp; stats.speed = sp; S.head = { head: S.cursor, t: performance.now() }; worker?.postMessage({ type: "speed", speed: sp }); renderControls(); syncUrl(); }
function openAudit(section) {
  const d = $("audit");
  renderDataView();
  if (!d.open) { openAudit.from = openAudit.byPointer ? null : document.activeElement; d.show(); $("audit-close").focus({ focusVisible: !openAudit.byPointer }); placeToast(); }
  openAudit.byPointer = false;
  openAudit.section = section ? section.replace(/^a-/, "") : "runs";
  const target = section ? $(section) : null;
  if (target) { target.scrollIntoView({ block: "start", behavior: "instant" }); target.focus({ preventScroll: true }); }
  openAudit.spy?.(); syncUrl();
}

/** Controls that need only the benchmark (they keep working if the live replay cannot start). */
function bindBenchUi() {
  $("dact-seg").innerHTML = bench.d_acts_ms.map((d) => `<button type="button" data-d="${d}" aria-pressed="false" title="Actuation latency ${d} ms ([ ])"><span class="num">${d}</span> ms</button>`).join("");
  $("dact-seg").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) setLatency(Number(b.dataset.d)); });
  $("sig-seg").innerHTML = bench.sigmas_ms.map((s) => `<button type="button" data-s="${s}" aria-pressed="false" title="Jitter sigma ${s} ms: benchmark cell"><span class="num">${s}</span> ms</button>`).join("");
  $("sig-seg").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) setSigma(Number(b.dataset.s)); });
  $("speed-seg").innerHTML = SPEEDS.map((sp) => `<button type="button" data-speed="${sp}" aria-pressed="${sp === 1}"><span class="num">${sp}</span>&times;</button>`).join("");
  $("base-select").innerHTML = bench.baselines.map((m) => `<option value="${esc(m)}">${esc(m)}</option>`).join("");
  $("base-select").value = baseline();
  const keyPreview = (seg, cell) => {
    const on = (e) => { const b = e.target.closest("button"); if (b) preview(...cell(b)); };
    seg.addEventListener("pointerover", on); seg.addEventListener("focusin", on);
    seg.addEventListener("pointerleave", () => preview(null)); seg.addEventListener("focusout", () => preview(null));
  };
  keyPreview($("dact-seg"), (b) => [Number(b.dataset.d), S.sigma]);
  keyPreview($("sig-seg"), (b) => [S.dAct, Number(b.dataset.s)]);
  const lb = $("lb-body");
  const pick = (tr, byKey) => {
    const m = tr.dataset.method, i = bench.baselines.indexOf(m);
    if (i < 0 || !S.ready) return;
    setBaseline(i); S.hot = null; setHot(m);
    if (byKey) lb.querySelector(`tr[data-method="${m}"]`)?.focus();
  };
  lb.addEventListener("pointerover", (e) => { const tr = e.target.closest("tr"); if (tr) setHot(tr.dataset.method); });
  lb.addEventListener("pointerleave", () => setHot(null));
  lb.addEventListener("focusin", (e) => { const tr = e.target.closest("tr"); if (tr) setHot(tr.dataset.method); });
  lb.addEventListener("focusout", (e) => { if (!lb.contains(e.relatedTarget)) setHot(null); });
  lb.addEventListener("click", (e) => { const tr = e.target.closest("tr[tabindex]"); if (tr) pick(tr, false); });
  lb.addEventListener("keydown", (e) => { const tr = e.target.closest("tr[tabindex]"); if (tr && e.key === "Enter") { e.preventDefault(); pick(tr, true); } });
  bindDocs();
}

/** Live-replay controls. */
function bindUi() {
  $("speed-seg").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) setSpeed(Number(b.dataset.speed)); });
  $("gate-seg").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) setGate(b.dataset.gate); });
  const sel = $("base-select");
  let selPointer = false;
  sel.addEventListener("pointerdown", () => { selPointer = true; });
  sel.addEventListener("change", () => { setBaseline(bench.baselines.indexOf(sel.value)); if (selPointer) sel.blur(); selPointer = false; });
  sel.addEventListener("blur", () => { selPointer = false; });
  $("btn-play").onclick = () => play(!S.playing); $("btn-restart").onclick = restart;
  const sc = $("scrub"), trk = $("tl-track"), bub = $("tl-bubble");
  sc.max = String(man.n_samples - 1);
  const scrubAt = () => {   // the thumb carries its own time while dragged
    const v = Number(sc.value), f = v / (man.n_samples - 1), t = v / man.fs;
    trk.style.setProperty("--pf", f.toFixed(4)); trk.style.setProperty("--p", `${(f * 100).toFixed(2)}%`);
    bub.textContent = `${mmss(t)}.${Math.floor((t % 1) * 10)}`;
  };
  sc.addEventListener("pointerdown", () => { trk.classList.add("dragging"); scrubAt(); });
  addEventListener("pointerup", () => trk.classList.remove("dragging"));
  sc.addEventListener("input", () => { seek(Number(sc.value)); scrubAt(); });
  // raster trigger -> its rose wedge and exact phase on the rim
  const rc = $("raster");
  const hover = (e) => {
    const r = rc.getBoundingClientRect(), h = raster.hit(e.clientX - r.left, e.clientY - r.top, S.cursor);
    rose.hot = null; S.hotFire = null;
    if (!h) { reading(status.idle); return; }
    let txt = `${h.lane === 0 ? "PHASELOCK" : baseline()} at t = ${(h.i / man.fs).toFixed(3)} s: ${reasonText(h.byte)}`;
    if (h.byte & FIRE) {
      const e2 = fireErr(h.lane === 0 ? plBytes() : blBytes(), data.gt2, h.i, dTotSamples(), man.valid_start, man.valid_end);
      if (e2 === null) txt += " (not scored)";
      else { txt += `, ${phaseWords(e2)}; its rose wedge is lit`; rose.hot = { deg: e2, ours: h.lane === 0 }; S.hotFire = { ours: h.lane === 0, i: h.i }; }
    }
    reading(txt);
  };
  rc.addEventListener("mousemove", hover);
  rc.addEventListener("mouseleave", () => { rose.hot = null; S.hotFire = null; idleStatus(); });
  $("raster-wrap").addEventListener("focus", () => {
    const i = Math.floor(S.cursor), b = plBytes()[i] || 0;
    reading(`PHASELOCK at t = ${(i / man.fs).toFixed(3)} s: ${reasonText(b)} (bitmask ${b & 127})`);
  });
  $("raster-wrap").addEventListener("blur", idleStatus);
  // rose wedge -> the raster triggers that landed in it
  const rv = $("rose");
  rv.addEventListener("mousemove", (e) => {
    const r = rv.getBoundingClientRect(), k = rose.wedgeAt(e.clientX - r.left, e.clientY - r.top);
    if (k === rose.hotKey) return;
    rose.hotKey = k;
    if (k === null) idleStatus(); else wedgeStatus();
  });
  rv.addEventListener("mouseleave", () => { rose.hotKey = null; idleStatus(); });
  // the latency keys and the D_tot readout light each other; the gate key, the gated stretches and the amplitude-gate figure likewise
  const link = (els, cls) => { for (const el of els) if (el) {
    el.addEventListener("pointerenter", () => document.body.classList.add(cls)); el.addEventListener("pointerleave", () => document.body.classList.remove(cls));
    el.addEventListener("focusin", () => document.body.classList.add(cls)); el.addEventListener("focusout", () => document.body.classList.remove(cls));
  } };
  link([$("dact-seg")], "hl-lat"); link([document.querySelector(".readout.dtot")], "hl-dtot");
  link([$("gate-seg"), document.querySelector("#gate-meter .m-fig.gate")], "hl-gate");
}

/** Drawer, help, Sources, tooltips, copy and the keyboard: none of them depend on the live replay. */
function bindDocs() {
  status.idle = $("raster-status").textContent;
  $("btn-audit").onclick = (e) => { if ($("audit").open) { $("audit").close(); return; } openAudit.byPointer = e.detail > 0; openAudit(); };
  $("audit").addEventListener("toggle", () => {
    $("btn-audit").setAttribute("aria-expanded", String($("audit").open));
    $("p-scope").inert = $("audit").open;   // the drawer covers the live column: nothing behind it takes focus (shortcut keys still work)
  });
  $("audit-close").onclick = () => $("audit").close();
  // keyboard users get focus back on the opener; pointer users get it on the page, so Space stays play/pause
  addEventListener("resize", placeToast);
  $("audit").addEventListener("close", () => { placeToast(); const f = openAudit.from; if (f && f.focus) f.focus(); else document.activeElement?.blur(); syncUrl(); });
  $("help").addEventListener("close", () => { if (helpByPointer) document.activeElement?.blur(); helpByPointer = false; });
  $("btn-sources").onclick = () => toggleSources();
  $("hl-label").addEventListener("click", (e) => { if (e.target.closest("#btn-reset")) registeredCell(); });
  // a pointer click must not leave a control focused: Space would re-activate it instead of play/pause (keyboard users keep focus)
  document.addEventListener("click", (e) => { const b = e.target.closest("button"); if (b && e.detail > 0 && !b.closest("dialog")) b.blur(); });
  document.addEventListener("click", (e) => {
    const c = e.target.closest(".copy"); if (!c) return;
    const manual = () => {   // clipboard refused (permissions, insecure origin): select the value so Cmd/Ctrl+C copies it
      const v = c.previousElementSibling, r = document.createRange();
      r.selectNodeContents(v); const sel = getSelection(); sel.removeAllRanges(); sel.addRange(r);
      c.textContent = `Selected: press ${/Mac|iPhone|iPad/.test(navigator.platform) ? "\u2318C" : "Ctrl+C"}`; setTimeout(() => { c.textContent = "Copy"; }, 3000);
    };
    if (!navigator.clipboard) { manual(); return; }
    navigator.clipboard.writeText(c.dataset.copy).then(() => { c.textContent = "Copied"; setTimeout(() => { c.textContent = "Copy"; }, 1500); }, manual);
  });
  bindTips();
  // drawer nav marks the section whose top has scrolled past the top of the drawer body (the last one when scrolled to the end)
  const body = $("audit-body"), secs = [...body.querySelectorAll(":scope > section")];
  const spy = () => {
    const y = body.scrollTop + 24, end = body.scrollTop + body.clientHeight >= body.scrollHeight - 2;
    const cur = end ? secs[secs.length - 1] : secs.filter((sec) => sec.offsetTop - body.offsetTop <= y).pop() || secs[0];
    document.querySelectorAll(".drawer-nav a").forEach((a) => { if (a.getAttribute("href") === `#${cur.id}`) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current"); });
  };
  body.addEventListener("scroll", spy, { passive: true });
  openAudit.spy = spy;
  $("audit").addEventListener("toggle", spy);
  $("btn-help").onclick = (e) => { helpByPointer = e.detail > 0; $("help").showModal(); };
  new ResizeObserver(() => drawTies()).observe($("lb-wrap"));
  document.addEventListener("keydown", onKey);
}

function onKey(e) {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  if ($("help").open) {
    if (e.key === "?") $("help").close();
    else if (e.key === "d" || e.key === "D") { e.preventDefault(); $("help").close(); openAudit("a-data"); }
    return;
  }
  if ($("audit").open) {   // non-modal: the page stays usable beside it (Sources hover on the audited column)
    if (e.key === "Escape" || e.key === "d" || e.key === "D") { e.preventDefault(); $("audit").close(); return; }
  }
  const t = e.target, tag = t.tagName, isRange = tag === "INPUT" && t.type === "range";
  if (!S.ready && /^( |Spacebar|ArrowLeft|ArrowRight|,|\.|g|G|b|B|f|F|r|R)$/.test(e.key)) return;   // live replay not running
  if (tag === "SELECT") return;
  const k = e.key;
  if (k === " " || k === "Spacebar") { if (tag === "BUTTON") return; e.preventDefault(); play(!S.playing); return; }
  if (k === "ArrowLeft" || k === "ArrowRight") {
    if (isRange) return;
    if (!S.playing) { e.preventDefault(); seek(S.cursor + (k === "ArrowRight" ? 1 : -1) * man.fs); }
    else status("Stepping works while paused: press Space, then the arrow keys (1 s) or , and . (one sample).");
    return;
  }
  if (k === "," || k === ".") { if (!S.playing) seek(Math.floor(S.cursor) + (k === "." ? 1 : -1)); return; }
  if (k === "[" || k === "]") { stepLatency(k === "]" ? 1 : -1); return; }   // grid is {0, 10, 20} ms: Shift steps the same grid
  if (k === "{" || k === "}") { stepLatency(k === "}" ? 1 : -1); return; }
  if ((k === "g" || k === "G") && !e.shiftKey) { toggleGate(); return; }   // Caps Lock G still toggles
  if (k === "G") { status("Own gate is not replayed here. Its pre-registered result, H1b LOSS, is in the verdict strip."); return; }
  if (k === "0") { registeredCell(); return; }
  if (k === "j" || k === "J") { setSigma(S.sigma === bench.sigmas_ms[0] ? bench.sigmas_ms[bench.sigmas_ms.length - 1] : bench.sigmas_ms[0]); return; }
  if (k === "f" || k === "F") { setSpeed(S.speed === SPEEDS[0] ? SPEEDS[SPEEDS.length - 1] : SPEEDS[0]); return; }
  if (k === "s" || k === "S") { toggleSources(); return; }
  if (k === "b" || k === "B") { cycleBaseline(); return; }
  if (k === "d" || k === "D") { openAudit("a-data"); return; }
  if (k === "r" || k === "R") { restart(); return; }
  if (k === "?") { helpByPointer = false; $("help").showModal(); return; }
  if (k >= "1" && k <= "4") { if ((k === "1" || k === "3") && $("audit").open) { $("audit").close(); $("p-scope").inert = false; } $(["p-scope", "leaderboard", "p-rose", "p-gate"][Number(k) - 1]).focus(); }
}

// ---------------- frame loop ----------------
let lastRose = 0, lastScrub = 0, rawRefUv = 100, barUv = 50;
const fpsWin = { t0: 0, n: 0 };

function updateRose(now) {
  const L = lanes[S.dAct];
  if (!L) return;
  const key = `${S.dAct}|${S.gate}|${baseline()}`;
  const cur = Math.floor(S.cursor);
  const fresh = key !== roseKey || cur < roseAcc.pl.scanned;
  if (fresh) { roseAcc.pl.reset(); roseAcc.bl.reset(); roseKey = key; }
  const dt = dTotSamples();
  roseAcc.pl.scan(plBytes(), data.gt2, Math.min(cur, L.avail), dt, man.valid_start, man.valid_end);
  roseAcc.bl.scan(blBytes(), data.gt2, cur, dt, man.valid_start, man.valid_end);
  const sp = roseAcc.pl.stats(), sb = roseAcc.bl.stats(), src = SRC.replay + "#live";
  rose.setTarget(roseAcc.pl.counts, roseAcc.bl.counts, { pl: sp, bl: sb }, now, fresh);
  $("rose-stats").classList.toggle("small", !!rose.small);
  if (!fresh && sp.n > (updateRose.n || 0) && motion()) {   // a PHASELOCK trigger just landed: the rose's LIVE mark answers the raster ring
    const dot = document.querySelector("#p-rose .dclass.live"); dot.classList.add("hit"); setTimeout(() => dot.classList.remove("hit"), 360);
  }
  updateRose.n = sp.n;
  if (rose.hotKey !== null) wedgeStatus();   // the hovered wedge's counts keep up with the replay

  const hr = bench.replay_subject_rows || {}, HS = SRC.subjectRows;
  const cols = [["pl", "PHASELOCK", sp, hr.PHASELOCK], ["bl", baseline(), sb, hr[baseline()]]];
  // the markup is built once per baseline; each tick only rewrites the numbers, so focus and text selection survive
  if (rose.statsKey !== baseline()) {
    rose.statsKey = baseline();
    $("rose-stats").innerHTML = `<span class="hd subj">${esc(man.subject)}</span><span class="hd n">n</span><span class="hd term" tabindex="0" data-tip="Mean error at the trough of the triggers replayed so far (${esc(man.subject)}, live, at the latency and gate selected now). At 10 ms with the shared gate it is the same cell as the held-out column, and the hairline under each value shows the triggers so far against the held-out row's count.">live<span class="sf"> so far</span></span>` +
      `<span class="hd ho term" tabindex="0" data-tip="${esc(man.subject)}'s own held-out row (whole S3 session, 10 ms, shared gate), not the 40-subject leaderboard mean"><span class="ho-l">held-out</span><span class="ho-c"><span class="cm">,</span> 10&thinsp;ms</span></span>` +
      cols.map((c) => `<span class="k ${c[0]}">${esc(c[1])}</span>` +
        `<span class="v n" data-lv="${c[0]}">${num(`rose_${c[0]}_n`, src, DASH)}</span>` +
        `<span class="v" data-lv="${c[0]}">${num(`rose_${c[0]}_abs`, src, DASH)}&deg;</span>` +
        `<span class="v ho">${c[3] ? num(`rose_${c[0]}_row_abs`, HS, fmt(c[3].mean_abs_deg, 1)) : DASH}&deg;</span>`).join("");
    const held = (c, f) => `<td>${c[3] ? f(c) : DASH}</td>`;
    $("rose-table").innerHTML = `<table><caption class="visually-hidden">Live replay statistics beside the held-out row of this subject</caption>` +
      `<thead><tr><th scope="col"></th>${cols.map((c) => `<th scope="col">${esc(c[0] === "pl" ? "PHASELOCK (solid)" : `${c[1]} (dashed)`)}</th>`).join("")}</tr></thead><tbody>` +
      `<tr><th scope="row">live n so far</th>${cols.map((c) => `<td data-lv="${c[0]}">${num(`rose_${c[0]}_n_t`, src, DASH)}<span class="lt"></span></td>`).join("")}</tr>` +
      `<tr><th scope="row">live |err| &deg;</th>${cols.map((c) => `<td data-lv="${c[0]}">${num(`rose_${c[0]}_abs_t`, src, DASH)}</td>`).join("")}</tr>` +
      `<tr><th scope="row">bias, circular mean</th>${cols.map((c) => `<td data-lv="${c[0]}">${num(`rose_${c[0]}_bias`, src, DASH)}</td>`).join("")}</tr>` +
      `<tr><th scope="row">SD &deg;</th>${cols.map((c) => `<td data-lv="${c[0]}">${num(`rose_${c[0]}_sd`, src, DASH)}</td>`).join("")}</tr>` +
      `<tr><th scope="row">held-out |err| &deg; (10&thinsp;ms, shared gate)</th>${cols.map((c) => held(c, (x) => num(`rose_${x[0]}_row_abs_t`, HS, fmt(x[3].mean_abs_deg, 1)))).join("")}</tr>` +
      `<tr><th scope="row">held-out n (10&thinsp;ms, shared gate)</th>${cols.map((c) => held(c, (x) => num(`rose_${x[0]}_row_n`, HS, String(x[3].n_fired)))).join("")}</tr></tbody></table>`;
    if ($("audit").open) requestAnimationFrame(renderDataView);   // the per-number list gains the rose rows built just now
  }
  const put = (metric, text) => { for (const el of document.querySelectorAll(`[data-metric="${metric}"]`)) if (el.textContent !== text) el.textContent = text; };
  if ($("audit").open) for (const td of document.querySelectorAll("#src-table td[data-m]")) {   // the per-number list tracks the live values while open
    const el = document.querySelector(`#main [data-metric="${td.dataset.m}"], #header [data-metric="${td.dataset.m}"]`);
    if (el && td.textContent !== el.textContent.trim()) td.textContent = el.textContent.trim();
  }
  for (const c of cols) {
    const st = c[2], low = st.n < MIN_N;
    put(`rose_${c[0]}_n`, String(st.n)); put(`rose_${c[0]}_n_t`, String(st.n));
    put(`rose_${c[0]}_abs`, fmt(st.meanAbs, 1)); put(`rose_${c[0]}_abs_t`, fmt(st.meanAbs, 1));
    put(`rose_${c[0]}_bias`, Number.isFinite(st.bias) ? `${fmt(Math.abs(st.bias), 1)}° ${st.bias < 0 ? "before" : "after"} the trough` : DASH); put(`rose_${c[0]}_sd`, fmt(st.sd, 1));
    for (const el of document.querySelectorAll(`[data-lv="${c[0]}"]`)) el.classList.toggle("dim", low);
    // progress hairline under the live value: triggers so far against the held-out row's count (same cell only: 10 ms, shared gate)
    const same = S.dAct === PRIMARY.d && S.gate === "shared" && c[3]?.n_fired;
    const cell = document.querySelector(`#rose-stats .v[data-lv="${c[0]}"]:not(.n)`);
    if (cell) cell.style.setProperty("--p", same ? Math.min(1, st.n / c[3].n_fired).toFixed(3) : "0");
    for (const el of document.querySelectorAll(`#rose-table td[data-lv="${c[0]}"] .lt`)) el.textContent = low ? ` (<${MIN_N})` : "";
  }
  const sum = (name, st) => `${name}: ${st.n} triggers, mean absolute error ${fmt(st.meanAbs, 1)} degrees, bias ${fmt(st.bias, 1)} degrees, SD ${fmt(st.sd, 1)} degrees${st.n < MIN_N ? ", fewer than 20 triggers" : ""}`;
  $("rose").setAttribute("aria-label", `Phase rose of trigger phase error at the trough, live replay of ${man.subject}. ${sum("PHASELOCK", sp)}. ${sum(baseline(), sb)}.`);
}

function fadeP(f, now) { return f ? Math.min(1, (now - f.t0) / FADE_MS) : 1; }

function frame(now) {
  requestAnimationFrame(frame);
  if (fpsWin.t0 === 0) { fpsWin.t0 = now; fpsWin.last = now; }
  const dt = now - fpsWin.last; fpsWin.last = now;
  stats.frames++; fpsWin.n++;
  if (dt > 20) stats.longFrames++;
  if (dt > stats.frameMsMax) stats.frameMsMax = dt;
  if (now - fpsWin.t0 >= 1000) {
    stats.fps = (fpsWin.n * 1000) / (now - fpsWin.t0);
    stats.fpsMin = stats.fpsMin === null ? stats.fps : Math.min(stats.fpsMin, stats.fps);
    fpsWin.t0 = now; fpsWin.n = 0;
  }
  if (!S.ready) return;
  const L = lanes[S.dAct];
  if (S.playing) {
    const est = S.head.head + ((now - S.head.t) / 1000) * man.fs * S.speed;
    S.cursor = Math.min(est, (L ? L.avail : 0) - 1, man.n_samples - 1);
    if (S.cursor < 0) S.cursor = 0;
  }
  stats.cursor = S.cursor;
  if (!L) return;
  const shown = reduced.matches ? Math.floor(S.cursor / man.fs) * man.fs : S.cursor;   // reduced motion: the scope redraws in 1 s pages
  const ps = fadeP(fade.scope, now), pr = fadeP(fade.raster, now);
  if (ps >= 1) fade.scope = null;
  if (pr >= 1) fade.raster = null;
  scope.draw({ cursor: shown, raw: data.rawDisp, paused: !S.playing, lane: L, dTot: dTotSamples(), prevLane: fade.scope ? lanes[fade.scope.from] : null,
    prevDTot: fade.scope ? dTotSamples(fade.scope.from) : 0, fade: ps, channel: "Oz − mean(TP9, TP10)",
    rawRefUv, barUv });
  const rl = [{ name: "PL", bytes: plBytes(), ours: true, alpha: pr }, { name: baseline(), bytes: blBytes(), ours: false, alpha: pr }];
  if (fade.raster) {
    const f = fade.raster.from;
    rl.unshift({ name: "PL", bytes: plBytesFor(f.d, f.gate), ours: true, alpha: 1 - pr }, { name: f.base, bytes: data.lane[`${f.base}|${f.d}|${f.gate}`], ours: false, alpha: 1 - pr });
  }
  const wk = rose.hotKey, dT = dTotSamples();
  const fireMatch = wk === null ? null : (bytes, i) => { const e = fireErr(bytes, data.gt2, i, dT, man.valid_start, man.valid_end); return e !== null && rose.wedgeOf(e) === wk; };
  raster.draw(rl, { cursor: shown, validStart: man.valid_start, motion: motion() && S.playing, now, gateOff: S.gate === "open",
    hot: hotLane(), gateHot: S.gate === "shared" && document.body.classList.contains("hl-gate"), fireMatch, hotFire: S.hotFire });
  if (stats.liveFrameMs === null && L.avail > 0) { stats.liveFrameMs = Math.round(now); $("well-loading").hidden = true; }
  $("t-now").textContent = (S.cursor / man.fs).toFixed(3);
  const sn = sat[S.dAct] || 0;
  if ($("sat-n").textContent !== String(sn)) {
    $("sat-n").textContent = String(sn); $("sat-state").textContent = sn ? "FAULT" : "OK"; $("sat-wrap").classList.toggle("fault", sn > 0);
  }
  if (now - lastScrub > 100) {
    const sc = $("scrub");
    if (S.playing) sc.value = String(Math.floor(S.cursor));
    const tr = $("tl-track"), f = S.cursor / (man.n_samples - 1);
    if (!tr.classList.contains("dragging")) { tr.style.setProperty("--p", `${(f * 100).toFixed(2)}%`); tr.style.setProperty("--pf", f.toFixed(4)); }
    $("tl-now").textContent = mmss(S.cursor / man.fs);
    lastScrub = now;
  }
  if (now - lastRose > 100) { updateRose(now); lastRose = now; }
  // the dial's sweep hand: the kernel's phase estimate at the playhead, trough at 12 o'clock (at 1× only: faster replay aliases it)
  const hi = Math.floor(shown);
  rose.hand = S.speed === 1 && hi < L.avail && !(L.kflags[hi] & ABS_WARMUP) && L.amp[hi] > 0 ? ((((L.phase[hi] * 360) / 65536 + 180) % 360) + 360) % 360 - 180 : null;
  rose.draw(now, motion());
}

// ---------------- boot ----------------
/** Raw input in microvolts with a centred moving mean (window = fs samples) removed, for display only. */
function centred(input, fs) {
  const n = input.length, c = new Float64Array(n + 1), out = new Float32Array(n), h = Math.floor(fs / 2);
  for (let i = 0; i < n; i++) c[i + 1] = c[i] + input[i] / 64;
  for (let i = 0; i < n; i++) { const a = Math.max(0, i - h), b = Math.min(n, i + h + 1); out[i] = input[i] / 64 - (c[b] - c[a]) / (b - a); }
  return out;
}

/** Definitions and data sources in one tooltip: [data-tip] terms always, [data-source] numbers while Sources is on. */
let helpByPointer = false;
function bindTips() {
  const tip = $("tip");
  const show = (el) => {
    const src = document.body.classList.contains("show-sources") && el.closest("[data-source]");
    const text = src ? `${src.dataset.source}\n${sourceOrigin(bench, src.dataset.source)}` : el.closest("[data-tip]")?.dataset.tip;
    if (!text) return;
    tip.textContent = text; tip.hidden = false; tip.classList.toggle("src", !!src);
    show.owner?.removeAttribute("aria-describedby"); show.owner = src || el.closest("[data-tip]"); show.owner.setAttribute("aria-describedby", "tip");
    const r = (src || el.closest("[data-tip]")).getBoundingClientRect(), t = tip.getBoundingClientRect();
    tip.style.left = `${Math.max(8, Math.min(innerWidth - t.width - 8, r.left + r.width / 2 - t.width / 2))}px`;
    tip.style.top = `${r.bottom + 8 + t.height > innerHeight - 8 ? r.top - t.height - 8 : r.bottom + 8}px`;
  };
  const hide = () => { tip.hidden = true; show.owner?.removeAttribute("aria-describedby"); show.owner = null; };
  document.addEventListener("mouseover", (e) => { const el = e.target.closest("[data-tip], .show-sources [data-source]"); if (el) show(el); else hide(); });
  document.addEventListener("focusin", (e) => {
    if (e.target.closest("[data-tip]") || (document.body.classList.contains("show-sources") && e.target.closest("[data-source]"))) show(e.target);
  });
  document.addEventListener("focusout", hide);
  document.addEventListener("scroll", hide, true);
}

async function boot() {
  // 1. the benchmark result, which never depends on the live replay
  try {
    [bench, pairwise] = await Promise.all([getJson("data/benchmark.json"), getJson("data/pairwise.json").catch(() => null)]);
  } catch (err) {
    console.error(err);
    document.body.insertAdjacentHTML("afterbegin", `<p role="alert" class="load-error">The workbench could not load its benchmark results (${String(err.message).replace(/</g, "&lt;")}). ` +
      `Reload to try again. If it persists, serve the web/ folder and check that web/data is present (make web-data regenerates it). <button type="button" class="key" onclick="location.reload()">Reload</button></p>`);
    return;
  }
  readUrl();
  renderBenchHeader(); bindBenchUi(); renderStatic(); renderLeaderboard();
  setInterval(() => { stats.metricsWithoutSource = document.querySelectorAll("[data-metric]:not([data-source])").length; }, 1000);
  // 2. the live replay: the worker compiles the WASM while the data and fonts arrive
  try {
    worker = new Worker("js/worker.js", { type: "module" });
    worker.onerror = (e) => {
      stats.consoleErrors++;
      S.playing = false; stats.playing = false; S.ready = false; renderControls();
      status.idle = `Live replay stopped (${e.message || "worker error"}). Benchmark numbers are unaffected. Reload to restart it.`;
      $("raster-status").innerHTML = `${esc(status.idle)} <button type="button" class="linkish" onclick="location.reload()">Reload</button>`;
    };
    const binP = fetch("data/replay.bin").then((r) => { if (!r.ok) throw new Error(`data/replay.bin: ${r.status}`); return r.arrayBuffer(); });
    [man, build] = await Promise.all([getJson("data/replay.json"), getJson("data/build.json").catch(() => null)]);
    const buf = await binP;
    scope = new Scope($("scope"), man.fs); raster = new Raster($("raster"), man.fs); rose = new Rose($("rose"));
    worker.onmessage = (e) => {
      const m = e.data;
      if (m.type === "chunk") onChunk(m);
      else if (m.type === "head") { S.head = S.playing ? { head: m.head, t: performance.now() } : S.head; stats.samples = m.processed; }
      else if (m.type === "ready") {
        S.ready = true; stats.ready = true; worker.postMessage({ type: "latency", d: S.dAct });
        const sp = Number(params.get("speed"));
        if (SPEEDS.includes(sp)) setSpeed(sp);
        const t0 = Number(params.get("t"));   // ?t=seconds: start later in the session (e.g. to show the live means settling)
        seek(params.has("t") && Number.isFinite(t0) ? Math.max(autoStart(), Math.round(t0 * man.fs)) : autoStart());
        if (AUTOPLAY) play(true);
        renderControls();
      } else if (m.type === "ended") { restart(); play(true); }   // loop: the instrument never goes dark
    };
    const copy = buf.slice(0);
    worker.postMessage({ type: "init", manifest: man, buffer: copy }, [copy]);
    data = sliceReplay(man, buf);
    renderHeader(); bindUi(); renderControls(); renderDataView();
    if (params.get("sources") === "1") toggleSources(true);
    if (params.get("audit")) openAudit(`a-${params.get("audit").replace(/[^a-z]/g, "")}`);
    // display-only centring of the raw lane: a centred 1 s moving mean is removed (the kernel input is unchanged), then the
    // full-scale is the 99th percentile of the centred |x| and the scale bar a round value below it
    data.rawDisp = centred(data.input, man.fs);
    const a = Float32Array.from(data.rawDisp, (v) => Math.abs(v)).sort();
    rawRefUv = a[Math.floor(0.999 * a.length)] || 100;   // 99.9th percentile: display clipping is an exception, labelled when it happens
    barUv = [10, 20, 50, 100, 200, 500, 1000].filter((v) => v <= rawRefUv).pop() || 10;
    await document.fonts.ready;   // bundled Plex (font-display: block) before any canvas text is drawn
    requestAnimationFrame(frame);
  } catch (err) {
    console.error(err);
    const what = err instanceof TypeError ? "data/replay.bin could not be fetched" : err.message;
    document.body.classList.add("replay-offline");
    $("badge-replay").lastChild.textContent = "Live replay unavailable";
    $("well-loading").innerHTML = `<span>Live replay unavailable (${esc(what)}).<br>The benchmark results are unaffected. If Reload fails, run make web-data and serve web/ again.</span> <button type="button" class="key" onclick="location.reload()">Reload</button>`;
    for (const el of document.querySelectorAll(".dclass.live")) { el.classList.replace("live", "off"); el.firstChild.textContent = el.closest("#p-rose") ? "No replay" : "Replay unavailable "; }
    $("rose-stats").textContent = "No live triggers: replay unavailable.";
    $("sat-state").textContent = ""; $("t-now").textContent = "—";
    // live-only controls go inert; latency stays, because it also re-ranks the benchmark
    for (const el of document.querySelectorAll("#btn-play, #btn-restart, #scrub, #speed-seg button, #gate-seg button, #base-select")) el.disabled = true;
    $("controls").classList.add("offline");
    status.idle = "Live replay could not start; see the message above.";
    $("raster-status").textContent = status.idle;
  }
}
boot();
