// Canvas 2D renderers: scope (2 s sweep with a 2 px erase bar; DESIGN v0.3 §5) and trigger raster. Colours come from the CSS tokens.
import { FIRE, ABS_WARMUP, ABS_GATE, OFFSET_BIT } from "./core.js";
import { BINS } from "./circ.js";

const WIN_S = 2, AHEAD_S = 0.2;           // 2 s: ~20 alpha cycles across the scope, so phase is readable (10 s drew a solid band)
const label = (g, txt, x, y, bg) => { const m = g.measureText(txt); const f = g.fillStyle; g.fillStyle = bg; g.fillRect(x - 2, y - 11, m.width + 4, 14); g.fillStyle = f; g.fillText(txt, x, y); };           // sweep length; blank/forecast span ahead of the erase bar
const tokens = (names) => Object.fromEntries(names.map((n) => [n, getComputedStyle(document.documentElement).getPropertyValue(`--${n}`).trim()]));

export function setupCanvas(canvas) {
  const dpr = window.devicePixelRatio || 1;
  const w = Math.max(1, Math.floor(canvas.clientWidth)), h = Math.max(1, Math.floor(canvas.clientHeight));
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) { canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr); }
  const g = canvas.getContext("2d");
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { g, w, h };
}

/** Sweep geometry: the segments to draw for a cursor sample. x(i) = (i - base) * W / win inside each segment. */
export function sweepSegments(cursor, fs) {
  const win = WIN_S * fs, ahead = Math.round(AHEAD_S * fs);
  const base = Math.floor(cursor / win) * win;
  const segs = [{ a: base, b: Math.floor(cursor) + 1, base }];
  const prevA = Math.max(base - win, Math.floor(cursor) + 1 + ahead - win);
  if (base > 0 && prevA < base) segs.unshift({ a: Math.max(0, prevA), b: base, base: base - win });
  return { win, ahead, base, segs };
}

function column(a, b, base, c, spp) {
  const i0 = Math.max(a, Math.ceil(base + c * spp)), i1 = Math.min(b, Math.ceil(base + (c + 1) * spp));
  return [i0, i1];
}

function strokeDecimated(g, seg, W, win, val, y) {
  const spp = win / W;
  if (spp >= 1) {
    const c0 = Math.floor((seg.a - seg.base) / spp), c1 = Math.ceil((seg.b - seg.base) / spp);
    g.beginPath();
    let open = false;
    for (let c = c0; c < c1; c++) {
      const [i0, i1] = column(seg.a, seg.b, seg.base, c, spp);
      let lo = Infinity, hi = -Infinity;
      for (let i = i0; i < i1; i++) { const v = val(i); if (v === v) { if (v < lo) lo = v; if (v > hi) hi = v; } }
      if (lo === Infinity) { open = false; continue; }
      const x = c + 0.5;
      if (open) g.lineTo(x, y(lo)); else { g.moveTo(x, y(lo)); open = true; }
      g.lineTo(x, y(hi));
    }
    g.stroke();
  } else {                               // fewer than one sample per pixel: raw samples as 2 px markers, never smoothed
    for (let i = seg.a; i < seg.b; i++) { const v = val(i); if (v === v) g.fillRect((i - seg.base) / spp - 1, y(v) - 1, 2, 2); }
  }
}

export class Scope {
  constructor(canvas, fs) {
    this.canvas = canvas; this.fs = fs;
    this.t = tokens(["surface", "grid", "text", "text-muted", "text-faint", "trace-ours", "trace-raw", "trace-forecast"]);
    this.gridCache = null;
  }
  fontPx() { return parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--t-label")) || 12; }

  drawGrid(w, h, fs) {
    const c = document.createElement("canvas");
    c.width = w * (window.devicePixelRatio || 1); c.height = h * (window.devicePixelRatio || 1);
    const g = c.getContext("2d"); g.scale(window.devicePixelRatio || 1, window.devicePixelRatio || 1);
    g.strokeStyle = this.t.grid; g.lineWidth = 1;
    for (let k = 0; k <= 100; k++) {      // 100 ms minor, 1 s major
      const x = Math.round((k / 100) * w) + 0.5, major = k % 10 === 0;
      g.globalAlpha = major ? 1 : 0.5;
      g.beginPath(); g.moveTo(x, major ? 0 : h * 0.45); g.lineTo(x, major ? h : h * 0.55); g.stroke();
    }
    g.globalAlpha = 1;
    g.beginPath(); g.moveTo(0, h * 0.62 + 0.5); g.lineTo(w, h * 0.62 + 0.5); g.stroke();
    this.gridCache = { c, w, h };
  }

  /** s: {cursor, input, lane, ampRef, rawRefUv, dTot, validStart, label} */
  draw(s) {
    const { g, w, h } = setupCanvas(this.canvas);
    const fs = this.fs, T = this.t;
    if (!this.gridCache || this.gridCache.w !== w || this.gridCache.h !== h) this.drawGrid(w, h, fs);
    g.clearRect(0, 0, w, h);
    g.drawImage(this.gridCache.c, 0, 0, w, h);
    const fpx = this.fontPx();
    g.font = `400 ${fpx}px ${getComputedStyle(document.documentElement).getPropertyValue("--font-mono")}`;
    const rawH = h * 0.62, bpMid = rawH + (h - rawH) / 2, bpHalf = (h - rawH) / 2 - 4;
    const { win, ahead, segs } = sweepSegments(s.cursor, fs);
    const cur = Math.floor(s.cursor);
    const yRaw = (v) => rawH / 2 - (v / (2 * s.rawRefUv)) * (rawH - 8);
    const L = s.lane;
    const dTot = s.dTot;
    const phNow = (i) => (L.phase[i] - (L.dphi[i] * dTot) / 256);
    const recon = (i) => (L.kflags[i] & ABS_WARMUP || L.amp[i] <= 0 ? NaN : (L.amp[i] / s.ampRef) * Math.cos((phNow(i) * 2 * Math.PI) / 65536));
    const yBp = (v) => bpMid - v * bpHalf;
    const upTo = L ? Math.min(cur, L.avail - 1) : cur;

    for (const seg of segs) {
      const sg = { ...seg, b: Math.min(seg.b, upTo + 1) };
      if (sg.b <= sg.a) continue;
      g.save(); g.beginPath(); g.rect(0, 0, w, rawH); g.clip();
      g.strokeStyle = T["trace-raw"]; g.fillStyle = T["trace-raw"]; g.lineWidth = 1; g.setLineDash([]);
      strokeDecimated(g, sg, w, win, (i) => s.input[i] / 64, yRaw);
      g.restore();
      if (L) {
        g.save(); g.beginPath(); g.rect(0, rawH, w, h - rawH); g.clip();
        g.strokeStyle = T["trace-ours"]; g.fillStyle = T["trace-ours"]; g.lineWidth = 2;
        strokeDecimated(g, sg, w, win, recon, yBp);
        g.restore();
      }
    }
    // erase bar and dotted forecast ahead of the cursor (extrapolated at the tracked frequency)
    const cur0 = segs[segs.length - 1];
    const xc = ((cur - cur0.base) / win) * w;
    g.fillStyle = T["text-faint"]; g.fillRect(xc - 1, 0, 2, h);
    if (L && cur < L.avail && !(L.kflags[cur] & ABS_WARMUP) && L.amp[cur] > 0) {
      g.strokeStyle = T["trace-forecast"]; g.lineWidth = 1.5; g.setLineDash([2, 3]);
      g.beginPath();
      const th0 = phNow(cur), d = L.dphi[cur], A = L.amp[cur] / s.ampRef;
      for (let k = 0; k <= ahead; k += 2) {
        const v = A * Math.cos(((th0 + (d * k) / 256) * 2 * Math.PI) / 65536), x = xc + (k / win) * w;
        if (k === 0) g.moveTo(x, yBp(v)); else g.lineTo(x, yBp(v));
      }
      g.stroke(); g.setLineDash([]);
    }
    // scale bar (microvolts) and direct labels
    g.fillStyle = T["text-muted"]; g.strokeStyle = T["text-muted"]; g.lineWidth = 1;
    const barPx = (s.barUv / (2 * s.rawRefUv)) * (rawH - 8);
    g.beginPath(); g.moveTo(8.5, rawH - 8 - barPx); g.lineTo(8.5, rawH - 8); g.stroke();
    label(g, `${s.barUv} µV`, 14, rawH - 8, T.surface);
    g.fillText("RAW", Math.min(w - 40, xc + 8), fpx + 2);
    g.fillStyle = T["trace-ours"]; g.fillText("PL", Math.min(w - 24, xc + 8), bpMid - bpHalf + 6);
    g.fillStyle = T["text-muted"];
    for (let k = 0; k < WIN_S * 2; k++) label(g, `${(k / 2).toFixed(1)} s`, (k / (WIN_S * 2)) * w + 4, h - 4, T.surface);
    return { w, h };
  }
}

const REASONS = [[ABS_GATE, "gate closed"], [8, "frequency"], [16, "forecast unstable"], [32, "refractory"], [64, "no crossing"], [2, "warm-up"]];
export const reasonText = (b) => {
  if (b & FIRE) return "FIRE";
  const r = REASONS.filter(([m]) => b & m).map(([, t]) => t);
  return r.length ? `abstain: ${r.join(", ")}` : "no data";
};

export class Raster {
  constructor(canvas, fs) {
    this.canvas = canvas; this.fs = fs;
    this.t = tokens(["surface", "text", "text-muted", "trace-ours", "trace-baseline", "text-faint"]);
    this.geom = null;
  }
  /** lanes: [{name, bytes (packed gate lane), ours}]. s: {cursor, validStart} */
  draw(lanes, s) {
    const { g, w, h } = setupCanvas(this.canvas);
    const T = this.t, fs = this.fs;
    g.clearRect(0, 0, w, h);
    const fpx = parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--t-label")) || 12;
    g.font = `400 ${fpx}px ${getComputedStyle(document.documentElement).getPropertyValue("--font-mono")}`;
    const laneH = Math.floor((h - 8) / 2), { win, segs } = sweepSegments(s.cursor, fs);
    const spp = win / w, cur = Math.floor(s.cursor);
    this.geom = { w, h, laneH, win, segs, lanes };
    lanes.forEach((ln, li) => {
      const y0 = 4 + li * (laneH + 0);
      g.strokeStyle = ln.ours ? T["trace-ours"] : T["trace-baseline"]; g.fillStyle = g.strokeStyle;
      for (const seg of segs) {
        const b = Math.min(seg.b, cur + 1);
        const c0 = Math.floor((seg.a - seg.base) / spp), c1 = Math.ceil((b - seg.base) / spp);
        let run = -1;
        const flush = (cEnd) => {
          if (run >= 0) { g.setLineDash([]); g.lineWidth = 1; g.strokeRect(run + 0.5, y0 + laneH * 0.6, Math.max(1, cEnd - run - 1), laneH * 0.4 - 2); run = -1; }
        };
        for (let c = c0; c < c1; c++) {
          const i0 = Math.max(seg.a, Math.ceil(seg.base + c * spp)), i1 = Math.min(b, Math.ceil(seg.base + (c + 1) * spp));
          let fire = false, closed = 0, valid = 0;
          for (let i = i0; i < i1; i++) {
            const v = ln.bytes[i];
            if (i < s.validStart) continue;
            valid++;
            if (v & FIRE) { fire = true; break; }
            if (v & ABS_GATE) closed++;
          }
          if (fire) {
            flush(c);
            if (ln.ours) { g.fillRect(c, y0, 2, laneH - 2); }
            else { g.setLineDash([6, 4]); g.lineWidth = 1.5; g.beginPath(); g.moveTo(c + 0.75, y0); g.lineTo(c + 0.75, y0 + laneH - 2); g.stroke(); g.setLineDash([]); }
          } else if (valid && closed * 2 >= valid) { if (run < 0) run = c; }
          else flush(c);
        }
        flush(c1);
      }
      g.fillStyle = T["text-muted"];
      g.fillText(ln.name, 6, y0 + fpx + 2);
    });
    const xc = ((cur - segs[segs.length - 1].base) / win) * w;
    g.fillStyle = T["text-faint"]; g.fillRect(xc - 1, 0, 2, h);
  }
  /** Sample index and lane under canvas x/y, or null. */
  hit(x, y, cursor) {
    const G = this.geom; if (!G) return null;
    const li = y < 4 + G.laneH ? 0 : 1, spp = G.win / G.w, cur = Math.floor(cursor);
    for (const seg of G.segs) {
      const i = Math.floor(seg.base + x * spp);
      if (i >= seg.a && i < Math.min(seg.b, cur + 1)) {
        let best = i;
        for (let j = i; j < Math.min(i + Math.ceil(spp), seg.b); j++) if (G.lanes[li].bytes[j] & FIRE) { best = j; break; }
        return { lane: li, i: best, byte: G.lanes[li].bytes[best] };
      }
    }
    return null;
  }
}

/** Rose: wedge path for a bin; radius = sqrt(count) so that area is proportional to count. 0 deg at 12 o'clock, clockwise. */
export function rosePath(counts, maxCount, R) {
  let d = "";
  for (let b = 0; b < BINS; b++) {
    if (!counts[b]) continue;
    const r = R * Math.sqrt(counts[b] / maxCount);
    const a0 = ((b - 18) * 10 - 5) * Math.PI / 180, a1 = a0 + (10 * Math.PI) / 180;
    const p = (a, rr) => `${(rr * Math.sin(a)).toFixed(2)} ${(-rr * Math.cos(a)).toFixed(2)}`;
    d += `M0 0L${p(a0, r)}A${r.toFixed(2)} ${r.toFixed(2)} 0 0 1 ${p(a1, r)}Z`;
  }
  return d;
}
export const roseOutline = (counts, maxCount, R) => {
  const pts = [];
  for (let b = 0; b < BINS; b++) {
    const r = R * Math.sqrt(counts[b] / maxCount);
    for (const off of [-5, 5]) { const a = ((b - 18) * 10 + off) * Math.PI / 180; pts.push(`${(r * Math.sin(a)).toFixed(2)} ${(-r * Math.cos(a)).toFixed(2)}`); }
  }
  return `M${pts.join("L")}Z`;
};
