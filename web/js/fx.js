// High-craft motion & interactive layer for PHASELOCK:
// 1. Living 60fps ambient alpha-wave background canvas (scroll + cursor reactive)
// 2. Choreographed hero stagger entrance & scroll unblur/glide choreography
// 3. Live Phase Dial bezel shockwaves synced to PHASELOCK triggers
// 4. Floating glass section-switcher dock (01–04) + clickable Alpha Thread nodes
// 5. Tactile 3D panel tilt, button click ripples, sliding pills & optional Audio Ping

const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;

// 1. Living 60fps ambient alpha-wave canvas behind the frosted glass panels
if (!reduced) {
  const bg = document.createElement("canvas");
  bg.id = "bg-waves";
  bg.setAttribute("aria-hidden", "true");
  document.body.prepend(bg);
  const g = bg.getContext("2d");
  let w = 0, h = 0, dpr = 1, mx = 0.5, my = 0.35, t = 0;

  const resizeBg = () => {
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = window.innerWidth;
    h = window.innerHeight;
    bg.width = Math.round(w * dpr);
    bg.height = Math.round(h * dpr);
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  resizeBg();
  addEventListener("resize", resizeBg, { passive: true });
  addEventListener("pointermove", (e) => {
    mx = e.clientX / Math.max(1, w);
    my = e.clientY / Math.max(1, h);
  }, { passive: true });

  const waves = [
    { amp: 34, freq: 0.0052, speed: 0.018, y: 0.24, col: "rgba(29, 78, 216, 0.16)", lw: 2.2 },
    { amp: 46, freq: 0.0038, speed: -0.013, y: 0.52, col: "rgba(255, 85, 0, 0.15)", lw: 2.4 },
    { amp: 28, freq: 0.0068, speed: 0.022, y: 0.76, col: "rgba(8, 145, 178, 0.14)", lw: 1.8 },
    { amp: 56, freq: 0.0029, speed: 0.010, y: 0.38, col: "rgba(37, 99, 235, 0.10)", lw: 1.5 }
  ];

  const renderBg = () => {
    if (!document.hidden) {
      t += 1;
      g.clearRect(0, 0, w, h);

      // soft moving ambient cobalt + signal orange light fields
      const ox1 = w * (0.18 + mx * 0.14 + Math.sin(t * 0.006) * 0.05);
      const oy1 = h * (0.15 + my * 0.12);
      const g1 = g.createRadialGradient(ox1, oy1, 20, ox1, oy1, w * 0.52);
      g1.addColorStop(0, "rgba(37, 99, 235, 0.22)");
      g1.addColorStop(1, "rgba(37, 99, 235, 0)");
      g.fillStyle = g1;
      g.fillRect(0, 0, w, h);

      const ox2 = w * (0.82 - mx * 0.12 + Math.cos(t * 0.005) * 0.05);
      const oy2 = h * (0.28 + (1 - my) * 0.15);
      const g2 = g.createRadialGradient(ox2, oy2, 20, ox2, oy2, w * 0.48);
      g2.addColorStop(0, "rgba(255, 85, 0, 0.16)");
      g2.addColorStop(1, "rgba(255, 85, 0, 0)");
      g.fillStyle = g2;
      g.fillRect(0, 0, w, h);

      const scrollShift = scrollY * 0.004;
      for (const wv of waves) {
        g.beginPath();
        g.strokeStyle = wv.col;
        g.lineWidth = wv.lw;
        const baseY = h * wv.y + (my - 0.5) * 28;
        for (let x = 0; x <= w; x += 12) {
          const y = baseY
            + Math.sin(x * wv.freq + t * wv.speed + scrollShift) * wv.amp
            + Math.cos(x * wv.freq * 0.45 - t * wv.speed * 0.7) * (wv.amp * 0.35);
          if (x === 0) g.moveTo(x, y); else g.lineTo(x, y);
        }
        g.stroke();
      }
    }
    requestAnimationFrame(renderBg);
  };
  requestAnimationFrame(renderBg);
}

// 2. Choreographed Hero Stagger Entrance
if (!reduced) {
  const heroTargets = document.querySelectorAll(".eyebrow, .hero-head h1, .hero-head .thesis, .dial-panel, .result, .rose-card, .seal");
  heroTargets.forEach((el, idx) => {
    el.style.opacity = "0";
    el.style.filter = "blur(6px)";
    el.style.transform = "translateY(30px) scale(0.975)";
    el.style.transition = `opacity 720ms cubic-bezier(0.16, 1, 0.3, 1) ${idx * 75}ms, transform 800ms cubic-bezier(0.16, 1, 0.3, 1) ${idx * 75}ms, filter 720ms ease ${idx * 75}ms`;
  });
  requestAnimationFrame(() => requestAnimationFrame(() => {
    heroTargets.forEach((el) => {
      el.style.opacity = "1";
      el.style.filter = "blur(0px)";
      el.style.transform = "none";
    });
    setTimeout(() => heroTargets.forEach((el) => {
      el.style.transition = "";
      el.style.transform = "";
      el.style.filter = "";
    }), 1500);
  }));
}

// 3. Sliding Segmented Pills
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

// 4. Header Scroll Progress Bar
const header = document.getElementById("header");
let progBar = null;
if (header) {
  progBar = document.createElement("span");
  progBar.className = "scroll-prog";
  progBar.setAttribute("aria-hidden", "true");
  header.appendChild(progBar);
}

// 5. Floating Glass Section-Switcher Dock (01–04)
const bands = [...document.querySelectorAll("#main > .band")];
const dockLabels = ["01 Dial", "02 Scope", "03 Board", "04 Record"];
let dockBtns = [];
if (bands.length === 4) {
  const nav = document.createElement("nav");
  nav.id = "float-nav";
  nav.setAttribute("aria-label", "Section navigation");
  nav.innerHTML = dockLabels.map((lbl, i) => `<button type="button" data-band="${i}">${lbl}</button>`).join("");
  document.body.appendChild(nav);
  dockBtns = [...nav.querySelectorAll("button")];
  dockBtns.forEach((btn, i) => {
    btn.addEventListener("click", () => bands[i].scrollIntoView({ behavior: "smooth", block: "start" }));
  });
}

// 6. Alpha Thread with Clickable Jump Nodes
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
  if (dockBtns.length) {
    let active = 0;
    const probe = innerHeight * 0.35;
    bands.forEach((b, i) => { if (b.getBoundingClientRect().top <= probe) active = i; });
    dockBtns.forEach((btn, i) => btn.classList.toggle("active", i === active));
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

// 7. Dramatic Scroll Unblur + Glide Choreography & Leaderboard Row Cascade
if ("IntersectionObserver" in window && !reduced) {
  const panels = document.querySelectorAll(".band > .panel");
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (e.isIntersecting) {
        e.target.classList.add("in-view");
        if (e.target.closest("#leaderboard")) {
          e.target.querySelectorAll("#lb-body tr").forEach((tr, i) => {
            tr.style.animation = `row-in 480ms cubic-bezier(0.16, 1, 0.3, 1) ${i * 55}ms both`;
          });
        }
        io.unobserve(e.target);
      }
    }
  }, { threshold: 0.06, rootMargin: "0px 0px -20px 0px" });
  panels.forEach((p, i) => {
    if (i === 0) p.classList.add("in-view");
    else { p.classList.add("will-reveal"); io.observe(p); }
  });
}

// 8. 3D Perspective Tilt + Luminous Spotlight Tracking on Panels
if (!reduced) {
  for (const panel of document.querySelectorAll(".panel")) {
    panel.addEventListener("pointermove", (e) => {
      const r = panel.getBoundingClientRect();
      const px = (e.clientX - r.left) / r.width;
      const py = (e.clientY - r.top) / r.height;
      panel.style.setProperty("--mx", `${px * 100}%`);
      panel.style.setProperty("--my", `${py * 100}%`);
      const rx = (0.5 - py) * 3.0;
      const ry = (px - 0.5) * 3.0;
      panel.style.transform = `perspective(1200px) rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg)`;
    });
    panel.addEventListener("pointerleave", () => { panel.style.transform = ""; });
  }
}

// 9. Tactile Button Click Ripples
if (!reduced) {
  document.addEventListener("pointerdown", (e) => {
    const btn = e.target.closest(".key, .seg button, #float-nav button");
    if (!btn || btn.disabled) return;
    const r = btn.getBoundingClientRect();
    const rip = document.createElement("span");
    rip.className = "click-rip";
    rip.style.left = `${e.clientX - r.left}px`;
    rip.style.top = `${e.clientY - r.top}px`;
    btn.style.position = btn.style.position || "relative";
    btn.style.overflow = "hidden";
    btn.appendChild(rip);
    setTimeout(() => rip.remove(), 520);
  });
}

// 10. Optional Audio Ping + Visual Bezel Shockwave on PHASELOCK Trigger Fires
const actions = document.querySelector(".hdr-actions");
const roseWrap = document.querySelector(".rose-wrap");
let ctx = null, soundOn = false, lastPing = 0;

if (actions && (window.AudioContext || window.webkitAudioContext)) {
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
}

const fireEffects = () => {
  if (roseWrap && !reduced) {
    roseWrap.classList.remove("fire-pulse");
    void roseWrap.offsetWidth;
    roseWrap.classList.add("fire-pulse");
  }
  if (!soundOn || !ctx) return;
  const now = performance.now();
  if (now - lastPing < 90) return;
  lastPing = now;
  const t = ctx.currentTime;
  const osc = ctx.createOscillator(), gain = ctx.createGain();
  osc.type = "sine";
  osc.frequency.setValueAtTime(760, t);
  osc.frequency.exponentialRampToValueAtTime(510, t + 0.07);
  gain.gain.setValueAtTime(0.06, t);
  gain.gain.exponentialRampToValueAtTime(0.0001, t + 0.08);
  osc.connect(gain); gain.connect(ctx.destination);
  osc.start(t); osc.stop(t + 0.085);
};

const liveLamp = document.querySelector("#p-rose .dclass.live");
if (liveLamp) {
  new MutationObserver(() => {
    if (liveLamp.classList.contains("hit")) fireEffects();
  }).observe(liveLamp, { attributes: true, attributeFilter: ["class"] });
}

// 11. Story & About link in the header bar
const hdrActs = document.querySelector(".hdr-actions");
if (hdrActs && !document.getElementById("btn-story")) {
  const link = document.createElement("a");
  link.className = "key ghost";
  link.id = "btn-story";
  link.href = "about.html";
  link.style.textDecoration = "none";
  link.title = "Read the interactive scroll story & architecture guide";
  link.innerHTML = `<svg class="ico" viewBox="0 0 20 20" aria-hidden="true"><path d="M4 4.5h9a2 2 0 0 1 2 2v9H6a2 2 0 0 0-2 2z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="M7.5 8h4.5M7.5 11h3.5" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg><span>Story</span>`;
  hdrActs.prepend(link);
}
