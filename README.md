# PHASELOCK — a pre-registered benchmark of causal alpha-phase triggering

> **Result: our method lost.** On the single held-out test run (40 subjects, OSF pre-registration [osf.io/4r79m](https://osf.io/4r79m)), PHASELOCK was **4.2° worse** than calibrated ecHT (Hodges–Lehmann; 97.5% interval 3.5° to 5.0° worse; better on 1 of 40 subjects) and ranked **5th of 7** methods. Its own conformal gate was also worse than a plain amplitude gate (H1b). Both outcomes were pre-registered as possible and are reported as measured.

What this repository is:
1. **An open, leakage-locked benchmark** of seven causal methods that predict the phase of the alpha rhythm (8–12 Hz) and decide when to fire a stimulus at the alpha trough. It uses replayed public EEG, one shared gate for every method, a frozen configuration hash, and a file-access audit.
2. **A deterministic fixed-point C11 kernel** (PHASELOCK: recursive DCD-RLS AR forecaster), integer-only and heap-free, bit-identical across C, Python (ctypes) and WebAssembly.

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

Source: `benchmarks/results/20261129T193734Z_bf4a88f_80db4f10_test_confirm/` (`always_reported.json`, `per_subject.csv`). Corrected confidence bounds (an off-by-one fixed after the jury review; no flag changed): `benchmarks/results/20261130T020530Z_edd623b_80db4f10_stats_recompute/`.

**Descriptive findings that do not depend on which estimator wins** (same files):
- The shared amplitude gate matters more than the choice among the top estimators. Every method improves by about 5.5–8.5° when gated (c-ecHT 32.6° → 27.1°, PHASELOCK 38.7° → 31.8°), while the top three differ by about 2°.
- Actuation latency costs every method: from 0 to 20 ms, about 4–7° (c-ecHT 24.8° → 30.7°). PHASELOCK was tuned at 10 ms, so its 0 ms value is not comparable.

## Limitations (read before citing)
- Awake, eyes-closed resting EEG only; **not sleep onset**. Open-loop replay: no stimulus, no evoked response.
- Host timing only (MacBook Air M2). **No MCU measurement and no power figures.**
- Several baselines chose settings at the edge of their pre-registered tuning grids, so their scores are upper bounds on their error. That makes PHASELOCK's loss conservative.
- PHASELOCK failed its original v0.3 fixed-point fidelity limits; they were amended before filing (`SPEC.md` §3.4, §14).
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
make bench && .venv/bin/python benchmarks/run_kernel_bench.py cfg_frozen.bin   # host latency, default and frozen config (host, not MCU)
```

Every data access is appended to `data/access_log.jsonl`. The held-out run refuses to start unless `benchmarks/configs/frozen.json` matches its committed hash and the code constants match the frozen file. The held-out run takes about 4–5 h on 8 cores.

## Layout
- `src/kernel/` — C11 kernel (`phaselock.h` is the API)
- `src/py/phaselock/` — bindings, data access, ground truth, baselines, gate, statistics
- `benchmarks/` — tuning, confirmatory, T9 fidelity and latency scripts; `results/` holds every run
- `SPEC.md` (v0.4, filed on OSF), `DESIGN.md`, `docs/GATE_LOG.md` (every decision and deviation), `docs/EXTERNAL_AUDIT_GATE_*.md`

## Data and licences
- EEG: OpenNeuro **ds004148** v1.0.1 (Wang et al., *Sci. Data* 2022), **CC0**. Not redistributed here; fetched by the scripts.
- c-ecHT: fetched from its repository at a pinned commit, BSD-3-Clause-style licence (`benchmarks/configs/vendor_pins.json`). Not vendored in git.
- meegkit (ecHT), MNE, NumPy, SciPy: installed from PyPI under their own licences.
- This repository's own licence: `[UNVERIFIED — NEEDS DATA: founder to choose]`.
