# Causal alpha-trough trigger benchmark (7 methods), with the PHASELOCK fixed-point kernel

**Plain-English summary:** closed-loop brain stimulation has to fire at a precise point of the alpha brain rhythm. This repository compares 7 causal methods for that timing on replayed public EEG under one pre-registered protocol, including the author's own fixed-point method, PHASELOCK.

**[Live benchmark demo](https://macvxace.github.io/phaselock/)** · **[OSF pre-registration](https://osf.io/4r79m)** · [Erratum 1](docs/OSF_ERRATUM_1.md) · [AI assistance](#ai-assistance)

> **Result: our method lost.** On the single held-out test run (40 subjects, OSF pre-registration [osf.io/4r79m](https://osf.io/4r79m); erratum 1 approved 2026-11-30), PHASELOCK was **4.2° worse** than calibrated ecHT (Hodges–Lehmann; 95% interval from one-sided 97.5% bounds: 3.5° to 5.0° worse; better on 1 of 40 subjects) and ranked **5th of 7** methods. Its own conformal gate was also worse than a plain amplitude gate (H1b: forehead proxy channel, matched S1 trigger count; 1.2 percentage points more wrong-half-cycle pulses). Both outcomes were pre-registered as possible and are reported as measured.

What this repository is:
1. **An open, pre-registered benchmark** of seven causal methods that predict the phase of the alpha rhythm (8–12 Hz) and decide when to fire a stimulus at the alpha trough. It uses replayed public EEG, one shared gate for every method, a frozen configuration hash, and a file-access audit.
2. **A fixed-point C11 kernel with bit-exact output** (PHASELOCK: recursive DCD-RLS AR forecaster), integer-only (int64 arithmetic throughout, plus the GCC/Clang `__builtin_clz*` extensions) with no heap in the kernel (host code allocates state once per channel; no memory growth), bit-identical across C, Python (ctypes) and WebAssembly. Output is deterministic; **execution time is not characterised and is data-dependent** (DCD early exit, two 64-bit divides). Memory per channel, arm64 host `sizeof`: `pl_state_t` 2,560 B (includes an 8 B pointer to the config, which must outlive it) + `pl_config_t` 2,176 B (2,048 B of it constant tables that could be shared or held in flash) = 4,736 B, plus 52 B per `pl_gate_t` and a 128 B stack array in the AR step. Sizes on a 32-bit target are not measured.

## Held-out result (ds004148, 40 test subjects, S3, Oz–mean(TP9,TP10), 10 ms actuation latency, shared gate)

| Rank | Method | Mean circular error at the trough | Realised yield | Wrong-half-cycle rate |
|---|---|---|---|---|
| 1 | Burg-AR (reimplementation from arXiv:2611.05374 text) | 26.96° | 0.377 | 5.9% |
| 2 | c-ecHT (official code, commit 75cc65b) | 27.10° | 0.395 | 5.9% |
| 3 | ecHT (meegkit 0.2.0) | 29.05° | 0.355 | 6.7% |
| 4 | phastimate-AR (Python port) | 31.48° | 0.361 | 7.5% |
| 5 | **PHASELOCK** (this repo) | 31.78° | 0.345 | 7.9% |
| 6 | Fourier (CL-phase port) | 36.17° | 0.218 | 10.6% |
| 7 | ETP (CL-phase port) | 39.88° | 0.328 | 12.3% |

Source: `benchmarks/results/20261129T193734Z_bf4a88f_80db4f10_test_confirm/` (`always_reported.json`, `per_subject.csv`). Corrected confidence bounds (an off-by-one fixed after the AI-agent review described under [AI assistance](#ai-assistance); no flag changed): `benchmarks/results/20261130T020530Z_edd623b_80db4f10_stats_recompute/`.

**Descriptive findings that do not depend on which estimator wins** (same files):
- **Gating, at matched yield (PHASELOCK lane only):** at the same trigger rate (yield ≈ 0.34), random gating gives 40.0°, the shared amplitude gate 31.8°, and an oracle gate that knows the true future amplitude 25.8°. The plain amplitude gate is 8.2° better than chance, with 6° of headroom left; both exceed the 2.1° spread among the top three estimators. Without matching, every method improves by 5.5–8.5° when gated, but the gate also roughly halves yield (c-ecHT 0.74 → 0.40), so that unmatched gain is not a fair comparison. Part of any gating gain may come from ground-truth phase being more reliable at high amplitude.
- **Latency:** from 0 to 20 ms actuation latency, the six baselines lose 4.0–6.7° (c-ecHT 24.8° → 30.7°); yield is not matched across latencies. PHASELOCK alone gets *worse* at 0 ms than at 10 ms (33.97° vs 31.78°; rank 6 of 7 at 0 ms). All methods were tuned at 10 ms; the cause is not investigated. Actuation jitter of σ = 3 ms adds 1.1–2.0° at 10 ms (e.g. Burg-AR 26.96° → 28.99°).

## Limitations (read before citing)
- Awake, eyes-closed resting EEG only; **not sleep onset**. Open-loop replay: no stimulus, no evoked response.
- Host timing only: MacBook Air M2, real dev EEG, frozen config, per sample p50 0.54 µs, p99 0.79 µs, max 56 µs (OS pre-emption included; `benchmarks/results/20261130T024720Z_kernel_bench_real_frozen/`). Not a worst-case execution time. **No MCU measurement and no power figures.**
- Open engineering items (not done): per-AR-step 64-bit divide (`src/kernel/pl_ar.c`, `(ee << 15) / yy`) and a per-fire-candidate 64-bit divide (`src/kernel/pl_gate.c`), both library calls with variable time on Cortex-M; operation counts are estimates, not reconciled; `make check` does not run the web tests or T9/T14/T15/T16 (`make check-all` and `make web-test` do).
- Tuning grids differ in size (1 to 24 points per method, SPEC §7.1; ETP uses published settings), so tuning effort is not equal across methods. Most methods, PHASELOCK included, chose settings at the edge of their pre-registered tuning grids (`benchmarks/configs/frozen.json`). An edge optimum on development data does not bound test error, so the direction of any resulting bias is unknown.
- No stimulation artifact or post-stimulus blanking is simulated (amplifier saturation and recovery after a real stimulus are untested).
- PHASELOCK failed its original v0.3 fixed-point fidelity limits; they were amended before filing (`SPEC.md` §3.4, §14). Part of the registered justification for that amendment was wrong (amplitude-SNR floor); see `docs/OSF_ERRATUM_1.md` (**approved on OSF as a registration update on 2026-11-30**), which also corrects the bound table and a confidence-bound bug (no flag changed).
- The DCD-RLS vs Yule-Walker ablation (F11) was run late, on development data only, exploratory: no accuracy claim for DCD-RLS (95% CI inside ±2°).
- MATLAB-origin baselines are Python ports, not numerically validated against the originals.
- The second dataset (MPI-LEMON) is a pre-declared post-v1.0 addendum; v1.0 is single-dataset.

## Reproduce

Requires macOS or Linux, Python 3.13, a C11 compiler, Node ≥ 22, Emscripten (for WASM), about 1 GB of disk.

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
git clone https://github.com/eosmers/cecHT vendor/cecHT && git -C vendor/cecHT checkout 75cc65b29fe8afa43310baad7179fcc0867507cf
make check                                              # C tests (ASan/UBSan/ftrapv + release), Python/WASM bit-exactness
.venv/bin/python -m pytest tests -q                     # harness, leakage (T15), equal-treatment (T14) tests
cd src/py && ../../.venv/bin/python -m phaselock.data fetch-dev && cd ../..   # 20 dev subjects, streamed and channel-reduced
.venv/bin/python benchmarks/run_confirm.py              # dev dry run of the confirmatory analysis
.venv/bin/python benchmarks/run_confirm.py --unlock-test --osf-id 4r79m   # held-out run: fetches the 40 test subjects (S1, S3)
.venv/bin/python benchmarks/recompute_stats.py <run_dir_name>             # corrected bounds from a run's per_subject.csv
make bench-real                                         # host latency on real dev EEG, frozen config (host, not MCU)
make web && make web-test && make web-serve             # workbench at http://localhost:8000 (web/data is committed)
# make web-data regenerates web/data; it reads ONE test subject (sub-36, the median-difference replay subject), logged as demo_export
```

Every data read through the harness API (`phaselock.data`) is appended to `data/access_log.jsonl`, which is git-ignored (it holds local paths); `docs/ACCESS_LOG_SNAPSHOT.json` commits its SHA-256 and row counts (`benchmarks/snapshot_access_log.py`). The held-out run refuses to start unless `benchmarks/configs/frozen.json` matches its committed hash, the code constants match the frozen file, and an OSF ID is supplied (checked for format only). The held-out run takes about 4–5 h on 8 cores.

## Layout
- `src/kernel/` — C11 kernel (`phaselock.h` is the API)
- `src/py/phaselock/` — bindings, data access, ground truth, baselines, gate, statistics
- `benchmarks/` — tuning, confirmatory, T9 fidelity and latency scripts; `results/` holds every run
- `SPEC.md` (v0.4, filed on OSF), `DESIGN.md`, `docs/GATE_LOG.md` (every decision and deviation), `docs/EXTERNAL_AUDIT_GATE_*.md`

## AI assistance

Claude (Anthropic) was used for code, tests, analysis scripts and drafting documents. The "jury" scores, "Gate" approvals and "external audit packets" in `docs/GATE_LOG.md` and `docs/EXTERNAL_AUDIT_GATE_*.md` record reviews by AI agent roles, defined under `.claude/agents/` in the git history from commit `1daa508`; "founder" in those files means the author. The pre-registration, the held-out run and every number in this README come from the committed result folders listed above, which the author checked.

## Data and licences
- EEG: OpenNeuro **ds004148** v1.0.1 (Wang et al., *Sci. Data* 2022), **CC0**. Not redistributed here; fetched by the scripts.
- c-ecHT: fetched from its repository at a pinned commit, BSD-3-Clause-style licence (`benchmarks/configs/vendor_pins.json`). Not vendored in git.
- meegkit (ecHT), MNE, NumPy, SciPy: installed from PyPI under their own licences.
- This repository's own code and documents: **MIT** (`LICENSE`). Bundled fonts in `web/fonts/` (IBM Plex Sans and Mono): SIL Open Font License 1.1 (`web/fonts/OFL.txt`). Derived replay data in `web/data/` comes from one CC0 ds004148 subject (sub-36).
