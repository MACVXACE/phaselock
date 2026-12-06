// Page motion that belongs to the instrument, nothing else: the pill that slides to the pressed segmented key, and the alpha thread,
// one continuous wave down the left margin with a trough at the start of each numbered panel; the part already scrolled past is
// drawn in signal orange. Nothing here reads or changes data. Under prefers-reduced-motion the CSS drops the pill's slide.

// segmented keys: one pill slides to the pressed key (main.js builds the keys and sets aria-pressed; the pill follows)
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
requestAnimationFrame(() => requestAnimationFrame(() => document.documentElement.classList.add("fx-ready")));   // no slide on the initial placement

// the alpha thread: troughs (leftmost points) sit at each panel's index label, with whole cycles between them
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
      const ph = lead ? n - (n * (y1 - y)) / span : (n * (y - y0)) / span;   // integer cycles: a trough at every panel
      const x = X0 - A * Math.cos(2 * Math.PI * ph);
      d += `${d ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`;
    }
  }
  svg.setAttribute("height", String(main.scrollHeight)); svg.style.height = `${main.scrollHeight}px`;
  document.getElementById("th-base").setAttribute("d", d);
  document.getElementById("th-done").setAttribute("d", d);
  document.getElementById("th-marks").innerHTML = panels.map((p, i) => {
    const y = ys[i], reach = p.getBoundingClientRect().left - sr.left;
    return `<line class="th-tie" x1="${X0 - A}" y1="${y}" x2="${reach.toFixed(1)}" y2="${y}"/><circle class="th-trough" cx="${X0 - A}" cy="${y}" r="3.5"/>`;
  }).join("");
  built = true; progress();
}
function progress() {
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
