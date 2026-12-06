// Page motion, separate from the instrument: scroll reveals, the sliding pill inside segmented keys, and a light sheen that follows
// the pointer on cards. Nothing here reads or changes data. Under prefers-reduced-motion the reveals are skipped (everything is
// shown at once) and the CSS drops every transition and animation.
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
document.documentElement.classList.add("fx");

// scroll reveals: a band glides in once, when it reaches the viewport
const reveals = document.querySelectorAll(".reveal");
if (still || !("IntersectionObserver" in window)) reveals.forEach((el) => el.classList.add("in"));
else {
  const io = new IntersectionObserver((es) => {
    for (const e of es) if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
  }, { rootMargin: "0px 0px -8% 0px", threshold: 0.06 });
  reveals.forEach((el) => io.observe(el));
}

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
for (const seg of document.querySelectorAll(".seg")) {
  place(seg);
  new MutationObserver(() => place(seg)).observe(seg, { childList: true, subtree: true, attributes: true, attributeFilter: ["aria-pressed"] });
  new ResizeObserver(() => place(seg)).observe(seg);
}
document.fonts?.ready.then(() => document.querySelectorAll(".seg").forEach(place));
requestAnimationFrame(() => requestAnimationFrame(() => document.documentElement.classList.add("fx-ready")));   // no slide on the initial placement

// pointer sheen on cards: the light sits where the pointer is
if (!still) for (const el of document.querySelectorAll(".sheen")) {
  el.addEventListener("pointermove", (e) => {
    const r = el.getBoundingClientRect();
    el.style.setProperty("--mx", `${(e.clientX - r.left).toFixed(0)}px`);
    el.style.setProperty("--my", `${(e.clientY - r.top).toFixed(0)}px`);
  }, { passive: true });
}
