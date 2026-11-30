# Demo choreography — 60-second Demo Day run (Gate 5)

**Status:** Gate 5, revised after the final jury (fix pass), 2026-11-30.
**Framing (founder decision, VC juror's recommendation):** a pre-registered **test bench** for causal alpha-trough triggers, built by the PHASELOCK authors, whose own method lost on it. It is **not** presented as a better estimator.
**Screen:** the Gate 4 workbench (`web/`), `LOSS`/`LOSS` branch. Every number below is read from `web/data/benchmark.json` (`derived`, `leaderboard`, `hypotheses`), which is exported from `benchmarks/results/20261129T193734Z_bf4a88f_80db4f10_test_confirm/`; corrected bounds from `benchmarks/results/20261130T020530Z_edd623b_80db4f10_stats_recompute/` and `benchmarks/results/20261130T080826Z_09b3d91_80db4f10_pairwise_recompute/`.

---

## 1. Setup (T − 30 min)

1. Laptop on mains power. Wi-Fi off: fonts, WASM and data are committed and fetched by relative path.
2. **No rebuild on show day.** Serve the committed files: `cd web && python3 -m http.server 8000`. (`make web-serve` runs `make web`, which re-runs emcc and rewrites `web/wasm/` and `build.json`.)
3. Open `http://localhost:8000/?autoplay=1` in Chrome, zoom 100%, full screen (⌃⌘F). Check that the WASM hash in the header equals `wasm_sha256` in the committed `web/data/build.json`.
4. Header check: `REPLAYED · OPEN-LOOP EEG`, `OSF 4r79m (erratum 1 submitted 2026-11-30, pending OSF approval)`, run ID, kernel hashes. Latency **10 ms**, gate **SHARED**, baseline **c-ecHT**.
5. On the projector (1280 × 720) the main area scrolls. Rehearse the two key presses in §2 (`4`, then `2`) at that resolution. Checked with Playwright at 1280 × 720: after `4` the gating panel is fully in view; after `2` the leaderboard and both H1 lines are fully in view, but the results-path footer is cut off, so the last step points at the header, which carries the same OSF ID, erratum status and run ID (`docs/gate4/qa/gate5_1280x720_after2.png`).
6. Physical-device fps QA was waived (W4-3). Rehearse once on the real laptop and projector, and **record that rehearsal** as the fallback video (§4).

## 2. The 60 seconds (126 spoken words; time it in rehearsal)

| t (s) | Presenter does | On screen | Spoken (verbatim) |
|---|---|---|---|
| 0–10 | Nothing; autoplay running | Scope, raster | "This is recorded EEG, replayed. Our kernel runs live in the browser; the comparison lane is precomputed from the same recording. No brain in the loop." |
| 10–24 | Point at the leaderboard | Seven rows; PHASELOCK row 5 | "We registered a test of seven trigger methods in advance and ran it once, on 40 people. Ours came fifth. It was better than calibrated ecHT on only 1 of the 40." |
| 24–38 | Press `4` (gating panel scrolls into view) | Matched-yield brackets | "On our kernel's lane, at the same trigger rate, a plain amplitude gate is 8 degrees better than firing at random." |
| 38–50 | Press `2` (leaderboard back in view), then `[` (0 ms), `]` `]` (20 ms), `[` (10 ms) | Leaderboard re-ranks; latency line | "Latency costs our implementations of six published methods 4 to 7 degrees between 0 and 20 milliseconds." |
| 50–60 | Point at the H1a/H1b lines, then the header | `LOSS` / `LOSS`; header: OSF ID with erratum status, run ID, kernel hashes | "So here's the offer: send us a recording or your method, and we'll build a scoring run for it next to these seven, with the code and the logs open." |

**Numbers used (`web/data/benchmark.json`):**
- Rank 5 of 7: `leaderboard.d10_s0`. "1 of the 40": `hypotheses.H1a.n_positive` = 1.
- "8 degrees": `derived.amp_gate_vs_random_deg` = 8.17 (matched yield ≈ 0.34, PHASELOCK lane only).
- "4 to 7 degrees": `derived.latency_cost_0_to_20ms_deg_min/max` = 3.98–6.73 (six baselines; trigger rates not matched; PHASELOCK excluded).
- The H1a size (Hodges–Lehmann 4.2°, mean difference 4.7°) and H1b are on screen and in §5, not spoken.

## 3. Words

**Never say:** "first", "beats", "state of the art", "calibrated abstention", "low-power", "MCU-ready", "real-time on a microcontroller", "leakage-locked", "the same way", "perfect gate", any cycle, power or price figure, or "sleep" (the data are awake, eyes-closed resting EEG).
**Say instead:** "replayed", "open-loop", "host timing", "registered in advance", "held-out", "fifth of seven", "oracle amplitude gate".
**If asked about hardware:** "Host timing only: on an M2 laptop, 0.54 µs median, 0.79 µs at the 99th percentile and 56 µs worst observed per sample, with the operating system in the way. That isn't a worst-case execution time, and we have no microcontroller or power measurement."

## 4. Failure recovery

Fallback files on the laptop's local disk:
- `docs/gate4/qa/polish_1280x720.png` and `docs/gate4/qa/polish_1440x900.png` (static screens, committed);
- the rehearsal recording from §1.6 (founder records it; not committed).

| Failure | Do this | Say |
|---|---|---|
| Scope stutters, or the scope note shows "Worker failed" | Press `d` (DATA view: full table). Continue from the leaderboard step. | "The live replay is optional; every number here comes from the results files." |
| Page won't load | Play the rehearsal recording; if that fails, open the 1280 × 720 screenshot in Preview, full screen. | "Same numbers, same files." |
| Someone asks to see another subject | Decline: one test subject (sub-36, the median-difference subject, chosen by rule) is exported. | "We used the held-out data once, plus this one logged replay export." |

## 5. Hard questions (answers trace to files)

- **"How much worse was yours?"** "Median paired difference 4.2 degrees against calibrated ecHT (Hodges–Lehmann; 95% interval 3.5 to 5.0 degrees worse); the difference in means is 4.7. Our own conformal gate also lost: 1.2 percentage points more wrong-half-cycle pulses than a plain amplitude gate, on the forehead proxy channel at a matched calibration trigger count (95% interval 0.4 to 2.1 points worse)." (`hypotheses_corrected.json`)
- **"Is the ranking solid?"** "Not at the top: ranks 1 and 2 are statistically indistinguishable, and so are ranks 4 and 5. Ours is tied with phastimate-AR. Only our-kernel-versus-calibrated-ecHT was a registered test." (`20261130T080826Z_09b3d91_80db4f10_pairwise_recompute/`)
- **"So why should anyone use your kernel?"** "Not for accuracy: it came fifth. Its output is bit-exact across C, Python and WebAssembly, which makes it a reference implementation for the bench. The bench is the product."
- **"Did you look at the test data before you froze?"** "Every read through our data API is logged. The 480 held-out reads all come from commit bf4a88f, after the registration ID was committed; the only other test reads are 4 logged replay-export reads of this one subject. The log stays on our machine because it holds local paths, and its hash and counts are committed." (`docs/ACCESS_LOG_SNAPSHOT.json`)
- **"Was tuning fair?"** "Each method was tuned only on the 20 development subjects, on its own registered grid, and the grids differ: 1 to 24 points. ETP used its published settings. Every method went through the same gate and latency model." (SPEC §7.1)
- **"Your baselines are ports."** "c-ecHT is the authors' code at a pinned commit; ecHT is meegkit. Burg-AR is reimplemented from the paper text, and phastimate-AR, Fourier and ETP are Python ports we haven't validated against the MATLAB originals." (README)
- **"Is the gating effect real?"** "On our kernel's lane at matched trigger rate, yes: 8.2 degrees better than random, and an oracle amplitude gate would gain 6.0 more. Part of that may be because the ground-truth phase is more reliable when amplitude is high." (README)
- **"You amended your fidelity limits."** "Before filing, with the reason recorded. Part of that reason was wrong; we've submitted an erratum to OSF, pending approval." (`docs/OSF_ERRATUM_1.md`)
- **"One dataset?"** "Yes. A second dataset, MPI-LEMON, is a pre-declared addendum, not yet run. Both datasets are public, so neither is hidden from an outside method's authors."
