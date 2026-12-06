// Interactive motion & sensory polish for the Phase-Dial Instrument:
// 1. Sliding cobalt/teal segmented pills
// 2. Scroll-linked Alpha Thread with clickable jump nodes (01–04)
// 3. Header scroll progress bar & smooth panel reveal choreography
// 4. Cursor-reactive spotlight sheen on instrument plates
// 5. Optional Web Audio API trough-trigger ping (muted by default, zero external assets)

// 1. Segmented keys sliding pill
function place(seg) {
  let pill = seg.querySelector(":scope > .seg-pill");
  if (!pill) { pill = document.createElement("span"); pill.className = "seg-pill"; pill.setAttribute("aria-hidden", "true"); seg.prepend(pill); }
  const on = seg.querySelector(':scope > button[aria-pressed="true"]');
  pill.classList.toggle("on", !!on);
  if (!on) return;
  pill.classList.toggle("teal", on.dataset.gate === "shared");
  pill.style.width = `${on.offsetWidth}px`;
  pill.style.transform = `translateX(${on.offsetLeft}px)`;
}
document.documentElement.classList.add("fx");
for (const seg of document.querySelectorAll(".seg")) {
  place(seg);
  new MutationObserver(() => place(seg)).observe(seg, { childList: true, subtree: true, attributes: true, attributeFilter: ["aria-pressed"] });
  new ResizeObserver(() => place(seg)).observe(seg);
}
document.fonts?.ready.then(() => document.querySelectorAll(".seg").forEach(place));
requestAnimationFrame(() => requestAnimationFrame(() => document.documentElement.classList.add("fx-ready")));

// 2. Scroll progress bar along the royal cobalt header
const header = document.getElementById("header");
let progBar = null;
if (header) {
  progBar = document.createElement("span");
  progBar.className = "scroll-prog";
  progBar.setAttribute("aria-hidden", "true");
  header.appendChild(progBar);
}

// 3. Alpha thread with clickable jump nodes
const svg = document.getElementById("thread"), main = document.getElementById("main");
const X0 = 24, A = 8, CYCLE = 140;
let top0 = 0, built = false;
function build() {
  const panels = [...main.querySelectorAll(":scope > .band > .panel")];
  if (innerWidth < 1320 || panels.length < 2) { svg.style.display = "none"; built = false; return; }
  svg.style.display = "";
  const mr = main.getBoundingClientRect(), sr = svg.getBoundingClientRect();
  top0 = mr.top + scrollY;
  const ys = panels.map((p) => p.getBoundingClientRect().top - mr.top + 22);
  const end = main.scrollHeight - 40, start = Math.max(0, ys[0] - CYCLE);
  const knots = [start, ...ys, end];
  let d = "";
  for (let k = 0; k < knots.length - 1; k++) {
    const y0 = knots[k], y1 = knots[k + 1], span = y1 - y0;
    if (span <= 0) continue;
    const n = Math.max(1, Math.round(span / CYCLE)), lead = k === 0;
    for (let y = y0; y <= y1; y += 3) {
      const ph = lead ? n - (n * (y1 - y)) / span : (n * (y - y0)) / span;
      const x = X0 - A * Math.cos(2 * Math.PI * ph);
      d += `${d ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`;
    }
  }
  svg.setAttribute("height", String(main.scrollHeight)); svg.style.height = `${main.scrollHeight}px`;
  document.getElementById("th-base").setAttribute("d", d);
  document.getElementById("th-done").setAttribute("d", d);
  const marks = document.getElementById("th-marks");
  marks.innerHTML = panels.map((p, i) => {
    const y = ys[i], reach = p.getBoundingClientRect().left - sr.left;
    return `<line class="th-tie" x1="${X0 - A}" y1="${y}" x2="${reach.toFixed(1)}" y2="${y}"/><circle class="th-trough" data-jump="${i}" cx="${X0 - A}" cy="${y}" r="4.5"/>`;
  }).join("");
  marks.querySelectorAll("[data-jump]").forEach((node) => {
    node.addEventListener("click", () => {
      const idx = Number(node.dataset.jump);
      panels[idx]?.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  });
  built = true; progress();
}
function progress() {
  if (progBar) {
    const maxScroll = Math.max(1, document.documentElement.scrollHeight - innerHeight);
    progBar.style.transform = `scaleX(${Math.min(1, Math.max(0, scrollY / maxScroll))})`;
  }
  if (!built) return;
  const h = scrollY + innerHeight * 0.55 - top0;
  document.getElementById("thread-done").setAttribute("height", String(Math.max(0, h)));
}
let raf = 0;
addEventListener("scroll", () => { if (!raf) raf = requestAnimationFrame(() => { raf = 0; progress(); }); }, { passive: true });
addEventListener("resize", build);
new ResizeObserver(() => build()).observe(main);
document.fonts?.ready.then(build);
build();

// 4. Scroll-reveal choreography for panels
if ("IntersectionObserver" in window && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
  const panels = document.querySelectorAll(".band > .panel");
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (e.isIntersecting) { e.target.classList.add("in-view"); io.unobserve(e.target); }
    }
  }, { threshold: 0.08, rootMargin: "0px 0px -30px 0px" });
  panels.forEach((p, i) => {
    if (i === 0) p.classList.add("in-view");
    else { p.classList.add("will-reveal"); io.observe(p); }
  });
}

// 5. Subtle cursor-reactive spotlight on panels
for (const panel of document.querySelectorAll(".panel")) {
  panel.addEventListener("pointermove", (e) => {
    const r = panel.getBoundingClientRect();
    panel.style.setProperty("--mx", `${((e.clientX - r.left) / r.width) * 100}%`);
    panel.style.setProperty("--my", `${((e.clientY - r.top) / r.height) * 100}%`);
  });
}

// 6. Optional Web Audio API trough-trigger ping (muted by default)
const actions = document.querySelector(".hdr-actions");
if (actions && (window.AudioContext || window.webkitAudioContext)) {
  let ctx = null, soundOn = false, lastPing = 0;
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "key ghost";
  btn.id = "btn-sound";
  btn.setAttribute("aria-pressed", "false");
  btn.title = "Toggle subtle audio ping on PHASELOCK trough triggers";
  btn.innerHTML = `<svg class="ico" viewBox="0 0 20 20" aria-hidden="true"><path d="M3.5 7.5h3.5l4-3.5v12l-4-3.5H3.5z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path class="snd-wave" d="M14 7.2a4 4 0 0 1 0 5.6M16.2 5a7 7 0 0 1 0 10" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg><span>Ping</span>`;
  actions.prepend(btn);

  btn.addEventListener("click", () => {
    soundOn = !soundOn;
    btn.setAttribute("aria-pressed", String(soundOn));
    if (soundOn && !ctx) ctx = new (window.AudioContext || window.webkitAudioContext)();
    if (soundOn && ctx?.state === "suspended") ctx.resume();
  });

  const ping = () => {
    if (!soundOn || !ctx) return;
    const now = performance.now();
    if (now - lastPing < 90) return;
    lastPing = now;
    const t = ctx.currentTime;
    const osc = ctx.createOscillator(), gain = ctx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(740, t);
    osc.frequency.exponentialRampToValueAtTime(520, t + 0.065);
    gain.gain.setValueAtTime(0.06, t);
    gain.gain.exponentialRampToValueAtTime(0.0001, t + 0.075);
    osc.connect(gain); gain.connect(ctx.destination);
    osc.start(t); osc.stop(t + 0.08);
  };

  const liveLamp = document.querySelector("#p-rose .dclass.live");
  if (liveLamp) {
    new MutationObserver(() => {
      if (liveLamp.classList.contains("hit")) ping();
    }).observe(liveLamp, { attributes: true, attributeFilter: ["class"] });
  }
}