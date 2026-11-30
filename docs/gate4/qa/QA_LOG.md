# Gate 4 QA log (orchestrator, Playwright MCP, headless Chromium on the MacBook Air M2, 2026-11-30)

Served with `python3 -m http.server` from `web/`, URL `/?autoplay=1`. Every number below comes from `window.__plStats` or a page-side rAF timer.

| DESIGN §8 item | Result |
|---|---|
| 1. Screenshots 1440×900 and 1280×720, zero console errors | `orch_1440x900.png`, `orch_1280x720.png`; consoleErrors 0. At 1280×720 the page fits with no scroll (scrollHeight 720). |
| 2. ≥ 60 fps for the run | 1440×900: page-side rAF over 20 s gave 1200 frames, 60.0 fps, p99 frame 17.7 ms, max 17.8 ms, 0 frames over 20 ms. The first load had 7 long frames (max 733 ms, during start-up); after reload, 0 long frames. 8× was measured by the builder only (60 fps over 25 s). Not yet re-measured by the orchestrator. |
| 3. Headline counter jitter pixel-diff | **Not done.** Tabular figures are set; the pixel-diff test is not implemented. |
| 4. Contrast | Tokens unchanged from DESIGN v0.2 (measured in Gate 2). **No computed contrast audit of the rendered page; `impeccable audit` not run.** |
| 5. Keyboard | Space toggled play; `B` cycled the baseline (c-ecHT → ecHT); `D` opened the data table; an aria-live region is present. **Full script walk-through with a focus-ring audit not done.** |
| 6. REPLAYED badge and provenance | Present in both screenshots: OSF ID, benchmark run ID, git SHA, kernel WASM hash. |
| 7. Every `[data-metric]` has a `data-source` | metricsWithoutSource 0 (371 elements); also a Node test. |
| 8. `prefers-reduced-motion` | reducedMotion true after emulation; 0 errors. |
| 10. Leaderboard and H1 lines equal the results files | Node test (24/24 pass) and checked by eye against `always_reported.json`. |
| 11. Banned words | None in the rendered DOM text; the Node scan of shipped files passes. |

**Defects found and fixed by the orchestrator:**
- The 10 s scope sweep drew about 100 alpha cycles as a solid band. Changed to a 2 s sweep (DESIGN v0.3 §5 updated).
- Axis and scale labels overlapped the traces; they now sit on a backing box.
- `build.json` showed a stale git SHA; regenerated.

**Known deviations (builder report):**
- Columns are 7/5, not 8/4.
- Latency has 3 stops (0, 10, 20 ms), the ones with precomputed baselines.
- σ = 1 ms shows `—`.
- The own gate is not replayed.
- The scope's PL trace is reconstructed from the kernel's amplitude and phase.
- Fonts: IBM Plex is not installed locally, so the fallback stack renders.

## Post-sign-off QA (founder decisions W4-3…W4-5, 2026-11-30)

Run with the Playwright MCP browser (headless Chromium-based, local server `127.0.0.1:8765`, 1440 × 900). Not the physical MacBook Air.

**W4-3 (§8.2 physical-device 60 s at 1× and 8×): WAIVED by the founder.** The only fps evidence remains headless (60 fps cap).

**W4-5 fonts: bundled.** IBM Plex Sans 1.3.6 and Mono 2.5.0, weights 400/500/600, woff2, taken from the Homebrew cask archives (`brew fetch --cask`, no install; archive SHA-256 sans `a52bd405…`, mono `6d23f012…`) into `web/fonts/` with `OFL.txt` (SIL OFL 1.1). `document.fonts` reports all six faces `loaded`, all six served from `/fonts/`; no remote font request. The canvas waits for `document.fonts.ready`. Test: `tests/web/fonts.test.mjs`. Screenshot: `plex_1440x900.png`.

**§8.3 headline-counter pixel diff: PASS (after one fix).**
- Headline rank (`#hl-rank`): 100 latency changes cycling 0/10/20 ms (rank 6/5/5). Rank box x and width constant (959.68, 28.80 px); the "of 7" region screenshot is byte-identical across all 100 updates (1 distinct PNG).
- Live time counter (`#t-now`): within one digit count, no movement. **Defect:** crossing 10.000 s added a digit and moved the "t" label left by one character (number x 664.70 → 657.49). **Fix:** `#t-now` min-width 7ch, right-aligned (replay ≤ 300.000 s). Re-run over 0.07 → 11.69 s, crossing 10 s: label x constant (635.89), number width constant (50.40 px).

**§8.5 keyboard-only walk-through: PASS.**
- Tab order (21 stops): skip link → scope panel → RESTART → raster panel → BASELINE → raster canvas → scrubber (labelled by `<label for>`) → leaderboard → 0/10/20 ms → rose panel → gating panel → D_act slider → jitter −/+ → GATE → PLAY → speed → DATA → help. Every stop: 2 px solid outline (rgb 221,227,233) and in view.
- Shortcuts: Space play/pause; ←/→ ±1 s when paused; `[`/`]` latency 10→0→10→20→10 (rank 5→6→5→5→5); `g` gate SHARED↔OFF; `b` baseline c-ecHT→ecHT; `d` opens the data view (focus moves into it), Esc closes it (focus returns to DATA); `?` opens help (focus on CLOSE, ring visible), Esc closes it (focus returns); `1`–`4` focus the four panels with a visible ring; `r` restarts (t = 0.000). Console errors: 0.

**§8.9 `/impeccable critique` (impeccable 4.11.1, dual-agent: A design review, B detector; both read-only).**
- Nielsen total **25 / 40 (Acceptable)**: status 3, real-world match 2, control 3, consistency 2, error prevention 3, recognition 2, efficiency 4, minimalism 2, error recovery 2, help 2. Design-specificity verdict: specific, not templated.
- Detector: CLI 1 advisory finding (`em-dash-overuse`, a false positive: the hits are `&mdash;` "no data" placeholders in number cells, not prose); URL scans at 1440 × 900 and 1280 × 720: 0 findings; console 0 errors; smallest text contrast 5.44–14.04:1 (all ≥ AA).
- Priority issues: **P0** the provenance footer was painted over by the bottom row at heights ≈ 761–900 px (measured: the notes panel ended at y = 610 and the bottom row started at y = 586 even at 1440 × 900); **P1** `text-transform: uppercase` turned σ into Σ ("Σ ACT") and c-ecHT into "C-ECHT"; **P1** projector legibility, with the gating panel below the fold at 1280 × 720 and "random 40.0" clipped; **P2** live rose values sat beside the held-out row with no explanation; **P2** blank idle canvases, scope trace clipping and label overdraw, and heavy abstain bars in the raster.

**§8.9 `/impeccable polish`: fixed.**
- P0: `#main` row 1 is `minmax(auto, 1fr)` and `.col-right` keeps its content height, so the footer is never overlapped; shorter windows scroll. Main bottom padding and row gap 8 → 4 px, so 1440 × 900 still fits one screen with 0 px overflow. Re-measured: no overlap at 1440 × 900, 1470 × 835, 1440 × 800 and 1280 × 720 (`polish_*.png`).
- P1 case: σ, the baseline name and the DATA-table method headers keep their case (`.sym`, `.ctl b`, `th.mname`).
- P1 clipping: gating bracket labels are anchored by their estimated width, not a fixed 80 px; "random 40.0" now fits at 1280 × 720.
- P2 rose: rows renamed "live n so far", "live |err|", "held-out |err|", "held-out n"; note "Held-out: whole S3 session, 10 ms, shared gate." (One line. The tested statement that the PL live values reach the held-out row at the session end stays in `tests/web/rose_row.test.mjs` and the Gate 4 audit, not on screen.)
- After polish: web tests 42/42, detector unchanged (same advisory false positive), console 0 errors.

**Deferred, not fixed (founder may waive or schedule):** projector re-layout (gating panel beside the leaderboard), idle-state "paused" frame, scope PL clipping and label overdraw, raster abstain rendering, help dialog covering metrics and encodings, the DATA paired-strip box overlay, the σ stepper offering only {0, 3}, and a visible response for `Shift+G`. None changes a number.
