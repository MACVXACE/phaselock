# Demo choreography — 60-second Demo Day run (Gate 5)

**Status:** Gate 5 draft for jury and founder review, 2026-11-30.
**Framing (founder decision, VC juror's recommendation):** an independent, pre-registered **evaluation harness** for causal alpha-trough triggers, with a bit-exact fixed-point kernel as the reference implementation. It is **not** presented as a better estimator, because it is not one.
**Screen:** the Gate 4 workbench (`web/`), `LOSS`/`LOSS` branch of DESIGN §7. Every number below is read from `web/data/benchmark.json` (`derived`, `leaderboard`, `hypotheses`), which is exported from `benchmarks/results/20261129T193734Z_bf4a88f_80db4f10_test_confirm/` and the corrected bounds in `benchmarks/results/20261130T020530Z_edd623b_80db4f10_stats_recompute/`. Rounded to the precision shown on screen.

---

## 1. Setup (T − 30 min)

1. Laptop on mains power. Wi-Fi off: the page needs no network (fonts, WASM and data are local; W4-5).
2. `make web && make web-test` → 42/42 pass. Then `make web-serve` (http://localhost:8000).
3. Open `http://localhost:8000/?autoplay=1` in Chrome, browser zoom 100%, full screen (⌃⌘F). Autoplay starts 20 s after the kernel warm-up and loops (disclosed on screen).
4. On the projector (1280 × 720) the main area scrolls; nothing is clipped (DESIGN §10). Before going on stage, scroll so the leaderboard and the scope are both visible.
5. Check the header shows `REPLAYED · OPEN-LOOP EEG`, `OSF 4r79m`, the run ID, and the WASM and kernel-source hashes. Latency selector at **10 ms**. Gate **SHARED**. Baseline **c-ecHT**.
6. Physical-device 60 s fps QA was **waived** by the founder (W4-3). Do one full rehearsal on the actual laptop and projector; if the scope stutters, switch to the static fallback (§4).

## 2. The 60 seconds

| t (s) | Presenter does | On screen | Spoken (verbatim) |
|---|---|---|---|
| 0–8 | Nothing; autoplay running | Scope sweeping; REPLAYED badge | "This is real recorded EEG, replayed through a compiled fixed-point C kernel running in the browser. It's open-loop: there's no brain in the loop, and the screen says so." |
| 8–18 | Point at the raster | Both lanes firing; hollow bars where the gate is closed | "Each method fires when it predicts the trough of the alpha rhythm. All seven share one amplitude gate, so they all go quiet on the same weak stretches." |
| 18–30 | Point at the leaderboard | Seven rows; PHASELOCK row 5 | "We pre-registered seven methods on OSF, tuned each on 20 people, and tested once on 40 others. Burg-AR and the open-source calibrated ecHT came out on top. Our kernel came fifth." |
| 30–42 | Point at the gating panel | Matched-yield brackets | "Gating also cuts how often a method fires, to about half the open rate, so we compare at the same trigger rate. There, a plain amplitude gate is 8 degrees better than firing at random, a perfect gate would gain 6 more, and the top three estimators differ by only 2." |
| 42–52 | Press `[` (0 ms), then `]` `]` (20 ms), then `[` (10 ms) | Leaderboard re-ranks; latency line | "Latency costs the six baselines 4 to 7 degrees from 0 to 20 milliseconds, at unmatched trigger rates. Our own kernel alone got worse at 0 ms, and we haven't found out why." |
| 52–60 | Point at the H1a/H1b lines and the footer | `LOSS` / `LOSS`, provenance | "Our estimator trails calibrated ecHT by 4 degrees, and our own conformal gate was worse than a plain amplitude gate. We registered that outcome in advance and we're publishing it. What we offer is the harness: send us a recorded session or your trigger code, and we'll score it the same way." |

**Numbers used, with sources (`web/data/benchmark.json`):**
- Ranks and errors: `leaderboard` at 10 ms, σ 0 (Burg-AR 26.96°, c-ecHT 27.10°, PHASELOCK 31.78°, rank 5 of 7).
- "about half": `derived.gating_yield_ratio_min/max` = 0.53–0.60.
- "8 degrees": `derived.amp_gate_vs_random_deg` = 8.17. "6 more": `derived.oracle_headroom_deg` = 6.03. "only 2": `derived.top3_spread_deg` = 2.10.
- "4 to 7 degrees": `derived.latency_cost_0_to_20ms_deg_min/max` = 3.98–6.73 (six baselines; PHASELOCK excluded and stated separately).
- "4 degrees": H1a Hodges–Lehmann −4.22°, 95% interval (one-sided 97.5% bounds) 3.5° to 5.0° worse.

## 3. Words

**Never say:** "first", "beats", "state of the art", "calibrated abstention", "low-power", "MCU-ready", "real-time on a microcontroller", any cycle, power or price figure, or "sleep" (the data are awake, eyes-closed resting EEG).
**Say instead:** "replayed", "open-loop", "host timing", "pre-registered", "held-out", "fifth of seven".
**If asked about hardware:** "We've measured host timing on a laptop only — 0.54 µs median per sample on an M2. We have no microcontroller or power measurement."

## 4. Failure recovery

| Failure | Do this | Say |
|---|---|---|
| Scope stutters or the worker fails (scope note shows "Worker failed") | Press `d` (DATA view: the full table). Continue the script from the leaderboard. | "The live replay is optional; every number here comes from the results files." |
| Projector forces a resolution that clips text | Scroll the main area; it scrolls rather than clips. | — |
| Page won't load | Open the README on the laptop: its opening paragraph and results table carry the whole result. | "Same numbers, same files." |
| Someone asks to see another subject | Decline: only one test subject (sub-36, the median-difference subject, chosen by rule) is exported. | "We touched the held-out data once, plus this one logged replay export." |

## 5. Hard questions (answers trace to files)

- **"So why should anyone use your kernel?"** "As an estimator, they shouldn't pick it for accuracy: it came fifth. Its value is that it's deterministic, integer-only and bit-identical across C, Python and WebAssembly, which makes it a reference for the harness. The product is the harness." (README; `make check`.)
- **"Did you look at the test data before you froze?"** "No. Every file read is logged. The 480 test reads all come from one commit, made after the OSF ID was committed, and the only other test access is the logged sub-36 replay export." (`tests/test_leakage.py`; GATE_LOG.)
- **"Your baselines are ports. Are they fair?"** "c-ecHT is the authors' official code at a pinned commit. ecHT is meegkit. The MATLAB-origin methods are Python ports we haven't numerically validated against the originals, and the README says so. Every method went through the same gate, grids and latency." (README Limitations.)
- **"You amended your fidelity limits."** "Yes, before filing, with the reason recorded. Part of that reason was wrong, so we've submitted an erratum to OSF; it's pending approval." (`docs/OSF_ERRATUM_1.md`, GATE_LOG W4-1.)
- **"One dataset?"** "Yes, for v1.0. A second dataset, MPI-LEMON, is a pre-declared addendum. It hasn't been run." (SPEC §6.2, GATE_LOG W-3.)
- **"Most methods sit on grid edges."** "Yes, ours included. An edge optimum on development data doesn't tell you the direction of any bias on test data." (README Limitations.)
