// Workbench UI. BENCHMARK panels read data/benchmark.json; LIVE REPLAY panels are fed by the WASM kernel in worker.js.
// Same-origin files only. No mock data: if a file is missing the page says so and shows nothing in its place.
import { OSF_ERRATUM, SRC, DASH, fmt, num, rankRows, phaselockRank, leaderboardBody, h1Line, provenanceFooter, footnotes, latencyLine,
  gatingSvg, gatingNotes, gatingTable, subjectTable, pairedStrip } from "./report.js";
import { sliceReplay, ABS_WARMUP, SAT } from "./core.js";
import { Scope, Raster, rosePath, roseOutline, reasonText } from "./draw.js";
import { RoseAcc, MIN_N } from "./circ.js";

// ---- instrumentation for the QA harness: fps, frames, samples processed, console errors ----
const stats = { fps: 0, fpsMin: null, frames: 0, samples: 0, consoleErrors: 0, longFrames: 0, frameMsMax: 0, ready: false, cursor: 0,
  playing: false, speed: 1, metricsWithoutSource: 0, reducedMotion: false };
window.__plStats = stats;
{
  const ce = console.error.bind(console);
  console.error = (...a) => { stats.consoleErrors++; ce(...a); };
  window.addEventListener("error", () => { stats.consoleErrors++; });
  window.addEventListener("unhandledrejection", () => { stats.consoleErrors++; });
}

const $ = (id) => document.getElementById(id);
const esc = (t) => String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const params = new URLSearchParams(location.search);
const AUTOPLAY = params.get("autoplay") === "1";
const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
stats.reducedMotion = reduced.matches;
reduced.addEventListener("change", () => { stats.reducedMotion = reduced.matches; });

async function getJson(path) {
  const r = await fetch(path);
  if (!r.ok) throw new Error(`${path}: ${r.status}`);
  return r.json();
}

const S = { dAct: 10, sigma: 0, gate: "shared", baseIdx: 0, playing: false, speed: 1, cursor: 0, head: { head: 0, t: 0 }, ready: false };
const SPEEDS = [1, 4, 8];
// Autoplay starts where scoring starts (valid_start) plus a pre-roll: triggers are scored from valid_start, so at valid_start itself the
// rose has n = 0 until a trigger is scored (measured about 1 s or more). 20 s in, both lanes hold n >= 20 (MIN_N) from the opening frame.
const AUTOPLAY_PREROLL_S = 20;
const autoStart = () => Math.min(man.valid_start + AUTOPLAY_PREROLL_S * man.fs, man.valid_end - 1);
let bench, man, data, build, worker, scope, raster;
const lanes = {};                    // d -> main-thread copies of the worker's per-sample outputs
const roseAcc = { pl: new RoseAcc(), bl: new RoseAcc() };
let roseKey = "", ampSum = 0, ampN = 0;
const sat = {};                      // d -> samples flagged PL_SAT by the kernel (clamp / saturation diagnostic)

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
  if (m.d === S.dAct) {
    for (let i = 0; i < m.amp.length; i++) if (!(m.kflags[i] & ABS_WARMUP) && m.amp[i] > 0) { ampSum += m.amp[i]; ampN++; }
  }
}

function baseline() { return man.baselines[S.baseIdx]; }
function plBytes() { const L = lanes[S.dAct]; return L ? (S.gate === "shared" ? L.gshared : L.gopen) : new Uint8Array(0); }
function blBytes() { return data.lane[`${baseline()}|${S.dAct}|${S.gate}`]; }
const dTotSamples = () => man.configs[`d${S.dAct}`].d_tot_samples;

// ---------------- static renders ----------------
function renderHeader() {
  const src = SRC.replay;
  $("hdr-replay").innerHTML = `${bench.dataset.split(" ")[0]} &middot; ${man.subject} &middot; ${man.session} &middot; Oz &minus; mean(TP9, TP10)`;
  const k = build && build.wasm_sha256 ? build.wasm_sha256.slice(0, 8) : DASH;
  const g = build && build.src_kernel_sha256 ? build.src_kernel_sha256.slice(0, 8) : DASH;
  const P = bench.provenance;
  $("hdr-prov").innerHTML = `fs ${num("fs_hz", src, String(man.fs))} Hz &middot; kernel sha256 wasm ${num("kernel_wasm_sha", "data/build.json", k)} ` +
    `src ${num("kernel_src_sha", "data/build.json", g)}${build && build.src_kernel_dirty ? " (src/kernel modified)" : ""} &middot; ` +
    `OSF ${num("osf_id", SRC.provenance, P.osf_id)} (${OSF_ERRATUM}) &middot; run ${num("run_id", SRC.provenance, P.confirm_run_id)} &middot; HOST timing`;
  $("scope-sub").textContent = `${man.subject} · ${man.session}`;
  $("lb-class").innerHTML = `BENCHMARK &middot; held-out &middot; ${num("n_subjects", SRC.provenance, String(bench.n_subjects))} subjects`;
  $("gate-class").textContent = "BENCHMARK";
  $("scope-note").textContent = "Raw EEG as fed to the kernel. PL trace: reconstructed from kernel amplitude and phase. Dotted: a sinusoid at the tracked frequency, not the AR forecast.";
  $("rose-note").textContent = `${man.subject} only. 0\u00B0 = trough. Grey: n < ${MIN_N}. Held-out: whole S3 session, 10 ms, shared gate.`;
}

function renderLeaderboard() {
  const rows = rankRows(bench, S.dAct, S.sigma);
  $("lb-body").innerHTML = leaderboardBody(bench, S.dAct, S.sigma);
  const rank = phaselockRank(bench, S.dAct, S.sigma);
  $("hl-rank").textContent = rank === null ? DASH : String(rank);
  $("hl-of").textContent = String(bench.methods.length);
  $("hl-label").textContent = rows ? `rank at D_act ${S.dAct} ms, σ ${S.sigma} ms` : `no benchmark cell at D_act ${S.dAct} ms, σ ${S.sigma} ms`;
  $("lat-line").innerHTML = latencyLine(bench);
  $("h1a").innerHTML = h1Line("H1a", bench.hypotheses.H1a);
  $("h1b").innerHTML = h1Line("H1b", bench.hypotheses.H1b, bench.h1b_yield);
  $("lb-notes").innerHTML = footnotes(bench).map((t) => `<li>${t}</li>`).join("");
  $("lb-foot").innerHTML = provenanceFooter(bench);
  document.querySelectorAll("#dact-seg button").forEach((b) => b.setAttribute("aria-pressed", String(Number(b.dataset.d) === S.dAct)));
  if (rows) {
    const me = rows.find((r) => r.method === "PHASELOCK");
    announce(`PHASELOCK ranks ${me.rank} of ${rows.length}, mean error ${fmt(me.mean_abs_deg, 2)} degrees, at actuation latency ${S.dAct} milliseconds.`);
  }
}

function renderGating() {
  const w = Math.max(200, Math.floor($("gate-svg").clientWidth || 280));
  const proj = window.matchMedia("(max-height: 760px)").matches;
  $("gate-svg").innerHTML = gatingSvg(bench, w, proj ? 176 : 152, proj ? 14 : 12);
  $("gate-notes").innerHTML = gatingNotes(bench);
}

function renderBar() {
  const cfg = man.configs[`d${S.dAct}`];
  const cmpMs = Math.round((cfg.d_tot_s - S.dAct / 1000) * 10000) / 10, dtotMs = Math.round(cfg.d_tot_s * 10000) / 10;
  $("seg-cmp").textContent = String(cmpMs); $("seg-act").textContent = String(S.dAct); $("seg-total").textContent = String(dtotMs);
  $("act").value = String(man.d_acts_ms.indexOf(S.dAct));
  $("act").setAttribute("aria-valuetext", `${S.dAct} ms`);
  $("sig-val").textContent = String(S.sigma);
  $("gate-state").textContent = S.gate === "shared" ? "SHARED" : "OFF";
  $("btn-gate").setAttribute("aria-pressed", String(S.gate !== "shared"));
  $("base-name").textContent = baseline();
  $("btn-play").textContent = S.playing ? "PAUSE" : "PLAY";
  $("btn-speed").textContent = `${S.speed}\u00D7`;
  const sb = $("badge-speed");
  sb.hidden = S.speed === 1;
  sb.textContent = `${S.speed}\u00D7 REPLAY`;
}

function renderDataView() {
  $("strip").innerHTML = pairedStrip(bench, baseline(), Math.max(320, $("data-view").clientWidth - 32));
  $("subj-table").innerHTML = subjectTable(bench, baseline(), man.subject);
  $("gate-table").innerHTML = gatingTable(bench);
}

// ---------------- actions ----------------
function setLatency(d) {
  if (!man.d_acts_ms.includes(d) || d === S.dAct) return;
  S.dAct = d; roseKey = ""; ampSum = 0; ampN = 0;
  worker.postMessage({ type: "latency", d });
  renderLeaderboard(); renderBar();
}
function stepLatency(dir) { const i = man.d_acts_ms.indexOf(S.dAct) + dir; if (i >= 0 && i < man.d_acts_ms.length) setLatency(man.d_acts_ms[i]); }
function setSigma(dir) {
  const grid = bench.sigmas_ms, i = Math.max(0, Math.min(grid.length - 1, grid.indexOf(S.sigma) + dir));   // only the sigma cells the benchmark has
  S.sigma = grid[i]; renderLeaderboard(); renderBar();
}
function play(on) {
  S.playing = on; stats.playing = on;
  worker.postMessage({ type: on ? "play" : "pause" });
  if (on) S.head = { head: S.cursor, t: performance.now() };
  renderBar();
}
function seek(sample) {
  S.cursor = Math.max(0, Math.min(sample, man.n_samples - 1));
  S.head = { head: S.cursor, t: performance.now() };
  worker.postMessage({ type: "seek", sample: S.cursor });
}
function restart() {
  S.cursor = 0; S.head = { head: 0, t: performance.now() }; roseKey = ""; worker.postMessage({ type: "restart" }); announce("Restarted.");
  if (AUTOPLAY) seek(autoStart());     // the demo loop restarts where scoring has begun, so the rose never sits at n = 0
}
function cycleBaseline() { S.baseIdx = (S.baseIdx + 1) % man.baselines.length; roseKey = ""; renderBar(); if (!$("data-view").hidden) renderDataView(); announce(`Baseline lane: ${baseline()}.`); }
function toggleGate() { S.gate = S.gate === "shared" ? "open" : "shared"; roseKey = ""; renderBar(); announce(`Gate ${S.gate === "shared" ? "shared" : "off"}, applied to every lane.`); }
function cycleSpeed() { S.speed = SPEEDS[(SPEEDS.indexOf(S.speed) + 1) % SPEEDS.length]; stats.speed = S.speed; S.head = { head: S.cursor, t: performance.now() }; worker.postMessage({ type: "speed", speed: S.speed }); renderBar(); }
function toggleData(on) {
  const v = $("data-view"), open = on ?? v.hidden;
  v.hidden = !open; $("btn-data").setAttribute("aria-expanded", String(open));
  if (open) { renderDataView(); v.focus(); } else $("btn-data").focus();
}

function bindUi() {
  window.matchMedia("(max-height: 760px)").addEventListener("change", renderGating);
  const seg = $("dact-seg");
  seg.innerHTML = man.d_acts_ms.map((d) => `<button type="button" data-d="${d}" aria-pressed="false">${d} ms</button>`).join("");
  seg.addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) setLatency(Number(b.dataset.d)); });
  $("act").max = String(man.d_acts_ms.length - 1);
  $("act").addEventListener("input", (e) => setLatency(man.d_acts_ms[Number(e.target.value)]));
  $("sig-dn").onclick = () => setSigma(-1); $("sig-up").onclick = () => setSigma(1);
  $("btn-gate").onclick = toggleGate; $("btn-base").onclick = cycleBaseline;
  $("btn-play").onclick = () => play(!S.playing); $("btn-speed").onclick = cycleSpeed; $("btn-restart").onclick = restart;
  $("btn-data").onclick = () => toggleData(); $("data-close").onclick = () => toggleData(false);
  $("btn-help").onclick = () => $("help").showModal();
  const sc = $("scrub");
  sc.max = String(man.n_samples - 1);
  sc.addEventListener("input", () => seek(Number(sc.value)));
  const rc = $("raster"), tip = $("raster-status");
  const hover = (e) => {
    const r = rc.getBoundingClientRect(), h = raster.hit(e.clientX - r.left, e.clientY - r.top, S.cursor);
    tip.textContent = h ? `${h.lane === 0 ? "PL" : baseline()} t=${(h.i / man.fs).toFixed(3)} s: ${reasonText(h.byte)}` : "hover or focus a lane for the reason bitmask";
  };
  rc.addEventListener("mousemove", hover);
  rc.addEventListener("focus", () => {
    const i = Math.floor(S.cursor), b = plBytes()[i] || 0;
    tip.textContent = `PL t=${(i / man.fs).toFixed(3)} s: ${reasonText(b)} (bitmask ${b & 127})`;
  });
  document.addEventListener("keydown", onKey);
}

function onKey(e) {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  const t = e.target, tag = t.tagName, isRange = tag === "INPUT" && t.type === "range";
  if ($("help").open) return;
  const k = e.key;
  if (k === " " || k === "Spacebar") { if (tag === "BUTTON") return; e.preventDefault(); play(!S.playing); return; }
  if (k === "ArrowLeft" || k === "ArrowRight") {
    if (isRange) return;
    if (!S.playing) { e.preventDefault(); seek(S.cursor + (k === "ArrowRight" ? 1 : -1) * man.fs); }
    return;
  }
  if (k === "," || k === ".") { if (!S.playing) seek(Math.floor(S.cursor) + (k === "." ? 1 : -1)); return; }
  if (k === "[" || k === "]") { stepLatency(k === "]" ? 1 : -1); return; }   // grid is {0, 10, 20} ms: Shift steps the same grid
  if (k === "{" || k === "}") { stepLatency(k === "}" ? 1 : -1); return; }
  if (k === "g") { toggleGate(); return; }
  if (k === "G") { announce("Own gate is not replayed in this workbench. Its pre-registered result, H1b LOSS, is in the leaderboard panel."); return; }
  if (k === "b" || k === "B") { cycleBaseline(); return; }
  if (k === "d" || k === "D") { toggleData(); return; }
  if (k === "r" || k === "R") { restart(); return; }
  if (k === "?") { $("help").showModal(); return; }
  if (k === "Escape") { if (!$("data-view").hidden) toggleData(false); return; }
  if (k >= "1" && k <= "4") { $(["p-scope", "leaderboard", "p-rose", "p-gate"][Number(k) - 1]).focus(); }
}

// ---------------- frame loop ----------------
let lastRose = 0, lastScrub = 0, rawRefUv = 100, barUv = 50;
const fpsWin = { t0: 0, n: 0 };

function updateRose(now) {
  const L = lanes[S.dAct];
  if (!L) return;
  const key = `${S.dAct}|${S.gate}|${baseline()}`;
  const cur = Math.floor(S.cursor);
  if (key !== roseKey || cur < roseAcc.pl.scanned) { roseAcc.pl.reset(); roseAcc.bl.reset(); roseKey = key; }
  const dt = dTotSamples();
  roseAcc.pl.scan(plBytes(), data.gt2, Math.min(cur, L.avail), dt, man.valid_start, man.valid_end);
  roseAcc.bl.scan(blBytes(), data.gt2, cur, dt, man.valid_start, man.valid_end);
  const R = 96, max = Math.max(1, ...roseAcc.pl.counts, ...roseAcc.bl.counts);
  $("rose-pl").setAttribute("d", rosePath(roseAcc.pl.counts, max, R));
  $("rose-bl").setAttribute("d", roseOutline(roseAcc.bl.counts, max, R));
  const sp = roseAcc.pl.stats(), sb = roseAcc.bl.stats(), src = SRC.replay + "#live";
  const tick = (id, st, r) => {
    const el = $(id);
    if (st.median === null) { el.setAttribute("d", ""); return; }
    const a = (st.median * Math.PI) / 180;
    el.setAttribute("d", `M${(r * 0.55 * Math.sin(a)).toFixed(1)} ${(-r * 0.55 * Math.cos(a)).toFixed(1)}L${(r * 1.06 * Math.sin(a)).toFixed(1)} ${(-r * 1.06 * Math.cos(a)).toFixed(1)}`);
  };
  const arc = (id, st, r) => {
    const el = $(id);
    if (st.sd === null) { el.setAttribute("d", ""); return; }
    const a0 = ((st.bias - st.sd) * Math.PI) / 180, a1 = ((st.bias + st.sd) * Math.PI) / 180, large = st.sd * 2 > 180 ? 1 : 0;
    el.setAttribute("d", `M${(r * Math.sin(a0)).toFixed(1)} ${(-r * Math.cos(a0)).toFixed(1)}A${r} ${r} 0 ${large} 1 ${(r * Math.sin(a1)).toFixed(1)} ${(-r * Math.cos(a1)).toFixed(1)}`);
  };
  tick("rose-pl-med", sp, R); tick("rose-bl-med", sb, R); arc("rose-pl-sd", sp, R + 6); arc("rose-bl-sd", sb, R + 10);
  const hr = bench.replay_subject_rows || {}, HS = SRC.subjectRows, cols = [["pl", "PL (solid)", sp, hr.PHASELOCK], ["bl", `${baseline()} (dashed)`, sb, hr[baseline()]]];
  const cell = (c, f) => { const dim = c[2].n < MIN_N ? ' class="dim"' : ""; return `<td${dim}>${f(c)}</td>`; };
  const live = (key, v, d) => (c) => num(`rose_${c[0]}_${key}`, src, fmt(v(c[2]), d));
  const held = (key, f) => (c) => c[3] ? num(`rose_${c[0]}_row_${key}`, HS, f(c[3])) : DASH;
  const line = (label, f, isLive) => `<tr><th scope="row">${label}</th>${cols.map((c) => (isLive ? cell(c, f) : `<td>${f(c)}</td>`)).join("")}</tr>`;
  $("rose-stats").innerHTML = `<table class="rose-table"><caption class="visually-hidden">Live replay statistics beside the held-out row of this subject</caption>` +
    `<thead><tr><th scope="col"></th>${cols.map((c) => `<th scope="col">${esc(c[1])}</th>`).join("")}</tr></thead><tbody>` +
    line("live n so far", (c) => `${num(`rose_${c[0]}_n`, src, String(c[2].n))}${c[2].n < MIN_N ? ` (&lt;${MIN_N})` : ""}`, true) +
    line("live |err| &deg;", live("abs", (st) => st.meanAbs, 1), true) +
    line("bias &deg;", live("bias", (st) => st.bias, 1), true) +
    line("SD &deg;", live("sd", (st) => st.sd, 1), true) +
    line("held-out |err| &deg;", held("abs", (r) => fmt(r.mean_abs_deg, 1)), false) +
    line("held-out n", held("n", (r) => String(r.n_fired)), false) + `</tbody></table>`;
  const sum = (name, st) => `${name}: ${st.n} triggers, mean absolute error ${fmt(st.meanAbs, 1)} degrees, bias ${fmt(st.bias, 1)} degrees, SD ${fmt(st.sd, 1)} degrees${st.n < MIN_N ? ", fewer than 20 triggers" : ""}`;
  $("rose").setAttribute("aria-label", `Phase rose of trigger phase error at the trough, live replay of ${man.subject}. ${sum("PL", sp)}. ${sum(baseline(), sb)}.`);
}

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
  scope.draw({ cursor: shown, input: data.input, lane: L, ampRef: Math.max(1, (ampSum / Math.max(1, ampN)) * 1.6), rawRefUv, barUv, dTot: dTotSamples(), validStart: man.valid_start });
  raster.draw([{ name: "PL", bytes: plBytes(), ours: true }, { name: baseline(), bytes: blBytes(), ours: false }], { cursor: shown, validStart: man.valid_start });
  $("t-now").textContent = (S.cursor / man.fs).toFixed(3);
  const sn = sat[S.dAct] || 0;
  if ($("sat-n").textContent !== String(sn)) {
    $("sat-n").textContent = String(sn); $("sat-state").textContent = sn ? "FAULT" : "OK"; $("sat-wrap").classList.toggle("fault", sn > 0);
  }
  if (now - lastScrub > 100 && S.playing) { $("scrub").value = String(Math.floor(S.cursor)); lastScrub = now; }
  if (now - lastRose > 100) { updateRose(now); lastRose = now; }
}

// ---------------- boot ----------------
async function boot() {
  try {
    [bench, man] = await Promise.all([getJson("data/benchmark.json"), getJson("data/replay.json")]);
    await document.fonts.ready; // bundled Plex (font-display: block) before any canvas text is drawn
    build = await getJson("data/build.json").catch(() => null);
    const buf = await (await fetch("data/replay.bin")).arrayBuffer();
    data = sliceReplay(man, buf);
    // robust full-scale for the raw lane: 99th percentile of |x| over the record, and a round scale-bar value below it
    const a = Float32Array.from(data.input, (v) => Math.abs(v) / 64).sort();
    rawRefUv = a[Math.floor(0.99 * a.length)] || 100;
    barUv = [10, 20, 50, 100, 200, 500, 1000].filter((v) => v <= rawRefUv).pop() || 10;
    renderHeader(); bindUi(); renderLeaderboard(); renderGating(); renderBar();
    const rose = $("rose");
    rose.innerHTML = [0.25, 0.5, 0.75, 1].map((f) => `<circle r="${(96 * Math.sqrt(f)).toFixed(1)}" fill="none" stroke="var(--grid)"/>`).join("") +
      `<line x1="0" y1="-104" x2="0" y2="104" stroke="var(--grid)"/><line x1="-104" y1="0" x2="104" y2="0" stroke="var(--grid)"/>` +
      `<path id="rose-pl" fill="var(--trace-ours)" fill-opacity="0.35" stroke="none"/>` +
      `<path id="rose-bl" fill="none" stroke="var(--trace-baseline)" stroke-width="1.5" stroke-dasharray="6 4"/>` +
      `<path id="rose-pl-med" fill="none" stroke="var(--trace-ours)" stroke-width="2"/><path id="rose-bl-med" fill="none" stroke="var(--trace-baseline)" stroke-width="1.5" stroke-dasharray="6 4"/>` +
      `<path id="rose-pl-sd" fill="none" stroke="var(--trace-ours)" stroke-width="2"/><path id="rose-bl-sd" fill="none" stroke="var(--trace-baseline)" stroke-width="1.5" stroke-dasharray="6 4"/>`;
    scope = new Scope($("scope"), man.fs); raster = new Raster($("raster"), man.fs);
    new ResizeObserver(() => renderGating()).observe($("gate-svg"));
    worker = new Worker("js/worker.js", { type: "module" });
    worker.onerror = (e) => { stats.consoleErrors++; $("scope-note").textContent = `Worker failed: ${e.message || "see console"}`; };
    worker.onmessage = (e) => {
      const m = e.data;
      if (m.type === "chunk") onChunk(m);
      else if (m.type === "head") { S.head = S.playing ? { head: m.head, t: performance.now() } : S.head; stats.samples = m.processed; }
      else if (m.type === "ready") { S.ready = true; stats.ready = true; worker.postMessage({ type: "latency", d: S.dAct }); if (AUTOPLAY) { S.speed = Number(params.get("speed")) || 1; stats.speed = S.speed; worker.postMessage({ type: "speed", speed: S.speed }); seek(autoStart()); play(true); } renderBar(); }
      else if (m.type === "ended") { if (AUTOPLAY) { restart(); play(true); } else { S.playing = false; stats.playing = false; renderBar(); } }
    };
    const copy = buf.slice(0);
    worker.postMessage({ type: "init", manifest: man, buffer: copy }, [copy]);
    requestAnimationFrame(frame);
    setInterval(() => { stats.metricsWithoutSource = document.querySelectorAll("[data-metric]:not([data-source])").length; }, 1000);
  } catch (err) {
    console.error(err);
    document.body.insertAdjacentHTML("afterbegin", `<p role="alert" class="note">Data failed to load: ${String(err.message).replace(/</g, "&lt;")}. Run the export (make web-data).</p>`);
  }
}
boot();
