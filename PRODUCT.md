# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Demo Day audience, in the room.** Venture investors, neurotech founders and electrophysiology researchers watching a live presentation on a bright projector (1280 × 720) or a laptop screen (1440 × 900). They see the workbench for about 60 seconds, mostly from across the room, and must read what it is and what the result was within 3 seconds.
- **Technical reviewers, up close.** Jurors, reviewers and engineers who open the page themselves to audit a number: they need every figure traceable to a results file, the run IDs, hashes and caveats one click away, and a keyboard path through everything.
- **The presenter.** Drives the replay live (play/pause, latency 0 / 10 / 20 ms, gate shared/off, baseline lane) by keyboard while speaking.

## Product Purpose

PHASELOCK is an open-source, pre-registered benchmark of seven causal methods that predict the phase of the alpha rhythm (8–12 Hz) and decide when to fire a stimulus at the alpha trough. This is the core timing problem of closed-loop neurotech (phase-locked TMS-EEG, closed-loop BCI). It ships with a fixed-point C11 kernel (PHASELOCK) whose output is bit-exact across C, Python and WebAssembly.

The web workbench replays one recorded test subject's EEG through the compiled kernel, live in the browser, beside precomputed baseline lanes. It also shows the held-out benchmark result, honestly: PHASELOCK ranked 5 of 7, and both pre-registered hypotheses (H1a, H1b) were losses.

Success: in 60 seconds a room understands that this is a real, pre-registered, open test bench; that the authors' own method lost on it; and that every number on screen comes from a logged results file.

## Positioning

A pre-registered test bench whose authors report their own method's loss. One shared gate and one latency model for all methods, a frozen configuration hash, a file-access audit, and a compiled kernel replayed bit-exactly in the browser. A neighbouring project could not copy this truthfully without pre-registering and losing in public. The bench is the product; the kernel is its reference implementation, not a better estimator.

## Operating Context

- Live Demo Day presentation: laptop on mains power, Wi-Fi off, Chrome full screen, mirrored to a bright projector. Static files served from `web/` on localhost; no network requests.
- The page must be alive on first paint: the replay starts on load at 1× with no action.
- Keyboard-driven presenter flow: `Space`, `[` `]`, `G`, `B`, `D`, `1`–`4`, `R`, `?`.
- Up-close audit by jurors and reviewers: hashes, run IDs, footnotes and per-subject tables are one click (or key) away.

## Capabilities and Constraints

- Two data classes, never blurred: **BENCHMARK** (held-out results, read from `web/data/benchmark.json`, exported from `benchmarks/results/*`) and **LIVE REPLAY** (computed in the browser by the WASM kernel for one subject, sub-36, S3).
- Only PHASELOCK runs live. The six baselines are Python; their lanes are precomputed for the replay subject. The replay is open-loop: no stimulus, no brain in the loop.
- All timing is HOST timing (MacBook). No MCU, cycle or power figure exists, so none may be shown.
- Latency grid: 0, 10, 20 ms. Jitter cells: σ 0 and 3 ms. Gate: shared amplitude gate or all-open.
- Frozen: the C kernel, the Python pipeline and every benchmark result. The UI may only read them.
- Banned wording (founder decision W-4): "calibrated abstention", "first", "beats", "state of the art".
- The OSF registration (osf.io/4r79m) is always cited with its erratum status (erratum 1 submitted 2026-11-30, pending OSF approval).

## Brand Commitments

- Method-neutral title: "Causal alpha-trough trigger benchmark · 7 methods". PHASELOCK is marked "OURS" and sits at its measured rank, never promoted.
- Signs of differences are stated in words ("4.2° worse"), never as a bare signed number. Intervals are named "95% interval (one-sided 97.5% bounds)".
- Typography: IBM Plex Sans and IBM Plex Mono, bundled locally (`web/fonts/`, SIL OFL 1.1). Mono is reserved for numbers, clocks and readouts.
- Look (founder brief, 2026-11-30): a Swiss clinical electrophysiology workbench, inspired by Dieter Rams / Braun medical hardware and Nature / Distill interactive figures. Light alabaster chassis for the projector, a recessed dark viewport only for the live signals. Never a black debug terminal, never sci-fi neon.

## Evidence on Hand

- Held-out results: `benchmarks/results/20261129T193734Z_bf4a88f_80db4f10_test_confirm/` (40 subjects, ds004148 S3). Corrected interval bounds: `benchmarks/results/20261130T020530Z_edd623b_80db4f10_stats_recompute/`. Descriptive pairwise ties: `benchmarks/results/20261130T080826Z_09b3d91_80db4f10_pairwise_recompute/`.
- Replay export: `web/data/replay.json` + `replay.bin` (sub-36, chosen by rule as the median-H1a-difference subject).
- Pre-registration: `docs/OSF_PREREGISTRATION.md`, `SPEC.md`; erratum: `docs/OSF_ERRATUM_1.md`.
- No customers, pilots, testimonials, MCU measurements or power figures exist; none may be implied.

## Product Principles

1. **The result comes first, including the loss.** Rank 5 of 7 and LOSS / LOSS are the headline, readable from the back of the room.
2. **Every number has a source.** Each figure carries `data-metric` / `data-source` and traces to a committed results file; missing data shows `—`.
3. **Live means live.** The signals moving on screen are the compiled kernel running now, on recorded EEG, and the screen says so.
4. **Disclose progressively, never hide.** The main view carries the verdicts; caveats, hashes and per-subject data sit one click away in the audit drawer, in the DOM for reviewers and tests.

## Accessibility & Inclusion

- WCAG 2.x AA contrast for text (4.5:1) and for meaning-bearing graphics and control boundaries (3:1).
- Colour never carries meaning alone: ours vs. baseline is also encoded by line style, fill vs. outline, and direct labels.
- Full keyboard operation with a visible focus ring; a polite live region announces rank changes (at most once per 5 s); each chart has a text summary and a table fallback.
- `prefers-reduced-motion` stops the sweep animation and pulse rings (the scope redraws in 1 s pages).
- Minimum on-screen text 12 px at both 1440 × 900 and 1280 × 720 (DESIGN v0.4 §0.3: the one-viewport requirement supersedes the old 14 px projector floor; the projector read is carried by the large rank, verdict and gating figures, and longer prose lives in the audit drawer).
- Every technical term on the main view (D<sub>tot</sub>, kernel SAT, σ, yield, wrong-half %, Hodges–Lehmann, pp, TIE, †, oracle) is defined in a tooltip and in the keyboard help's Terms list.
