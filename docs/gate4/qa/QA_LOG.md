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
