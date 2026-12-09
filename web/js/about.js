// Interactive Scrollytelling Engine for PHASELOCK Story & Architecture
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;

// 1. Living ambient wave canvas behind the page
const bgCanvas = document.getElementById("story-bg");
if (bgCanvas && !reduced) {
  const bg = bgCanvas.getContext("2d");
  let bw = 0, bh = 0, bt = 0;
  const resizeBg = () => {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    bw = window.innerWidth; bh = window.innerHeight;
    bgCanvas.width = Math.round(bw * dpr); bgCanvas.height = Math.round(bh * dpr);
    bg.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  resizeBg();
  addEventListener("resize", resizeBg, { passive: true });
  const loopBg = () => {
    if (!document.hidden) {
      bt += 0.018;
      bg.clearRect(0, 0, bw, bh);
      const g1 = bg.createRadialGradient(bw * 0.16, bh * 0.18, 20, bw * 0.16, bh * 0.18, bw * 0.55);
      g1.addColorStop(0, "rgba(37, 99, 235, 0.22)"); g1.addColorStop(1, "rgba(37, 99, 235, 0)");
      bg.fillStyle = g1; bg.fillRect(0, 0, bw, bh);
      const g2 = bg.createRadialGradient(bw * 0.85, bh * 0.25, 20, bw * 0.85, bh * 0.25, bw * 0.5);
      g2.addColorStop(0, "rgba(255, 85, 0, 0.14)"); g2.addColorStop(1, "rgba(255, 85, 0, 0)");
      bg.fillStyle = g2; bg.fillRect(0, 0, bw, bh);

      const shift = scrollY * 0.004;
      const lines = [
        { y: 0.28, a: 32, f: 0.005, s: 1.1, col: "rgba(29, 78, 216, 0.14)" },
        { y: 0.55, a: 44, f: 0.0038, s: -0.9, col: "rgba(255, 85, 0, 0.13)" },
        { y: 0.78, a: 26, f: 0.0064, s: 1.4, col: "rgba(8, 145, 178, 0.12)" }
      ];
      for (const ln of lines) {
        bg.beginPath(); bg.strokeStyle = ln.col; bg.lineWidth = 2;
        for (let x = 0; x <= bw; x += 14) {
          const y = bh * ln.y + Math.sin(x * ln.f + bt * ln.s + shift) * ln.a;
          if (x === 0) bg.moveTo(x, y); else bg.lineTo(x, y);
        }
        bg.stroke();
      }
    }
    requestAnimationFrame(loopBg);
  };
  requestAnimationFrame(loopBg);
}

// 2. Chapter metadata & benchmark data (from README / always_reported.json)
const CHAPTERS = [
  { idx: "01", title: "Alpha rhythm & trough target", badge: "8–12 Hz PHYSICS", cap: "Trough = 0° (12 o'clock). Peak = 180° (wrong half of the alpha cycle)." },
  { idx: "02", title: "Causality wall & 12 ms delay bridge", badge: "3.6° PER MS AT 10 Hz", cap: "Past samples are known; the kernel must forecast across D_tot = 12 ms into the unknown future." },
  { idx: "03", title: "12-stage fixed-point C11 pipeline", badge: "INT64 · ZERO HEAP", cap: "Deterministic integer arithmetic; SHA-256 bit-identical across C, Python ctypes, and WebAssembly." },
  { idx: "04", title: "Held-out 7-method precision race", badge: "40 TEST SUBJECTS · S3", cap: "Shared amplitude gate, Oz − mean(TP9, TP10). Toggle 10 ms vs 0 ms to see PHASELOCK shift from rank 5 to 6." },
  { idx: "05", title: "Phase rose comparison & verdicts", badge: "H1a LOSS · H1b LOSS", cap: "Both pre-registered hypotheses failed and are reported as measured (OSF 4r79m, erratum 1 approved 2026-11-30)." },
  { idx: "06", title: "Matched-yield gating gain vs top-3 spread", badge: "YIELD ≈ 0.34", cap: "8.2° amplitude-gate gain and 6.0° oracle headroom both exceed the 2.1° spread among the top three estimators." }
];

const DATA_10 = [
  { name: "Burg-AR", err: 26.96, ours: false, base: false },
  { name: "c-ecHT", err: 27.10, ours: false, base: true },
  { name: "ecHT", err: 29.05, ours: false, base: false },
  { name: "phastimate-AR", err: 31.48, ours: false, base: false },
  { name: "PHASELOCK", err: 31.78, ours: true, base: false },
  { name: "Fourier", err: 36.17, ours: false, base: false },
  { name: "ETP", err: 39.88, ours: false, base: false }
];
const DATA_0 = [
  { name: "Burg-AR", err: 24.07, ours: false, base: false },
  { name: "c-ecHT", err: 24.82, ours: false, base: true },
  { name: "ecHT", err: 27.29, ours: false, base: false },
  { name: "phastimate-AR", err: 28.81, ours: false, base: false },
  { name: "Fourier", err: 32.81, ours: false, base: false },
  { name: "PHASELOCK", err: 33.97, ours: true, base: false },
  { name: "ETP", err: 37.41, ours: false, base: false }
];

const chapterEls = [...document.querySelectorAll(".chapter")];
const navBtns = [...document.querySelectorAll(".jump-pills button")];
const stageIdx = document.getElementById("stage-idx");
const stageTitle = document.getElementById("stage-title");
const stageBadge = document.getElementById("stage-badge");
const stageCap = document.getElementById("stage-caption");
const stageCtrl = document.getElementById("stage-ctrl");
const stageDots = document.getElementById("stage-dots");
const scrollRail = document.getElementById("scroll-rail");

stageDots.innerHTML = CHAPTERS.map((_, i) => `<span class="${i === 0 ? "on" : ""}"></span>`).join("");
const dotSpans = [...stageDots.querySelectorAll("span")];

let activeStep = 0;
let cellMs = 10;
let cellBlend = 0; // 0 = 10ms, 1 = 0ms
let stepClock = 0;

function setStep(idx) {
  if (idx === activeStep) return;
  activeStep = idx;
  stepClock = 0;
  chapterEls.forEach((el, i) => el.classList.toggle("active", i === idx));
  navBtns.forEach((b, i) => b.classList.toggle("active", i === idx));
  dotSpans.forEach((d, i) => d.classList.toggle("on", i === idx));
  const m = CHAPTERS[idx];
  stageIdx.textContent = m.idx;
  stageTitle.textContent = m.title;
  stageBadge.textContent = m.badge;
  stageCap.textContent = m.cap;
  stageCtrl.hidden = idx !== 3;
}

stageCtrl.querySelectorAll("button").forEach((btn) => {
  btn.addEventListener("click", () => {
    cellMs = Number(btn.dataset.cell);
    stageCtrl.querySelectorAll("button").forEach((b) => b.classList.toggle("on", b === btn));
  });
});

navBtns.forEach((btn) => {
  btn.addEventListener("click", () => {
    const i = Number(btn.dataset.go);
    chapterEls[i]?.scrollIntoView({ behavior: "smooth", block: "center" });
  });
});
document.getElementById("btn-begin")?.addEventListener("click", () => {
  chapterEls[0]?.scrollIntoView({ behavior: "smooth", block: "center" });
});

// Smooth portal curtain transition into index.html
const curtain = document.getElementById("curtain");
document.querySelectorAll(".portal-link").forEach((a) => {
  a.addEventListener("click", (e) => {
    if (reduced || e.metaKey || e.ctrlKey || e.shiftKey) return;
    e.preventDefault();
    const href = a.getAttribute("href");
    curtain.classList.add("go");
    setTimeout(() => { location.href = href; }, 340);
  });
});

function onScroll() {
  const maxS = Math.max(1, document.documentElement.scrollHeight - innerHeight);
  scrollRail.style.transform = `scaleX(${Math.min(1, Math.max(0, scrollY / maxS))})`;
  const probe = innerHeight * 0.45;
  let chosen = 0, bestDist = Infinity;
  chapterEls.forEach((el, i) => {
    const r = el.getBoundingClientRect();
    const mid = (r.top + r.bottom) * 0.5;
    const dist = Math.abs(mid - probe);
    if (dist < bestDist) { bestDist = dist; chosen = i; }
  });
  setStep(chosen);
}
let sRaf = 0;
addEventListener("scroll", () => { if (!sRaf) sRaf = requestAnimationFrame(() => { sRaf = 0; onScroll(); }); }, { passive: true });
onScroll();

// 3. Pinned 60fps Retina Stage Canvas
const canvas = document.getElementById("stage-canvas");
const ctx = canvas.getContext("2d");
let cw = 600, ch = 420, t = 0;

function fitCanvas() {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  cw = Math.max(1, Math.floor(canvas.clientWidth));
  ch = Math.max(1, Math.floor(canvas.clientHeight));
  canvas.width = Math.round(cw * dpr);
  canvas.height = Math.round(ch * dpr);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
}
fitCanvas();
addEventListener("resize", fitCanvas, { passive: true });

function drawGrid() {
  ctx.strokeStyle = "#DCE8FF"; ctx.lineWidth = 1;
  for (let x = 32; x < cw; x += 48) { ctx.beginPath(); ctx.moveTo(x + 0.5, 0); ctx.lineTo(x + 0.5, ch); ctx.stroke(); }
  for (let y = 32; y < ch; y += 48) { ctx.beginPath(); ctx.moveTo(0, y + 0.5); ctx.lineTo(cw, y + 0.5); ctx.stroke(); }
}

function drawStep0(g, w, h, tm) {
  drawGrid();
  const mid = h * 0.52, amp = Math.min(h * 0.25, 92);
  g.strokeStyle = "#B6CEFA"; g.setLineDash([4, 4]);
  g.beginPath(); g.moveTo(24, mid); g.lineTo(w - 24, mid); g.stroke(); g.setLineDash([]);

  // Filled orange ribbon & crisp 10 Hz wave
  const grad = g.createLinearGradient(0, mid - amp, 0, mid + amp);
  grad.addColorStop(0, "rgba(29, 78, 216, 0.14)");
  grad.addColorStop(0.5, "rgba(29, 78, 216, 0.02)");
  grad.addColorStop(1, "rgba(255, 85, 0, 0.22)");
  g.beginPath();
  for (let x = 28; x <= w - 28; x += 3) {
    const ph = (x - 28) * 0.024 - tm * 2.1;
    const y = mid - Math.cos(ph) * amp;
    if (x === 28) g.moveTo(x, y); else g.lineTo(x, y);
  }
  g.strokeStyle = "#1D4ED8"; g.lineWidth = 3; g.stroke();
  g.lineTo(w - 28, mid); g.lineTo(28, mid); g.closePath();
  g.fillStyle = grad; g.fill();

  // Highlight troughs (cos = -1, y = mid + amp) and peaks (cos = +1, y = mid - amp)
  for (let x = 44; x <= w - 44; x += 2) {
    const ph = (x - 28) * 0.024 - tm * 2.1;
    const sPrev = Math.sin(ph - 0.024), sNow = Math.sin(ph);
    if (sPrev > 0 && sNow <= 0) {
      // Trough!
      const y = mid + amp;
      const pulse = (Math.sin(tm * 5 + x) + 1) * 0.5;
      g.strokeStyle = "rgba(255, 85, 0, 0.45)"; g.lineWidth = 2;
      g.beginPath(); g.arc(x, y, 10 + pulse * 10, 0, Math.PI * 2); g.stroke();
      g.fillStyle = "#FF5500"; g.beginPath(); g.arc(x, y, 6.5, 0, Math.PI * 2); g.fill();
      g.fillStyle = "#B83B00"; g.font = '700 11px "IBM Plex Mono", monospace';
      g.fillText("0° TROUGH · FIRE", x - 48, y + 26);
    } else if (sPrev < 0 && sNow >= 0) {
      const y = mid - amp;
      g.fillStyle = "#647AA6"; g.beginPath(); g.arc(x, y, 4.5, 0, Math.PI * 2); g.fill();
      g.font = '600 11px "IBM Plex Mono", monospace';
      g.fillText("180° PEAK", x - 28, y - 14);
    }
  }
  g.fillStyle = "#0A1D4E"; g.font = '600 12px "IBM Plex Mono", monospace';
  g.fillText("Oz − mean(TP9, TP10) · 8–12 Hz alpha band", 28, 30);
}

function drawStep1(g, w, h, tm) {
  drawGrid();
  const nowX = w * 0.56, mid = h * 0.54, amp = Math.min(h * 0.24, 86);

  // Shaded unknown future region
  const fg = g.createLinearGradient(nowX, 0, w, 0);
  fg.addColorStop(0, "rgba(16, 42, 110, 0.11)");
  fg.addColorStop(1, "rgba(29, 78, 216, 0.03)");
  g.fillStyle = fg; g.fillRect(nowX, 0, w - nowX, h);

  // Known past EEG + alpha trace
  g.beginPath();
  for (let x = 24; x <= nowX; x += 3) {
    const ph = (x - nowX) * 0.028 - tm * 1.9;
    const noise = Math.sin(x * 0.19 + tm * 4) * 11 + Math.cos(x * 0.31) * 7;
    const y = mid - Math.cos(ph) * amp + noise;
    if (x === 24) g.moveTo(x, y); else g.lineTo(x, y);
  }
  g.strokeStyle = "rgba(16, 42, 110, 0.35)"; g.lineWidth = 1.5; g.stroke();

  g.beginPath();
  for (let x = 24; x <= nowX; x += 3) {
    const ph = (x - nowX) * 0.028 - tm * 1.9;
    const y = mid - Math.cos(ph) * amp;
    if (x === 24) g.moveTo(x, y); else g.lineTo(x, y);
  }
  g.strokeStyle = "#1D4ED8"; g.lineWidth = 3; g.stroke();

  // Dashed forecast arc across D_tot = 12 ms
  const horizon = Math.min(w - nowX - 36, 130);
  g.save(); g.setLineDash([6, 5]); g.strokeStyle = "#FF5500"; g.lineWidth = 3;
  g.beginPath();
  for (let dx = 0; dx <= horizon; dx += 3) {
    const ph = dx * 0.028 - tm * 1.9;
    const y = mid - Math.cos(ph) * amp;
    if (dx === 0) g.moveTo(nowX + dx, y); else g.lineTo(nowX + dx, y);
  }
  g.stroke(); g.restore();

  // NOW wall
  g.strokeStyle = "#0A1D4E"; g.lineWidth = 2.5;
  g.beginPath(); g.moveTo(nowX, 24); g.lineTo(nowX, h - 24); g.stroke();
  g.fillStyle = "#0A1D4E"; g.beginPath(); g.roundRect(nowX - 28, 22, 56, 22, 6); g.fill();
  g.fillStyle = "#FFFFFF"; g.font = '700 11px "IBM Plex Mono", monospace';
  g.fillText("NOW", nowX - 11, 37);

  // Latency bracket
  const by = mid + amp + 36;
  g.strokeStyle = "#FF5500"; g.lineWidth = 2;
  g.beginPath(); g.moveTo(nowX, by); g.lineTo(nowX + horizon, by);
  g.moveTo(nowX, by - 7); g.lineTo(nowX, by + 7);
  g.moveTo(nowX + horizon, by - 7); g.lineTo(nowX + horizon, by + 7); g.stroke();
  g.fillStyle = "#B83B00"; g.font = '700 12px "IBM Plex Mono", monospace';
  g.fillText("D_tot = 12 ms (≥36° phase shift)", nowX - 10, by + 22);

  g.fillStyle = "#1D4ED8"; g.font = '600 12px "IBM Plex Mono", monospace';
  g.fillText("CAUSAL PAST (OBSERVED)", 28, 36);
  g.fillStyle = "#5F79B0";
  g.fillText("UNKNOWN FUTURE", nowX + 38, 36);
}

function drawStep2(g, w, h, tm) {
  drawGrid();
  const stages = [
    ["S1", "AGC", "Q15 rsqrt"], ["S2", "DC Block", "High-pass"], ["S3", "Biquads", "Q2.30 IAF"], ["S4", "Decimate", "250 Hz"],
    ["S5", "DCD-RLS", "AR(16) Q30"], ["S6", "Forecast", "k-step"], ["S7", "Quadrature", "2-sample"], ["S8", "CORDIC", "16-iter"],
    ["S9", "Freq Track", "EWMA dφ"], ["S10", "Gate", "Shared C"], ["S11", "Scheduler", "Round off"], ["S12", "Refractory", "0.8 period"]
  ];
  const cols = 4, rows = 3, padX = 28, padY = 56, gapX = 14, gapY = 24;
  const bw = (w - padX * 2 - gapX * (cols - 1)) / cols;
  const bh = Math.min(72, (h - padY * 2 - gapY * (rows - 1)) / rows);
  const pulseIdx = Math.floor(tm * 3.5) % stages.length;

  g.fillStyle = "#0A1D4E"; g.font = '700 12px "IBM Plex Mono", monospace';
  g.fillText("x[n] int32 (500 Hz)  →  FIXED-POINT C11 PIPELINE  →  FIRE | ABSTAIN", padX, 32);

  stages.forEach((st, i) => {
    const r = Math.floor(i / cols), c = i % cols;
    const x = padX + c * (bw + gapX), y = padY + r * (bh + gapY);
    const active = i === pulseIdx;
    const highlight = i === 4 || i === 9;

    // Connecting arrow
    if (c < cols - 1) {
      g.strokeStyle = active ? "#FF5500" : "#9AB8F2"; g.lineWidth = active ? 2.5 : 1.5;
      g.beginPath(); g.moveTo(x + bw, y + bh / 2); g.lineTo(x + bw + gapX, y + bh / 2); g.stroke();
    }
    g.fillStyle = active ? "#FFEBE0" : highlight ? "#E4EEFF" : "#FFFFFF";
    g.strokeStyle = active ? "#FF5500" : highlight ? "#1D4ED8" : "#BDD2F8";
    g.lineWidth = active ? 2.5 : 1.5;
    g.beginPath(); g.roundRect(x, y, bw, bh, 9); g.fill(); g.stroke();

    g.fillStyle = active ? "#D94600" : "#1D4ED8";
    g.font = '700 11px "IBM Plex Mono", monospace';
    g.fillText(st[0], x + 10, y + 20);
    g.fillStyle = "#0A1D4E";
    g.font = '700 13px "Space Grotesk", sans-serif';
    g.fillText(st[1], x + 10, y + 39);
    g.fillStyle = "#5F79B0";
    g.font = '500 11px "IBM Plex Mono", monospace';
    g.fillText(st[2], x + 10, y + 56);
  });

  g.fillStyle = "#2C457D"; g.font = '500 11px "IBM Plex Mono", monospace';
  g.fillText("Bit-identical across C, Python ctypes & WASM · 4,736 B/ch (arm64 host)", padX, h - 18);
}

function drawStep3(g, w, h, tm) {
  drawGrid();
  const targetBlend = cellMs === 0 ? 1 : 0;
  cellBlend += (targetBlend - cellBlend) * 0.14;

  const padL = 132, padR = 68, topY = 58, rowH = Math.min(44, (h - 108) / 7);
  const minD = 20, maxD = 43;
  const xOf = (deg) => padL + ((deg - minD) / (maxD - minD)) * (w - padL - padR);

  // Axis ticks
  g.font = '600 11px "IBM Plex Mono", monospace';
  for (const deg of [20, 25, 30, 35, 40]) {
    const x = xOf(deg);
    g.strokeStyle = "#C5D8FA"; g.lineWidth = 1;
    g.beginPath(); g.moveTo(x, topY - 12); g.lineTo(x, topY + rowH * 7); g.stroke();
    g.fillStyle = "#5F79B0"; g.fillText(`${deg}°`, x - 10, topY - 20);
  }

  // Merge positions smoothly by method name
  const items = DATA_10.map((m10, r10) => {
    const r0 = DATA_0.findIndex((m) => m.name === m10.name);
    const m0 = DATA_0[r0];
    return {
      name: m10.name,
      ours: m10.ours,
      base: m10.base,
      err: m10.err + (m0.err - m10.err) * cellBlend,
      rankY: r10 + (r0 - r10) * cellBlend
    };
  });

  items.forEach((it) => {
    const y = topY + it.rankY * rowH + rowH * 0.5;
    if (it.ours) {
      g.fillStyle = "rgba(255, 235, 224, 0.9)";
      g.beginPath(); g.roundRect(14, y - rowH * 0.44, w - 28, rowH * 0.88, 7); g.fill();
    }
    g.fillStyle = it.ours ? "#B83B00" : "#0A1D4E";
    g.font = it.ours ? '700 13px "IBM Plex Sans", sans-serif' : '600 13px "IBM Plex Sans", sans-serif';
    g.fillText(it.name, 24, y + 4);

    const x = xOf(it.err);
    g.strokeStyle = it.ours ? "#FF5500" : "#BDD2F8"; g.lineWidth = it.ours ? 2 : 1.5;
    g.beginPath(); g.moveTo(padL, y); g.lineTo(x, y); g.stroke();

    if (it.ours) {
      g.fillStyle = "#FF5500"; g.beginPath(); g.arc(x, y, 8, 0, Math.PI * 2); g.fill();
      g.strokeStyle = "#FFFFFF"; g.lineWidth = 2; g.stroke();
    } else if (it.base) {
      g.fillStyle = "#FFFFFF"; g.strokeStyle = "#1D4ED8"; g.lineWidth = 2.5;
      g.beginPath(); g.arc(x, y, 6.5, 0, Math.PI * 2); g.fill(); g.stroke();
    } else {
      g.fillStyle = "#2C457D"; g.beginPath(); g.arc(x, y, 5, 0, Math.PI * 2); g.fill();
    }

    g.fillStyle = it.ours ? "#B83B00" : "#2C457D";
    g.font = '600 12px "IBM Plex Mono", monospace';
    g.fillText(`${it.err.toFixed(2)}°`, w - 58, y + 4);
  });

  // TIE brackets at 10 ms cell only
  if (cellBlend < 0.25) {
    g.save(); g.globalAlpha = 1 - cellBlend * 4;
    g.strokeStyle = "#0891B2"; g.fillStyle = "#0E7490"; g.lineWidth = 2;
    g.font = '700 10px "IBM Plex Mono", monospace';
    for (const [a, b] of [[0, 1], [3, 4]]) {
      const y1 = topY + a * rowH + rowH * 0.5, y2 = topY + b * rowH + rowH * 0.5;
      const bx = xOf(22.2);
      g.beginPath(); g.moveTo(bx + 6, y1); g.lineTo(bx, y1); g.lineTo(bx, y2); g.lineTo(bx + 6, y2); g.stroke();
      g.fillText("TIE", bx - 24, (y1 + y2) * 0.5 + 3);
    }
    g.restore();
  }
}

function drawStep4(g, w, h, tm) {
  drawGrid();
  const cx = w * 0.5, cy = h * 0.53, R = Math.min(w, h) * 0.34;
  // Dial face
  g.fillStyle = "#EAF2FF"; g.strokeStyle = "#9AB8F2"; g.lineWidth = 1.5;
  g.beginPath(); g.arc(cx, cy, R, 0, Math.PI * 2); g.fill(); g.stroke();
  for (const f of [0.33, 0.66, 1]) { g.beginPath(); g.arc(cx, cy, R * f, 0, Math.PI * 2); g.stroke(); }
  g.beginPath(); g.moveTo(cx, cy - R - 8); g.lineTo(cx, cy + R + 8); g.moveTo(cx - R - 8, cy); g.lineTo(cx + R + 8, cy); g.stroke();

  // Synthetic illustrative rose shapes reflecting c-ecHT tighter (27.1°) vs PHASELOCK wider (31.8°)
  const bins = 24;
  const breathe = 1 + Math.sin(tm * 2.4) * 0.03;
  for (let i = 0; i < bins; i++) {
    const deg = (i - bins / 2) * (360 / bins);
    const plW = Math.exp(-Math.pow(deg / 36, 2)) * 0.88 * breathe + 0.06;
    const a0 = ((deg - 7.5) * Math.PI) / 180 - Math.PI / 2;
    const a1 = ((deg + 7.5) * Math.PI) / 180 - Math.PI / 2;
    g.beginPath(); g.moveTo(cx, cy); g.arc(cx, cy, R * plW, a0, a1); g.closePath();
    g.fillStyle = "rgba(255, 85, 0, 0.52)"; g.fill();
    g.strokeStyle = "#FF5500"; g.lineWidth = 1; g.stroke();
  }

  // Tighter c-ecHT dashed outline
  g.save(); g.setLineDash([5, 4]); g.strokeStyle = "#1D4ED8"; g.lineWidth = 2.5;
  g.beginPath();
  for (let i = 0; i <= bins; i++) {
    const deg = ((i % bins) - bins / 2) * (360 / bins);
    const blW = Math.exp(-Math.pow(deg / 27, 2)) * 0.94 * breathe + 0.04;
    const a = (deg * Math.PI) / 180 - Math.PI / 2;
    const x = cx + Math.cos(a) * R * blW, y = cy + Math.sin(a) * R * blW;
    if (i === 0) g.moveTo(x, y); else g.lineTo(x, y);
  }
  g.closePath(); g.stroke(); g.restore();

  // Sweep hand
  const ha = tm * 1.6 - Math.PI / 2;
  g.strokeStyle = "#0A1D4E"; g.lineWidth = 2;
  g.beginPath(); g.moveTo(cx, cy); g.lineTo(cx + Math.cos(ha) * (R + 4), cy + Math.sin(ha) * (R + 4)); g.stroke();
  g.fillStyle = "#0A1D4E"; g.beginPath(); g.arc(cx, cy, 4, 0, Math.PI * 2); g.fill();

  g.fillStyle = "#0A1D4E"; g.font = '700 11px "IBM Plex Mono", monospace';
  g.fillText("0° TROUGH", cx - 32, cy - R - 14);
  g.fillStyle = "#B83B00"; g.fillText("■ PHASELOCK: 31.78° (rank 5)", 24, h - 22);
  g.fillStyle = "#1D4ED8"; g.fillText("┄ c-ecHT: 27.10° (rank 2)", w - 196, h - 22);
}

function drawStep5(g, w, h, tm) {
  drawGrid();
  const grow = Math.min(1, stepClock / 35);
  const padX = 36, barMaxW = w - padX * 2 - 110;
  const xOf = (val) => padX + (val / 45) * barMaxW;

  const rows = [
    { label: "Random gate (yield ≈ 0.34)", val: 40.0, col: "#7C93C4", txt: "40.0°" },
    { label: "Shared amplitude gate", val: 31.8, col: "#0891B2", txt: "31.8°  (8.2° gain)" },
    { label: "Oracle gate (true future amp)", val: 25.8, col: "#0E7490", txt: "25.8°  (6.0° headroom)" }
  ];

  g.fillStyle = "#0A1D4E"; g.font = '700 12px "IBM Plex Mono", monospace';
  g.fillText("PHASELOCK LANE · MATCHED YIELD ≈ 0.34 · LOWER IS BETTER", padX, 34);

  rows.forEach((r, i) => {
    const y = 74 + i * 74;
    g.fillStyle = "#2C457D"; g.font = '600 13px "IBM Plex Sans", sans-serif';
    g.fillText(r.label, padX, y);

    const bw = Math.max(8, (xOf(r.val) - padX) * grow);
    g.fillStyle = r.col;
    g.beginPath(); g.roundRect(padX, y + 10, bw, 28, 7); g.fill();

    g.fillStyle = "#0A1D4E"; g.font = '700 13px "IBM Plex Mono", monospace';
    g.fillText(r.txt, padX + bw + 12, y + 29);
  });

  // Compare directly against top-3 estimator spread (2.1°)
  const cmpY = 308;
  const gainW = ((8.2 / 45) * barMaxW) * grow;
  const headW = ((6.0 / 45) * barMaxW) * grow;
  const sprW = Math.max(8, ((2.1 / 45) * barMaxW) * grow);

  g.fillStyle = "#0A1D4E"; g.font = '700 12px "IBM Plex Mono", monospace';
  g.fillText("SCALE COMPARISON (SAME DEGREE AXIS)", padX, cmpY);

  g.fillStyle = "#0891B2"; g.beginPath(); g.roundRect(padX, cmpY + 14, gainW, 18, 4); g.fill();
  g.fillStyle = "#5EC5DC"; g.beginPath(); g.roundRect(padX + gainW + 4, cmpY + 14, headW, 18, 4); g.fill();
  g.fillStyle = "#0E7490"; g.font = '700 12px "IBM Plex Mono", monospace';
  g.fillText("8.2° gate gain + 6.0° oracle headroom", padX + gainW + headW + 14, cmpY + 27);

  g.fillStyle = "#FF5500"; g.beginPath(); g.roundRect(padX, cmpY + 46, sprW, 18, 4); g.fill();
  g.fillStyle = "#B83B00";
  g.fillText("2.1° spread across top 3 estimators (Burg-AR, c-ecHT, ecHT)", padX + sprW + 14, cmpY + 59);
}

const DRAWERS = [drawStep0, drawStep1, drawStep2, drawStep3, drawStep4, drawStep5];
function renderStage() {
  if (!document.hidden) {
    if (!reduced) t += 0.016;
    stepClock += 1;
    ctx.clearRect(0, 0, cw, ch);
    DRAWERS[activeStep](ctx, cw, ch, t);
  }
  requestAnimationFrame(renderStage);
}
requestAnimationFrame(renderStage);
