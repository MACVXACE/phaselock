// Canvas 2D renderers for the live instrument (v0.4 behaviour): scope (2 s sweep with a phosphor write head), trigger raster (with
// fire pulse rings at the playhead) and the polar phase rose (with a ripple when a PHASELOCK trigger lands), drawn on the dark well
// with thin luminous lines (raw EEG in alabaster, PHASELOCK in vermilion-amber, the baseline in ice blue, gating in emerald). All
// drawn at devicePixelRatio. Colours come from the CSS tokens. The glow is decoration only: it never moves or reshapes a trace.
// Linked highlights: the raster and rose take a hovered lane (leaderboard row), the gate key's hover (gate-closed stretches turn
// teal), a hovered trigger (its rose wedge) and a hovered rose wedge (the triggers that landed in it).
import { FIRE, ABS_WARMUP, ABS_GATE } from "./core.js";
import { BINS, binOf } from "./circ.js";

const WIN_S = 2, AHEAD_S = 0.2, RAW_FRAC = 0.45;   // the kernel's estimate (the thing under test) gets the larger band           // 2 s: ~20 alpha cycles across the scope, so phase is readable; 0.2 s erase gap ahead
const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(`--${n}`).trim();
const tokens = (names) => Object.fromEntries(names.map((n) => [n, css(n)]));
const PULSE_MS = 720;
const easeOut = (p) => 1 - Math.pow(1 - p, 3);

/** Text on a translucent backing so labels never sit on a trace. */
function chip(g, txt, x, y, color, bg, align = "left") {
  const m = g.measureText(txt), w = m.width + 10, h = 18;
  const x0 = align === "right" ? x - w : x;
  g.save();
  g.fillStyle = bg; g.globalAlpha = 0.92;
  g.beginPath(); g.roundRect(x0, y - 13, w, h, 4); g.fill();
  g.globalAlpha = 1; g.fillStyle = color; g.fillText(txt, x0 + 5, y);
  g.restore();
}

export function setupCanvas(canvas) {
  const dpr = window.devicePixelRatio || 1;
  const w = Math.max(1, Math.floor(canvas.clientWidth)), h = Math.max(1, Math.floor(canvas.clientHeight));
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) { canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr); }
  const g = canvas.getContext("2d");
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { g, w, h, dpr };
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

/** Graticule shared by scope and raster: 100 ms minor, 500 ms major, edge calibration ticks every 20 ms. */
function graticule(g, w, h, T, bands) {
  g.lineWidth = 1;
  for (let k = 0; k <= 20; k++) {
    const x = Math.round((k / 20) * w) + 0.5, major = k % 5 === 0;
    g.strokeStyle = major ? T["well-grid-2"] : T["well-grid"];
    g.beginPath(); g.moveTo(x, 0); g.lineTo(x, h); g.stroke();
  }
  g.strokeStyle = T["well-grid-2"];
  for (let k = 0; k <= 100; k++) {
    const x = Math.round((k / 100) * w) + 0.5, len = k % 5 === 0 ? 6 : 3;
    g.beginPath(); g.moveTo(x, 0); g.lineTo(x, len); g.moveTo(x, h); g.lineTo(x, h - len); g.stroke();
    for (const yb of bands) { g.beginPath(); g.moveTo(x, Math.round(yb) + 0.5 - len / 2); g.lineTo(x, Math.round(yb) + 0.5 + len / 2); g.stroke(); }
  }
  for (const yb of bands) {
    g.save(); g.setLineDash([1, 3]); g.strokeStyle = T["well-grid-2"];
    g.beginPath(); g.moveTo(0, Math.round(yb) + 0.5); g.lineTo(w, Math.round(yb) + 0.5); g.stroke(); g.restore();
  }
}

const WELL = ["well", "well-2", "well-grid", "well-grid-2", "well-ink", "well-muted", "trace-raw", "vermilion-well", "cobalt-well", "teal-well", "vermilion-text", "font-sans", "font-mono"];

export class Scope {
  constructor(canvas, fs) {
    this.canvas = canvas; this.fs = fs;
    this.t = tokens(WELL);
    this.gridCache = null;
  }

  drawGrid(w, h, dpr) {
    const c = document.createElement("canvas");
    c.width = Math.round(w * dpr); c.height = Math.round(h * dpr);
    const g = c.getContext("2d"); g.scale(dpr, dpr);
    const rawH = h * RAW_FRAC;
    graticule(g, w, h, this.t, [rawH / 2, rawH + (h - rawH) / 2]);
    g.strokeStyle = this.t["well-grid-2"]; g.lineWidth = 1;
    g.beginPath(); g.moveTo(0, Math.round(rawH) + 0.5); g.lineTo(w, Math.round(rawH) + 0.5); g.stroke();
    this.gridCache = { c, w, h, dpr };
  }

  /** s: {cursor, raw (display-centred µV), paused, lane, prevLane, prevDTot, fade, rawRefUv, barUv, dTot, channel}. The PL scale is lane.ampRef. */
  draw(s) {
    const { g, w, h, dpr } = setupCanvas(this.canvas);
    const fs = this.fs, T = this.t;
    if (!this.gridCache || this.gridCache.w !== w || this.gridCache.h !== h || this.gridCache.dpr !== dpr) this.drawGrid(w, h, dpr);
    g.clearRect(0, 0, w, h);
    g.drawImage(this.gridCache.c, 0, 0, w, h);
    const rawH = h * RAW_FRAC, bpMid = rawH + (h - rawH) / 2, bpHalf = (h - rawH) / 2 - 10;
    const { win, ahead, segs } = sweepSegments(s.cursor, fs);
    const cur = Math.floor(s.cursor);
    const yRaw = (v) => rawH / 2 - (v / (2 * s.rawRefUv)) * (rawH - 16);
    const yBp = (v) => bpMid - v * bpHalf;
    let clipped = false;
    const recon = (L, dTot) => (i) => {
      if (L.kflags[i] & ABS_WARMUP || L.amp[i] <= 0) return NaN;
      const v = (L.amp[i] / (L.ampRef || 1)) * Math.cos(((L.phase[i] - (L.dphi[i] * dTot) / 256) * 2 * Math.PI) / 65536);
      if (v > 1 || v < -1) clipped = true;
      return v;
    };
    g.lineJoin = "round";

    segs.forEach((seg, si) => {
      const older = si < segs.length - 1;
      g.globalAlpha = older ? 0.7 : 1;
      const sg = { ...seg, b: Math.min(seg.b, cur + 1) };
      if (sg.b <= sg.a) return;
      g.save(); g.beginPath(); g.rect(0, 0, w, rawH); g.clip();
      g.strokeStyle = T["trace-raw"]; g.fillStyle = T["trace-raw"]; g.lineWidth = 1; g.globalAlpha *= 0.75;   // dense raw EEG reads as a texture, not a black block
      strokeDecimated(g, sg, w, win, (i) => s.raw[i], yRaw);
      g.restore();
      const lanes = [[s.lane, s.dTot, 1]];
      if (s.prevLane && s.fade < 1) { lanes[0][2] = s.fade; lanes.unshift([s.prevLane, s.prevDTot, 1 - s.fade]); }
      for (const [L, dT, a] of lanes) {
        if (!L) continue;
        const up = { ...sg, b: Math.min(sg.b, L.avail) };
        if (up.b <= up.a) continue;
        g.save(); g.beginPath(); g.rect(0, rawH, w, h - rawH); g.clip();
        g.globalAlpha = (older ? 0.7 : 1) * a;
        g.strokeStyle = T["vermilion-well"]; g.fillStyle = T["vermilion-well"]; g.lineWidth = 1.75;
        strokeDecimated(g, up, w, win, recon(L, dT), yBp);
        g.restore();
      }
    });
    g.globalAlpha = 1;

    const L = s.lane, cur0 = segs[segs.length - 1];
    const xc = ((cur - cur0.base) / win) * w;
    // phosphor: the newest 120 ms of both traces are redrawn brighter with a glow that fades toward the past, and the write head
    // carries a lit dot on each trace (same samples, same decimation; only brightness changes)
    const t0 = Math.max(cur0.a, cur - Math.round(0.12 * fs) + 1);
    if (cur >= t0) {
      const K = 4, plV = L ? recon(L, s.dTot) : null;
      for (let k = 0; k < K; k++) {
        const a = t0 + Math.floor((k * (cur + 1 - t0)) / K), b = Math.min(cur + 1, t0 + Math.floor(((k + 1) * (cur + 1 - t0)) / K) + 1);
        if (b <= a) continue;
        const sg = { a, b, base: cur0.base }, al = (k + 1) / K;
        g.save(); g.beginPath(); g.rect(0, 0, w, rawH); g.clip();
        g.globalAlpha = al; g.strokeStyle = T["well-ink"]; g.fillStyle = T["well-ink"]; g.lineWidth = 1.25; g.shadowColor = T["trace-raw"]; g.shadowBlur = 6;
        strokeDecimated(g, sg, w, win, (i) => s.raw[i], yRaw); g.restore();
        const up = L ? { ...sg, b: Math.min(b, L.avail) } : null;
        if (up && up.b > up.a) {
          g.save(); g.beginPath(); g.rect(0, rawH, w, h - rawH); g.clip();
          g.globalAlpha = al; g.strokeStyle = T["vermilion-well"]; g.fillStyle = T["vermilion-well"]; g.lineWidth = 2.25; g.shadowColor = T["vermilion-well"]; g.shadowBlur = 12;
          strokeDecimated(g, up, w, win, plV, yBp); g.restore();
        }
      }
      const head = (x, y, col, r, blur) => { g.save(); g.fillStyle = col; g.shadowColor = col; g.shadowBlur = blur; g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill(); g.restore(); };
      const rv = s.raw[cur];
      if (rv === rv) head(xc, Math.max(6, Math.min(rawH - 6, yRaw(rv))), T["well-ink"], 2.5, 10);
      const pv = plV && cur < L.avail ? plV(cur) : NaN;
      if (pv === pv) head(xc, Math.max(rawH + 6, Math.min(h - 6, yBp(pv))), T["vermilion-well"], 3.5, 16);
    }
    // dotted sinusoid at the tracked frequency, ahead of the cursor (not the AR forecast)
    if (L && cur < L.avail && !(L.kflags[cur] & ABS_WARMUP) && L.amp[cur] > 0) {
      g.save(); g.beginPath(); g.rect(0, rawH, w, h - rawH); g.clip();
      g.strokeStyle = T["vermilion-well"]; g.globalAlpha = 0.85; g.lineWidth = 1.5; g.setLineDash([2, 4]);
      g.beginPath();
      const th0 = L.phase[cur] - (L.dphi[cur] * s.dTot) / 256, d = L.dphi[cur], A = L.amp[cur] / (L.ampRef || 1);
      for (let k = 0; k <= ahead; k += 2) {
        const v = A * Math.cos(((th0 + (d * k) / 256) * 2 * Math.PI) / 65536), x = xc + (k / win) * w;
        if (k === 0) g.moveTo(x, yBp(v)); else g.lineTo(x, yBp(v));
      }
      g.stroke(); g.restore();
    }
    // playhead: hairline with a cap marker
    g.fillStyle = T["well-ink"]; g.globalAlpha = 0.8;
    g.fillRect(Math.round(xc) - 0.75, 0, 1.5, h);
    g.beginPath(); g.moveTo(xc - 5, 0); g.lineTo(xc + 5, 0); g.lineTo(xc, 6); g.closePath(); g.fill();
    g.globalAlpha = 1;

    // scale bar (microvolts), band labels, time labels
    const sans = T["font-sans"], mono = T["font-mono"];
    const barPx = (s.barUv / (2 * s.rawRefUv)) * (rawH - 16);
    g.strokeStyle = T["well-muted"]; g.lineWidth = 1.5;
    g.beginPath(); g.moveTo(14.5, rawH - 12 - barPx); g.lineTo(14.5, rawH - 12); g.moveTo(11, rawH - 12 - barPx + 0.5); g.lineTo(18, rawH - 12 - barPx + 0.5); g.moveTo(11, rawH - 11.5); g.lineTo(18, rawH - 11.5); g.stroke();
    g.font = `500 12px ${mono}`;
    chip(g, `${s.barUv} µV`, 22, rawH - 12 - barPx / 2 + 4, T["well-muted"], T.well);
    // labels in sentence case, untracked; the channel caption takes a second row when the screen is too narrow for one
    g.font = `600 12px ${sans}`;
    const rawLbl = "Raw EEG", rawEnd = 10 + g.measureText(rawLbl).width + 10;
    chip(g, rawLbl, 10, 22, T["well-ink"], T.well);
    g.font = `500 12px ${sans}`;
    const cap = `${s.channel || ""} · 1 s mean removed · clipped at ±${Math.round(s.rawRefUv)} µV for display`;
    const pausedW = s.paused ? 70 : 0;
    if (rawEnd + 12 + g.measureText(cap).width + 10 + pausedW <= w - 10) chip(g, cap, rawEnd + 12, 22, T["well-muted"], T.well);
    else chip(g, cap, 10, 44, T["well-muted"], T.well);
    g.font = `600 12px ${sans}`;
    const plLong = "PHASELOCK kernel alpha estimate", dotLong = "Dotted: sinusoid at the tracked frequency, not the AR forecast";
    const longFits = 10 + g.measureText(plLong).width + 40 + g.measureText(dotLong).width + 20 <= w;
    chip(g, longFits ? plLong : "PHASELOCK estimate", 10, rawH + 22, T["vermilion-text"], T.well);
    g.font = `500 12px ${sans}`;
    chip(g, longFits ? dotLong : "Dotted: sinusoid, not AR forecast", w - 10, rawH + 22, T["well-muted"], T.well, "right");
    if (clipped) chip(g, "Peaks clipped for display (not kernel SAT)", w - 10, h - 30, T["well-ink"], T.well, "right");
    if (s.paused) { g.font = `600 12px ${sans}`; chip(g, "Paused", w - 10, 22, T["well-ink"], T.well, "right"); }
    g.font = `400 12px ${mono}`;
    for (let k = 1; k < WIN_S * 2; k++) chip(g, `${(k / 2).toFixed(1)} s`, (k / (WIN_S * 2)) * w + 3, h - 8, T["well-muted"], T.well);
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
    this.t = tokens(WELL);
    this.geom = null; this.rings = []; this.last = null; this.gridCache = null;
  }
  laneGeom(h) { const pad = 8, laneH = Math.floor((h - pad * 2) / 2); return { pad, laneH }; }

  /** lanes: [{name, bytes, ours, alpha}] (two per role during a gate crossfade). s: {cursor, validStart, motion, now} and the linked
   *  highlights: hot ("pl" | "bl": the other lane recedes), gateHot (gate-closed stretches in teal), fireMatch(bytes, i) (triggers in a
   *  hovered rose wedge stay bright, the rest recede), hotFire {ours, i} (the hovered trigger is boxed). */
  draw(lanes, s) {
    const { g, w, h, dpr } = setupCanvas(this.canvas);
    const T = this.t, fs = this.fs;
    g.clearRect(0, 0, w, h);
    const { pad, laneH } = this.laneGeom(h);
    if (!this.gridCache || this.gridCache.w !== w || this.gridCache.h !== h || this.gridCache.dpr !== dpr) {
      const c = document.createElement("canvas"); c.width = Math.round(w * dpr); c.height = Math.round(h * dpr);
      const gg = c.getContext("2d"); gg.scale(dpr, dpr);
      graticule(gg, w, h, T, []);
      gg.strokeStyle = T["well-grid-2"]; gg.beginPath(); gg.moveTo(0, pad + laneH + 0.5); gg.lineTo(w, pad + laneH + 0.5); gg.stroke();
      this.gridCache = { c, w, h, dpr };
    }
    g.drawImage(this.gridCache.c, 0, 0, w, h);
    const { win, segs } = sweepSegments(s.cursor, fs);
    const spp = win / w, cur = Math.floor(s.cursor);
    const shown = lanes.filter((l) => l.alpha === undefined || l.alpha >= 0.5);
    this.geom = { w, h, pad, laneH, win, segs, lanes: [shown.find((l) => l.ours), shown.find((l) => !l.ours)] };
    const laneY = (ours) => pad + (ours ? 0 : laneH);

    for (const ln of lanes) {
      const y0 = laneY(ln.ours), col = ln.ours ? T["vermilion-well"] : T["cobalt-well"];
      g.save(); g.globalAlpha = (ln.alpha ?? 1) * (s.hot && (s.hot === "pl") !== ln.ours ? 0.3 : 1);
      g.strokeStyle = col; g.fillStyle = col;
      segs.forEach((seg, si) => {
        const dim = si < segs.length - 1 ? 0.7 : 1;
        const b = Math.min(seg.b, cur + 1);
        const c0 = Math.floor((seg.a - seg.base) / spp), c1 = Math.ceil((b - seg.base) / spp);
        let run = -1;
        const flush = (cEnd) => {
          if (run < 0) return;
          g.save(); g.globalAlpha *= 0.95 * dim; g.fillStyle = s.gateHot ? T["teal-well"] : T["well-muted"];
          g.fillRect(run, y0 + laneH - (s.gateHot ? 11 : 10), Math.max(1, cEnd - run - 1), s.gateHot ? 5 : 3);
          g.restore(); run = -1;
        };
        for (let c = c0; c < c1; c++) {
          const i0 = Math.max(seg.a, Math.ceil(seg.base + c * spp)), i1 = Math.min(b, Math.ceil(seg.base + (c + 1) * spp));
          let fire = false, fi = -1, closed = 0, valid = 0;
          for (let i = i0; i < i1; i++) {
            if (i < s.validStart) continue;
            const v = ln.bytes[i];
            valid++;
            if (v & FIRE) { fire = true; fi = i; break; }
            if (v & ABS_GATE) closed++;
          }
          if (fire) {
            flush(c);
            const m = s.fireMatch ? s.fireMatch(ln.bytes, fi) : null;
            g.save(); g.globalAlpha *= dim * (m === false ? 0.2 : 1);
            if (ln.ours) g.fillRect(c - 0.5, y0 + 6, 2.5, laneH - 18);
            else { g.setLineDash([4, 3]); g.lineWidth = 2; g.beginPath(); g.moveTo(c + 0.5, y0 + 6); g.lineTo(c + 0.5, y0 + laneH - 12); g.stroke(); }
            if (m === true) { g.fillStyle = T["well-ink"]; g.fillRect(c - 2, y0 + 1, 5, 3); }   // in the hovered wedge
            g.restore();
          } else if (valid && closed * 2 >= valid) { if (run < 0) run = c; }
          else flush(c);
        }
        flush(c1);
      });
      g.restore();
    }

    g.save(); g.font = `600 12px ${T["font-sans"]}`;
    const chipEnd = (txt) => 10 + g.measureText(txt).width + 12;   // chip(): text plus its padding, from x = 10
    g.restore();
    // pulse rings: fires that crossed the playhead since the last frame (never on a seek or under reduced motion)
    const now = s.now;
    if (this.last !== null && s.motion && cur > this.last && cur - this.last < fs / 2) {
      const seg = segs[segs.length - 1];
      for (const ln of this.geom.lanes) {
        if (!ln) continue;
        for (let i = this.last + 1; i <= cur; i++) {
          if (i >= s.validStart && ln.bytes[i] & FIRE) {
            const x = ((i - seg.base) / win) * w;
            if (x < chipEnd(ln.ours ? "PHASELOCK" : ln.name) + 18) continue;   // the ring would circle the lane chip
            this.rings.push({ x, i, base: seg.base, y: laneY(ln.ours) + (laneH - 12) / 2 + 3, ours: ln.ours, t0: now });
          }
        }
      }
    }
    this.last = cur;
    // a ring lives 720 ms of wall time but never outlasts its fire tick: once the sweep wraps past it (8×), it goes
    const sweepBase = segs[segs.length - 1].base;
    this.rings = this.rings.filter((r) => now - r.t0 < PULSE_MS && r.base === sweepBase && r.i <= cur);
    for (const r of this.rings) {
      const p = easeOut((now - r.t0) / PULSE_MS);
      g.save(); g.globalAlpha = 0.85 * (1 - p); g.strokeStyle = r.ours ? T["vermilion-well"] : T["cobalt-well"]; g.lineWidth = 2 - p;
      g.beginPath(); g.arc(r.x, r.y, 4 + p * 13, 0, Math.PI * 2); g.stroke(); g.restore();
    }

    // the hovered trigger, boxed (its rose wedge is lit at the same time)
    if (s.hotFire) {
      const seg = segs.find((sg) => s.hotFire.i >= sg.a && s.hotFire.i < sg.b);
      if (seg) {
        const x = ((s.hotFire.i - seg.base) / win) * w, y0 = laneY(s.hotFire.ours);
        g.save(); g.strokeStyle = T["well-ink"]; g.lineWidth = 1.5; g.strokeRect(Math.round(x) - 4.5, y0 + 2.5, 9, laneH - 12); g.restore();
      }
    }
    // playhead and lane labels
    const xc = ((cur - segs[segs.length - 1].base) / win) * w;
    g.fillStyle = T["well-ink"]; g.globalAlpha = 0.9; g.fillRect(Math.round(xc) - 0.75, 0, 1.5, h); g.globalAlpha = 1;
    g.font = `600 12px ${T["font-sans"]}`;
    const base = lanes.find((l) => !l.ours && (l.alpha === undefined || l.alpha >= 0.5)) || lanes.find((l) => !l.ours);
    chip(g, "PHASELOCK", 10, pad + 18, T["vermilion-text"], T.well);
    if (base) chip(g, base.name, 10, pad + laneH + 18, T["cobalt-well"], T.well);
  }
  resetPulses() { this.rings = []; this.last = null; }
  /** Sample index and lane under canvas x/y, or null. */
  hit(x, y, cursor) {
    const G = this.geom; if (!G) return null;
    const li = y < G.pad + G.laneH ? 0 : 1, spp = G.win / G.w, cur = Math.floor(cursor);
    const lane = G.lanes[li]; if (!lane) return null;
    for (const seg of G.segs) {
      const i = Math.floor(seg.base + x * spp);
      if (i >= seg.a && i < Math.min(seg.b, cur + 1)) {
        let best = i;
        for (let j = Math.max(seg.a, i - Math.ceil(spp * 2)); j < Math.min(i + Math.ceil(spp * 3), seg.b, cur + 1); j++) if (lane.bytes[j] & FIRE) { best = j; break; }
        return { lane: li, i: best, byte: lane.bytes[best] };
      }
    }
    return null;
  }
}

/** Live polar rose on canvas. Counts morph toward their target (so a latency, gate or baseline change re-forms the rose instead of
 *  jumping); a bin that just received a PHASELOCK trigger flashes. Radius = sqrt(count) so area is proportional to count;
 *  0 deg (the trough) at 12 o'clock, clockwise; 10-degree bins. */
export class Rose {
  constructor(canvas) {
    this.canvas = canvas; this.t = tokens(WELL);
    this.disp = { pl: new Float64Array(BINS), bl: new Float64Array(BINS) };
    this.target = { pl: new Int32Array(BINS), bl: new Int32Array(BINS) };
    this.flash = new Float64Array(BINS); this.maxDisp = 1; this.last = 0; this.stats = null;
    this.geo = null; this.hot = null; this.hotKey = null; this.hotLane = null;   // linked highlights, set by the page
  }
  /** Displayed wedge of a 10-degree bin (at projector size the rose draws 30-degree wedges), of an error in degrees, of a canvas point. */
  wedgeOfBin(b) { return this.small ? Math.floor(((b + 1) % BINS) / 3) % 12 : b; }
  wedgeOf(deg) { return this.wedgeOfBin(binOf(deg)); }
  wedgeAt(x, y) {
    const G = this.geo; if (!G) return null;
    const dx = x - G.cx, dy = y - G.cy, r = Math.hypot(dx, dy);
    return r < 4 || r > G.R + 9 ? null : this.wedgeOf((Math.atan2(dx, -dy) * 180) / Math.PI);
  }
  /** [from, to] in degrees from the trough (negative = before) of a displayed wedge. */
  wedgeSpan(k) { const nb = this.small ? BINS / 3 : BINS, span = 360 / nb, c = (k - nb / 2) * span; return [c - span / 2, c + span / 2]; }
  setTarget(pl, bl, stats, now, fresh) {
    if (!fresh) for (let b = 0; b < BINS; b++) if (pl[b] > this.target.pl[b]) this.flash[b] = now;
    this.target.pl.set(pl); this.target.bl.set(bl); this.stats = stats;
  }
  draw(now, motion) {
    const { g, w, h } = setupCanvas(this.canvas);
    const T = this.t, dt = this.last ? Math.min(100, now - this.last) : 16; this.last = now;
    const k = motion ? 1 - Math.exp(-dt / 110) : 1;
    let tmax = 1;
    for (const key of ["pl", "bl"]) for (let b = 0; b < BINS; b++) {
      this.disp[key][b] += (this.target[key][b] - this.disp[key][b]) * k;
      tmax = Math.max(tmax, this.target[key][b]);
    }
    this.maxDisp += (tmax - this.maxDisp) * k;
    const Rw = Math.min(w, h) / 2 - 1, R = Math.max(8, Rw - 9), cx = w / 2, cy = h / 2;
    this.geo = { cx, cy, R };
    g.clearRect(0, 0, w, h);
    if (Rw < 20) return;
    g.save(); g.translate(cx, cy);
    // the dial face on the screen: one flat disc, a hairline rim, no shading
    g.fillStyle = T["well-2"]; g.beginPath(); g.arc(0, 0, Rw, 0, Math.PI * 2); g.fill();
    g.strokeStyle = T["well-grid-2"]; g.lineWidth = 1; g.beginPath(); g.arc(0, 0, Rw - 0.5, 0, Math.PI * 2); g.stroke();
    // calibration: rings at 25/50/75/100% of the max count (area scale), crosshair, 10-degree ticks, 30-degree majors
    const small = R < 70; this.small = small;   // projector size: fewer rings and ticks, a denser PHASELOCK fill, a lighter baseline outline
    g.strokeStyle = T["well-grid-2"]; g.lineWidth = 1;
    for (const f of small ? [0.5, 1] : [0.25, 0.5, 0.75, 1]) { g.beginPath(); g.arc(0, 0, R * Math.sqrt(f), 0, Math.PI * 2); g.stroke(); }
    g.beginPath(); g.moveTo(0, -R - 6); g.lineTo(0, R + 6); g.moveTo(-R - 6, 0); g.lineTo(R + 6, 0); g.stroke();
    for (let d = 0; d < 360; d += small ? 30 : 10) {
      const a = (d * Math.PI) / 180, l = d % 30 === 0 ? 6 : 3;
      g.beginPath(); g.moveTo((R + 2) * Math.sin(a), -(R + 2) * Math.cos(a)); g.lineTo((R + 2 + l) * Math.sin(a), -(R + 2 + l) * Math.cos(a)); g.stroke();
    }
    const wedge = (b, r) => {
      const a0 = ((b - 18) * 10 - 5) * Math.PI / 180, a1 = a0 + (10 * Math.PI) / 180;
      g.beginPath(); g.moveTo(0, 0); g.arc(0, 0, r, a0 - Math.PI / 2, a1 - Math.PI / 2); g.closePath();
    };
    // projector size: aggregate to 30-degree bins so the shape reads from the room (area still proportional to count)
    const step = small ? 3 : 1, nb = BINS / step;
    const agg = (arr) => { const o = new Float64Array(nb); for (let b = 0; b < BINS; b++) o[Math.floor(((b + 1) % BINS) / step) % nb] += arr[b]; return o; };
    const pl = small ? agg(this.disp.pl) : this.disp.pl, bl = small ? agg(this.disp.bl) : this.disp.bl;
    const max = Math.max(1, small ? Math.max(...pl, ...bl) : this.maxDisp);
    const fa = new Float64Array(nb);   // newest landing time per displayed bin
    for (let b = 0; b < BINS; b++) { const i = small ? Math.floor(((b + 1) % BINS) / step) % nb : b; fa[i] = Math.max(fa[i], this.flash[b]); }
    const wedgeN = (i, r) => {   // bin i of nb, centred on (i - nb/2) * (360/nb) degrees from the trough
      const span = 360 / nb, c0 = (i - nb / 2) * span, a0 = ((c0 - span / 2) * Math.PI) / 180, a1 = ((c0 + span / 2) * Math.PI) / 180;
      g.beginPath(); g.moveTo(0, 0); g.arc(0, 0, r, a0 - Math.PI / 2, a1 - Math.PI / 2); g.closePath();
    };
    for (let i = 0; i < nb; i++) {
      const c = pl[i]; if (c <= 0.01) continue;
      const r = R * Math.sqrt(Math.min(1, c / max));
      wedgeN(i, r);
      g.fillStyle = T["vermilion-well"]; g.globalAlpha = (small ? 0.75 : 0.5) * (this.hotLane === "bl" ? 0.3 : 1); g.fill();
      const fl = motion && fa[i] ? Math.max(0, 1 - (now - fa[i]) / 700) : 0;
      if (fl > 0) { g.fillStyle = T["vermilion-text"]; g.globalAlpha = 0.35 * fl; g.fill(); }   // a landing deepens its wedge
      g.globalAlpha = 0.9 * (this.hotLane === "bl" ? 0.3 : 1); g.strokeStyle = fl > 0 ? T["well-ink"] : T["vermilion-well"]; g.lineWidth = 1 + fl * 1.5; g.stroke();
    }
    g.globalAlpha = 1;
    if (small) {   // trough caret at 12 o'clock
      g.fillStyle = T["well-ink"]; g.beginPath(); g.moveTo(0, -R - 1); g.lineTo(-4, -R - 8); g.lineTo(4, -R - 8); g.closePath(); g.fill();
    }
    // landing sparks: a bright dot on the rim at the bin that just received a PHASELOCK trigger
    // (at projector size the spark sits on the 30° bin the rose draws, one per bin)
    const sparks = new Map();
    if (motion) for (let b = 0; b < BINS; b++) {
      const fl = this.flash[b] ? 1 - (now - this.flash[b]) / 700 : 0;
      if (fl <= 0) continue;
      const deg = small ? (Math.floor(((b + 1) % BINS) / 3) % 12 - 6) * 30 : (b - 18) * 10;
      sparks.set(deg, Math.max(sparks.get(deg) || 0, fl));
    }
    for (const [deg, fl] of sparks) {
      const a = deg * Math.PI / 180, rr = R + 2, x = rr * Math.sin(a), y = -rr * Math.cos(a);
      g.globalAlpha = fl; g.fillStyle = T["vermilion-well"];
      g.beginPath(); g.arc(x, y, 2 + 3 * fl, 0, Math.PI * 2); g.fill();
      g.globalAlpha = 0.7 * fl; g.strokeStyle = T["vermilion-well"]; g.lineWidth = 1.25;   // a ripple spreads from the spark
      g.beginPath(); g.arc(x, y, 3 + 14 * easeOut(1 - fl), 0, Math.PI * 2); g.stroke();
    }
    if (motion) {   // and the newest landing sends one faint shockwave out from the hub
      let newest = 0; for (let b = 0; b < BINS; b++) newest = Math.max(newest, this.flash[b]);
      const p = newest ? (now - newest) / 700 : 1;
      if (p >= 0 && p < 1) {
        g.globalAlpha = 0.4 * (1 - p); g.strokeStyle = T["vermilion-well"]; g.lineWidth = 1.5;
        g.beginPath(); g.arc(0, 0, Math.min(R + 6, R * (0.1 + 0.95 * easeOut(p))), 0, Math.PI * 2); g.stroke();
      }
    }
    g.globalAlpha = 1;
    // baseline as a dashed outline (at projector size, its median tick alone carries it)
    if (!small) {
    g.beginPath();
    for (let b = 0; b < BINS; b++) {
      const r = R * Math.sqrt(Math.min(1, Math.max(0, this.disp.bl[b]) / max));
      for (const off of [-5, 5]) {
        const a = ((b - 18) * 10 + off) * Math.PI / 180, x = r * Math.sin(a), y = -r * Math.cos(a);
        if (b === 0 && off === -5) g.moveTo(x, y); else g.lineTo(x, y);
      }
    }
    g.closePath(); g.strokeStyle = T["cobalt-well"]; g.lineWidth = 1.5; g.setLineDash([4, 3]); g.globalAlpha = this.hotLane === "pl" ? 0.3 : 1; g.stroke(); g.setLineDash([]); g.globalAlpha = 1;
    }
    // linked highlight: the hovered wedge (or the wedge of the hovered raster trigger), and that trigger's exact phase on the rim
    const hk = this.hotKey ?? (this.hot ? this.wedgeOf(this.hot.deg) : null);
    if (hk !== null) {
      wedgeN(hk, R); g.fillStyle = T["well-ink"]; g.globalAlpha = 0.1; g.fill();
      g.globalAlpha = 1; g.strokeStyle = T["well-ink"]; g.lineWidth = 1.5; g.stroke();
    }
    if (this.hot) {
      const a = (this.hot.deg * Math.PI) / 180, r0 = R + 1, r1 = R + 8, da = 4 / r1;
      g.fillStyle = this.hot.ours ? T["vermilion-well"] : T["cobalt-well"];
      g.beginPath(); g.moveTo(r0 * Math.sin(a), -r0 * Math.cos(a)); g.lineTo(r1 * Math.sin(a - da), -r1 * Math.cos(a - da)); g.lineTo(r1 * Math.sin(a + da), -r1 * Math.cos(a + da)); g.closePath(); g.fill();
    }
    // circular-median ticks
    const tick = (st, col, dash) => {
      if (!st || st.median === null) return;
      const a = (st.median * Math.PI) / 180;
      g.strokeStyle = col; g.lineWidth = 2; g.setLineDash(dash);
      g.beginPath(); g.moveTo(R * 0.5 * Math.sin(a), -R * 0.5 * Math.cos(a)); g.lineTo((R + 1) * Math.sin(a), -(R + 1) * Math.cos(a)); g.stroke(); g.setLineDash([]);
    };
    if (this.stats) { tick(this.stats.bl, T["cobalt-well"], [4, 3]); tick(this.stats.pl, T["well-ink"], []); }
    g.restore();
  }
}
