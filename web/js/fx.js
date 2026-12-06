// High-craft motion engine for PHASELOCK:
// 1. Choreographed above-the-fold hero stagger entrance
// 2. Smooth sliding cobalt/teal segmented pills
// 3. Live oscillating + scroll-linked Alpha Thread with clickable jump nodes
// 4. Interactive 3D perspective tilt + cursor-tracking border/surface light on panels
// 5. Scroll-triggered scale/glide choreography & header progress bar
// 6. Optional Web Audio API trough-trigger ping (muted by default)

const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;

// 1. Choreographed Hero Entrance (runs immediately on load)
if (!reduced) {
  const heroTargets = document.querySelectorAll(".eyebrow, .hero-head h1, .hero-head .thesis, .dial-panel, .result, .rose-card, .seal");
  heroTargets.forEach((el, idx) => {
    el.style.opacity = "0";
    el.style.transform = "translateY(24px) scale(0.985)";
    el.style.transition = `opacity 680ms cubic-bezier(0.16, 1, 0.3, 1) ${idx * 75}ms, transform 760ms cubic-bezier(0.16, 1, 0.3, 1) ${idx * 75}ms`;
  });
  requestAnimationFrame(() => requestAnimationFrame(() => {
    heroTargets.forEach((el) => {
      el.style.opacity = "1";
      el.style.transform = "none";
    });
    setTimeout(() => heroTargets.forEach((el) => { el.style.transition = ""; el.style.transform = ""; }), 1400);
  }));
}

// 2. Segmented keys sliding pill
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

// 3. Header scroll progress bar
const header = document.getElementById("header");
let progBar = null;
if (header) {
  progBar = document.createElement("span");
  progBar.className = "scroll-prog";
  progBar.setAttribute("aria-hidden", "true");
  header.appendChild(progBar);
}

// 4. Alpha thread with clickable jump nodes
const svg = document.getElementById("thread"), main = document.getElementById("main");
const X0 = 24, A = 9, CYCLE = 140;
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
    return `<line class="th-tie" x1="${X0 - A}" y1="${y}" x2="${reach.toFixed(1)}" y2="${y}"/><circle class="th-trough" data-jump="${i}" cx="${X0 - A}" cy="${y}" r="5"/>`;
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

// 5. Scroll-reveal choreography for lower sections
if ("IntersectionObserver" in window && !reduced) {
  const panels = document.querySelectorAll(".band > .panel");
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (e.isIntersecting) { e.target.classList.add("in-view"); io.unobserve(e.target); }
    }
  }, { threshold: 0.06, rootMargin: "0px 0px -24px 0px" });
  panels.forEach((p, i) => {
    if (i === 0) p.classList.add("in-view");
    else { p.classList.add("will-reveal"); io.observe(p); }
  });
}

// 6. Interactive 3D perspective tilt + cursor spotlight on instrument plates
if (!reduced) {
  for (const panel of document.querySelectorAll(".panel")) {
    panel.addEventListener("pointermove", (e) => {
      const r = panel.getBoundingClientRect();
      const px = (e.clientX - r.left) / r.width;
      const py = (e.clientY - r.top) / r.height;
      panel.style.setProperty("--mx", `${px * 100}%`);
      panel.style.setProperty("--my", `${py * 100}%`);
      const rx = (0.5 - py) * 2.2;
      const ry = (px - 0.5) * 2.2;
      panel.style.transform = `perspective(1400px) rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg)`;
    });
    panel.addEventListener("pointerleave", () => {
      panel.style.transform = "";
    });
  }
}

// 7. Optional Web Audio API trough-trigger ping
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