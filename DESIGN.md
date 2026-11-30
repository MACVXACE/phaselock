# PHASELOCK Workbench — DESIGN v0.3 (Gate 4; v0.3 = benchmark-first after the pre-registered LOSS, founder decision W-5 2026-11-30, §9)

**What it is.** The workbench is a single-screen precision instrument for an **open, pre-registered benchmark of seven causal alpha-phase triggering methods**. It replays real recorded EEG through the compiled WASM kernel (PHASELOCK, the only compiled method) beside precomputed baseline lanes, and shows, honestly, where each method fires. PHASELOCK ranked **5 of 7** on the held-out test (OSF osf.io/4r79m); the UI says so first.

**Sources for this design:**
- `cxo-design-director` report: information architecture, demo script, chart and interaction rules.
- `ui-ux-pro-max` v2.15.0 database queries (typography, chart, and a dense design-system preset).
- Orchestrator contrast computations (WCAG 2.x relative-luminance formula, script in the Gate 2 audit).

**What was rejected from `ui-ux-pro-max`.** Its `--design-system` preset returned a landing-page pattern ("Minimal Single Column, large CTA"), an orange primary colour (`#EA580C`) and scroll-reveal GSAP motion. None of these fit a dense real-time instrument, so none are used. From that tool we kept only:
- its typography data (the "Dashboard Data" mono + sans pairing class);
- its chart rules (Canvas for streaming traces, line style in addition to colour, a pause control, a data-table fallback).

---

## 1. Principles (zero-slop rules)

1. **The leaderboard is the headline.** All seven methods, ranked by held-out mean circular trigger-phase error in the primary cell, each with its **realised** yield and wrong-half-cycle rate (yield is reported, not matched — SPEC §7.3). PHASELOCK is one row, at its measured rank, never highlighted above its rank. Directly under it: the pre-registered H1a and H1b results, **with the sign stated in words** ("PHASELOCK 4.2° worse than c-ecHT [3.5, 5.0]"), never a bare signed number that could read as an improvement.
2. **Provenance is always on screen.** There are two data classes, and they are never blurred:
   - `BENCHMARK · held-out · N subjects` feeds the leaderboard, the H1a/H1b lines and the gating-effect panel. It is read from `benchmarks/results/<run_id>/` at build time, never typed.
   - `LIVE REPLAY · subject S · session` feeds the scope, raster and rose. It is computed live by WASM.

   A single-subject replay is never presented as the headline.
3. **No fake values.**
   - Any numeric field with no data shows `—`.
   - No mock generators exist in the shipped path.
   - All timing is labelled `HOST`.
   - There is no MCU, cycle or power number anywhere in the UI (SPEC §0).
4. **The only motion is the data.**
   - No decorative animation, no gradients, no glow, no phosphor persistence, no emoji, no drop shadows.
   - `prefers-reduced-motion` stops the sweep. The scope then redraws in 1 s pages.
5. **Colour never carries meaning alone.** Ours vs baseline is also encoded by line style, by a direct label at the line end, and by fill vs outline.
6. **The losing outcome is designed in.** The headline template is chosen by build-time flags read from the results file (SPEC §9.2):
   - H1a: `WIN` / `SMALL_WIN` / `TIE` / `LOSS` / `INCONCLUSIVE`
   - H1b: the same five values

   The flags are never set by hand (§7). `[G2-VC-5]`
   **Banned wording (founder decision W-4):** "calibrated abstention", "first", "beats", "state of the art". The own conformal gate lost (H1b); it may appear only labelled with that result.
7. **The replay subject is chosen by rule, not by eye.** It is the test subject whose H1a paired difference is the median `[G2-R2-15]`.
8. **Baseline lanes are precomputed.** Baselines are Python, so their per-sample outputs are computed ahead of time for the replay subject at each latency step. The UI says so, in a "baseline precomputed" footer `[G2-R2-15]`.

---

## 2. Typography

| Role | Family | Size / line-height | Weight | Features |
|---|---|---|---|---|
| UI label | IBM Plex Sans | 12/16, uppercase, +0.04em | 500 | — |
| Body / help | IBM Plex Sans | 14/20 | 400 | — |
| Panel title | IBM Plex Sans | 13/16, uppercase, +0.06em | 600 | — |
| Data (all numerals, units, axes) | IBM Plex Mono | 14/20 | 400 | `font-variant-numeric: tabular-nums slashed-zero` |
| Headline numeral | IBM Plex Mono | 48/56 (laptop), 56/64 (projector) | 500 | `tabular-nums` |
| Axis ticks | IBM Plex Mono | 12/16 | 400 | `tabular-nums` |

**Why IBM Plex Sans + Mono.** This was the Design Director's first choice and matches the ui-ux-pro-max "mono for data, sans for labels" pairing class.
- One superfamily gives matched x-height and metrics, so a label and its value sit on the same baseline.
- The fonts read as engineered instrument type rather than a developer-tool look.
- Licence is SIL OFL, served from Google Fonts.

**Fallbacks:**
1. **Inter + JetBrains Mono.** Most legible at 14 px on a projector, but less distinctive.
2. **Fira Sans + Fira Code.** This is ui-ux-pro-max's result #1. Fira Code's programming ligatures must be disabled with `font-variant-ligatures: none`, because a `->` or `>=` ligature would misrender telemetry.

**Gate 4 checks:**
- The zero glyph is distinguishable from O, using the `zero` feature where supported. This must be confirmed in a playwright screenshot; the Plex Mono zero style is `[UNVERIFIED]`.
- Tabular figures don't jitter in a 60 Hz updating counter (pixel-diff test).

**Floor sizes:**
- Minimum on-screen text is 12 px on the laptop and 14 px on the projector.
- No body text below 14 px.

---

## 3. Colour tokens

Contrast is measured, not estimated, against `--surface #12161B` (with `--bg` / `--surface-raised` in parentheses). WCAG AA requires 4.5:1 for text and 3:1 for non-text graphics.

```css
:root {
  /* surfaces */
  --bg:               #0B0E12;
  --surface:          #12161B;   /* panels */
  --surface-raised:   #1A2028;   /* leaderboard, focused panel */
  --grid:             #2A323C;   /* 1.40:1 — decorative only; never the sole boundary of a control */
  --border:           #2A323C;   /* 1.40:1 — decorative separators only */
  --border-control:   #8B96A1;   /* 6.03:1 — boundaries of interactive controls (WCAG 1.4.11) */
  /* text */
  --text:             #DDE3E9;   /* 14.04:1 (14.96 / 12.67) */
  --text-muted:       #8B96A1;   /*  6.03:1 (6.42 / 5.44) */
  --text-faint:       #5E6873;   /*  3.20:1 — non-text only (tick marks); NOT allowed on surface-raised (2.89) */
  /* traces */
  --trace-ours:       #6FC3D4;   /*  9.02:1  solid 2px, label "PL" */
  --trace-baseline:   #B4BDC6;   /*  9.54:1  dashed 1.5px [6 4], label "cECHT" (or active baseline) */
  --trace-raw:        #6B7682;   /*  3.93:1  1px, raw input — deliberately recessive */
  --trace-forecast:   #6FC3D4;   /*  dotted 1.5px [2 3] ahead of cursor */
  /* state */
  --ok:               #7FC99A;   /*  9.27:1  coverage within tolerance */
  --warn:             #E0A33A;   /*  8.19:1  realised yield off target >5 pp, low alpha SNR */
  --fault:            #F07178;   /*  6.35:1  kernel saturation / clamp counters non-zero */
  /* spacing (4px base, dense) */
  --s1: 4px; --s2: 8px; --s3: 12px; --s4: 16px; --s6: 24px; --s8: 32px;
  --radius: 2px;  /* instruments have corners */
  --stroke-hair: 1px;
}
```

`--trace-ours` and `--trace-baseline` are deliberately close in luminance. That forces the encoding onto line style and labels rather than colour, which also suits colour-vision-deficient viewers.

---

## 4. Layout

Fixed 12-column grid with an 8 px baseline.

### 4.1 Laptop, 1440 × 900 (16 px gutters)

```
┌ HEADER 40px ─────────────────────────────────────────────────────────────────────┐
│ PHASELOCK BENCHMARK ▌REPLAYED OPEN-LOOP EEG▐  ds004148 · sub-xx · S3 · Oz        │
│ fs 500 Hz · kernel <sha> · OSF 4r79m · HOST timing                               │
├ LEFT 8/12 ─────────────────────────────────────────┬ RIGHT 4/12 ─────────────────┤
│ SCOPE ~380px  10 s sweep, raw / BP / forecast      │ LEADERBOARD ~240px (7 rows)  │
│                                                    │  # method  err°  yield  WH%  │
│                                                    │  H1a LOSS: PL 4.2° worse [CI]│
│                                                    │  H1b LOSS · BENCHMARK · 40   │
├────────────────────────────────────────────────────┤ PHASE ROSE ~220px sq        │
│ TRIGGER RASTER 2 × 56px  PL / selected baseline    │  (LIVE REPLAY · sub-xx)      │
├────────────────────────────────────────────────────┤ GATING EFFECT ~120px        │
│ SCRUB 24px                                         │  open vs shared, per method  │
├ BOTTOM BAR 64px ───────────────────────────────────┴─────────────────────────────┤
│ LATENCY BUDGET  [AA|DC|BP|HOLD|CMP(HOST)|ACT◀slider▶]  D_tot xx ms · gate SHARED │
│ · ▶ 1× · ? help                                                                  │
└──────────────────────────────────────────────────────────────────────────────────┘
```

### 4.2 Projector, 1280 × 720

- Same grid.
- The raster shrinks to 2 × 40 px.
- The per-subject paired-dot strip and the data table go behind the `D` key.
- Minimum text is 14 px and the headline is 56 px.
- No faint tokens are used for text.

**What the VP reads, in order:**
1. leaderboard (with H1a/H1b result lines)
2. gating effect
3. scope and rose

---

## 5. Components and chart specs

| Component | Rendering | Spec |
|---|---|---|
| **Scope** | Canvas 2D | **Time base:** fixed 2 s sweep (v0.3; 10 s drew ~100 alpha cycles as a solid band) with a 2-px erase bar, not a scroll, so the eye can judge phase against stable pixels. **Traces:** raw, then band-passed, then the dotted forecast ahead of the cursor. **Decimation:** per-pixel-column min/max. At 500 Hz × 10 s / ~950 px that is ~5 samples per column, ~2 k vertices per trace; Canvas 2D holds 60 fps without WebGL (to verify, §8). When samples per pixel drop below 1, raw samples are drawn as 2-px markers, never smoothed. **Grid:** 100 ms minor and 1 s major in `--grid`. **Scale:** a µV scale bar instead of a y-axis. |
| **Trigger raster** | Canvas 2D, scope time axis | **Marks:** FIRE is a 100%-height tick; ABSTAIN is a 40% hollow tick on the same lane; no data is blank. **Lanes:** one each for PL and baseline, labelled with text. **Hover / focus:** shows the reason bitmask (amplitude, score, frequency, refractory). |
| **Phase rose** | SVG, updated at ≤ 10 Hz | **Bins:** 10°. **Area ∝ count**, i.e. radius = √count. **Encoding:** PL as a solid fill at 35% opacity of `--trace-ours`, baseline as a 1.5 px dashed outline. **Overlays:** a circular-median tick and a circular-SD arc per method. Bias and SD are printed next to the rose. **Orientation:** 0° (target = trough π, re-zeroed) at 12 o'clock. **Caption:** "LIVE REPLAY · this subject only". |
| **Leaderboard** | DOM `<table>` | **Rows:** the 7 methods sorted by held-out mean circular absolute error (primary cell, GT2, shared mask), each with realised yield and wrong-half rate, from `always_reported.json` / `per_subject.csv`. **D_act selector** {0, 10, 20} ms re-sorts from the benchmark latency sweep; footnote: "PHASELOCK was tuned at 10 ms". **Under the table:** H1a and H1b lines in words with HL, 97.5% bounds and flag, and "PHASELOCK better on {k} of {N} subjects". **Footnotes:** "Burg-AR: reimplementation from paper text"; "c-ecHT: official code, commit 75cc65b"; "several baselines sit at tuning-grid edges: their rankings are lower bounds". **Footer:** results-file path, git SHA, OSF ID. **No data:** `—`. |
| **Gating effect** | SVG dot-pair | Per method: error with the gate all-open vs the shared amplitude gate (benchmark), joined by a line; random and oracle gate brackets for PHASELOCK as labelled dotted lines. Caption: "The shared amplitude gate is worth more than the choice among the top estimators." Only numbers present in the results file. |
| **Latency budget bar** | DOM + SVG | **Segments:** one per D_tot term (SPEC §4), each labelled with its ms value. Only ACT is user-set. **Slider behaviour:** snaps to whole sample periods and applies identically to all methods. A change re-runs the kernel from the nearest 1 s checkpoint, never interpolating. **Jitter σ_act:** its own stepper, {0, 1, 3} ms. |
| **Paired-dot strip** (`D`) | SVG | One dot per subject: ours vs baseline joined by a line, with a box overlay. No pie charts, no bare means. |
| **Data table** (`D`) | DOM `<table>` | Accessible fallback for every chart: per-subject values, keyboard navigable. |

**Replay engine.**
- The WASM kernel runs in a Web Worker and replays at wall-clock rate in 10 ms blocks.
- `pl_out_t` arrays reach the main thread as transferables at ~60 Hz, and drawing uses the latest cursor in `requestAnimationFrame`.
- Fast modes are labelled `4× REPLAY` / `8× REPLAY`.
- State checkpoints every 1 s make scrubbing deterministic.

---

## 6. Interaction and accessibility

**Keyboard:**

| Key | Action |
|---|---|
| `Space` | Play / pause |
| `←` / `→` | ±1 s (paused) |
| `,` / `.` | ±1 sample |
| `[` / `]` | Latency ± one sample period (2 ms at 500 Hz; `Shift` for ±10 ms). Steps snap to the precomputed baseline grid `[G2-HW-15]`. |
| `G` | Gate: SHARED / OFF, applied to every lane identically. (OWN only behind `Shift+G`, labelled "own gate — H1b LOSS".) |
| `B` | Cycle the baseline lane through the six baselines (default: c-ecHT, the H1a comparator) |
| `D` | Data table and strip |
| `1`–`4` | Focus a panel |
| `R` | Restart |
| `?` | Help overlay |

**Controls and focus:**
- Every control also has a visible ≥ 44 × 44 px target bordered with `--border-control`.
- The focus ring is 2 px `--text` with a 2 px offset and is never removed.

**Screen readers:**
- A polite `aria-live` region announces the headline value when it changes, at most once per 5 s.
- Each chart has an `aria-label` summary plus the table fallback.

**Contrast:** all text tokens are ≥ 4.5:1 on the surfaces where they are allowed (§3), and all meaning-bearing graphics are ≥ 3:1.

---

## 7. 60-second Demo Day script

All `{…}` values are read from the results file at build time. This is the `LOSS`/`LOSS` branch, the measured outcome.

| t (s) | On screen | Spoken | Lands |
|---|---|---|---|
| 0–8 | Scope sweeping, REPLAYED badge | "Real recorded EEG, replayed through a compiled fixed-point C kernel in the browser. Open-loop — no brain in the loop, and we say so on screen." | Credibility |
| 8–18 | Raster fills, both lanes | "Each method fires when it predicts the alpha trough. They all share one amplitude gate, so they all stay silent on the same low-alpha stretches." | Shared gate |
| 18–30 | Leaderboard | "We pre-registered seven methods on OSF, tuned each on 20 people and tested once on 40 others. The open-source calibrated ecHT and a Burg-AR reimplementation came out on top. Our kernel came fifth." | Rank 5 of 7 |
| 30–42 | Gating-effect panel | "The biggest lever wasn't the estimator. The amplitude gate cut every method's error by about {g}°; the top estimators differ by {e}°." | Gating > estimator |
| 42–52 | Latency selector 0 → 20 ms | "Latency costs every method: from 0 to 20 ms, about {l}° each." | Latency |
| 52–60 | Leaderboard + H1a/H1b lines, provenance footer | Final line (below). | Honest result |

**Final line (`LOSS`/`LOSS`):** "Our estimator trails calibrated ecHT by {d}° and a reimplemented Burg-AR, and our own conformal gate did not beat a plain amplitude gate. We pre-registered that outcome and published it. What we ship is the benchmark and a bit-exact fixed-point kernel."

**Other branches** stay flag-driven (never hand-set) and use the v0.2 lines (git `f0cb10f`) with "calibrated" removed from the H1b sentence.

Never use "first". No coverage claim appears anywhere unless shown beside the H1b result and the fired-trigger miscoverage distribution, worst subjects included `[G2-VC-10, G3-VC]`. The replay subject is still the test subject whose H1a paired difference is the median (§1.7).

---

## 8. Gate 4 QA checklist (playwright + impeccable)

1. Screenshots at 1440 × 900 and 1280 × 720, with zero console errors.
2. Sustained ≥ 60 fps for 60 s at 1× replay on a MacBook Air, measured with the Performance API and logged. Also report the 8× result.
3. A pixel-diff of the headline counter over 100 updates shows no horizontal jitter (tabular figures).
4. Contrast audit: `impeccable audit` plus a computed contrast check on rendered tokens.
5. Keyboard-only run-through of the full script; the focus ring stays visible at every step.
6. The REPLAYED badge and provenance footers are present in every screenshot.
7. No number renders without a source. A DOM test asserts that every `[data-metric]` element has a `data-source` attribute pointing at a results file.
8. `prefers-reduced-motion` stops the sweep.
9. `/impeccable critique` and `/impeccable polish` pass. Their findings are recorded in the Gate 4 audit.
10. The leaderboard order, every number and both H1 lines match `always_reported.json` / `hypotheses_corrected.json` (DOM test).
11. A DOM text scan finds none of the banned words of §1.6.

---

## 9. v0.3 changes (Gate 4, 2026-11-30)

The held-out run lost H1a and H1b (`docs/EXTERNAL_AUDIT_GATE_3.md`). Per the jury and founder decision W-5:
- The headline is a seven-method leaderboard. It replaces PHASELOCK-vs-c-ecHT only, "at matched yield", which contradicted SPEC §7.3.
- H1a/H1b signs are stated in words.
- The accuracy–coverage curve is replaced by a gating-effect panel; the coverage toggle is removed (W-4).
- The abstention beat is re-scripted as a shared gate, not a PHASELOCK virtue.
- The LOSS line names Burg-AR and the H1b loss.
