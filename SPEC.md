# PHASELOCK — SPEC v0.4 (Gate 2 APPROVED 2026-11-29; v0.3 = founder decisions G2-Q2/Q3; v0.4 = pre-filing amendments, founder-approved 2026-11-29, §14)

**What this is:** a fixed-point C11 kernel that forecasts the phase of the alpha rhythm (8–12 Hz) causally and decides, at each opportunity, whether to **TRIGGER** (for example an acoustic pulse at a target phase) or **ABSTAIN**. It ships with a leakage-free benchmark against equally treated published baselines, run on replayed public EEG.

**Status:** v0.1 was reviewed by the three jurors, and all three returned CONDITIONAL PASS (`docs/EXTERNAL_AUDIT_GATE_2.md`). v0.2 applies their must-fix items, and each change is tagged `[G2-…]` in the text. The jurors have not yet re-reviewed v0.2.

**v0.4 (2026-11-29, before OSF filing, dev data only):** founder-approved amendments: extended tuning grids (§7.1), amended T9 fidelity limits (§3.4), a fixed-point format erratum (§3.3), and operational definitions that the Gate 3 build had to choose where v0.3 was silent (§9.7). Each is listed with its evidence in §14. No test-subject or LEMON data had been accessed when these were made.

Nothing in this file is a measured result. After founder sign-off, **§6–§9 are frozen** and filed as an OSF pre-registration before any test-subject data is opened. §10–§12 (engineering) may change, and any change is logged. `[G2-R2-17]`

**Authorship:** written by the orchestrator from three independent reports — `cso-neuro` (datasets, baselines, protocol), `cto-systems` (kernel, fixed point, latency, tests) and `cxo-design-director` (UI, for DESIGN.md) — plus the orchestrator's own scipy filter analysis (§3.2). Each section notes where the reports disagreed.

---

## 0. Locked decisions (founder, Gate 1 sign-off, 2026-11-29)

| Decision | Value |
|---|---|
| Wedge | Causal alpha-phase triggering for sleep-onset closed-loop acoustic stimulation (Elemind-type buyer). |
| Data | Public, replayed, open-loop only. Sampling rate fs ≥ 500 Hz. No live amplifier. |
| Hardware | **No MCU board.** All performance numbers are host C benchmarks. Any MCU cycle number is tagged `[ESTIMATED — UNVERIFIED ON SILICON]`. No power figures at all. |
| Losing outcome | Pre-registered and accepted (§9.4). |
| Timebox | v1.0 locked on **2026-12-10**. Demo Day is **2026-12-12**. |
| Publication | The protocol is treated as pre-registered, for a short paper or technical note in TBME / JNE. |

## 1. Claims

**What v1.0 may claim, if the evidence supports it:**
1. A deterministic, heap-free, fixed-point C11 kernel. It is bit-identical across C, Python (ctypes) and WASM builds, with its static footprint and host latency distribution measured.
2. A leakage-free, pre-registered benchmark. It compares causal alpha-phase triggering with ecHT, c-ecHT, AR (Zrenner/Shirinpour style), Fourier and ETP. All methods get equal latency compensation and an identical gate.
3. Whether PHASELOCK's estimator beats c-ecHT (H1a), and whether its conformal gate reduces wrong-half-cycle pulses at matched trigger count (H1b). Every outcome is reported.
4. Empirical per-subject coverage of the conformal abstention gate.

**What v1.0 will not claim:**
- Closed-loop efficacy, sleep-onset effects, or any clinical benefit.
- What a stimulus does to the brain in a real closed loop. A real acoustic pulse evokes an auditory response and may reset the alpha phase; replayed EEG contains neither. Simulated blanking (S12) covers amplifier effects only. `[G2-HW-14]`
- Any priority claim such as "first". `[G2-VC-10, G2-R2-15]`
- Sleep-onset generalisation. All data is awake, eyes-closed resting EEG, and alpha is known to fragment at sleep onset.
- MCU timing or power.
- That AR forecasting for phase is novel. Zrenner 2018, Shirinpour 2020 and arXiv:2611.05374 (Bayesian-optimized biquad + Burg AR, Nov 2026) all precede it.

**Where novelty actually lies:** a recursive fixed-point DCD-RLS AR predictor, a calibrated abstention gate, and a benchmark that treats every method equally and controls for gating.

---

## 2. Repository layout (Gate 3 target)

```
src/kernel/        pl_*.c, phaselock.h      C11, no malloc, no float
src/py/phaselock/  ctypes binding, float64 oracle (test-only), baselines/, gt/
src/wasm/          emscripten build of src/kernel
benchmarks/        run_*.py, configs/*.yaml, results/<run_id>/
tests/             C unit tests (ctest), pytest, golden/ (SHA-256 vectors)
ui/                workbench (Gate 4)
data/              .gitignored; fetch scripts + checksums only
```

---

## 3. Causal signal chain

### 3.1 Stages

```
x[n] int32 (fs_in ≥ 500)
 → S0 causal anti-alias + decimate-by-R0 (LEMON only: 2500→500 Hz)
 → S1 AGC              → S2 DC block            → S3 band-pass (biquads, IAF-centred)
 → S4 decimate by D    → S5 DCD-RLS AR(L)       → S6 k-step forecast
 → S7 two-sample quadrature at ω̂ → S8 CORDIC (φ, A) → S9 frequency tracker
 → S10 gate (shared C function used by EVERY method) → S11 scheduler → FIRE(offset) | ABSTAIN(reason)
 → S12 refractory + simulated post-trigger blanking
```

**Equations.** Shifts are arithmetic. Every right shift rounds half-up through `asr_round()`. Every narrowing store saturates.

- **S0 Anti-alias.** A causal minimum-phase FIR, designed offline. Its phase delay at the subject's IAF counts toward D_tot (§4). `resample_poly` / `filtfilt` are banned in the causal path.
- **Signal range `[G2-HW-1]`.** Every signal entering the AR stage is saturated to **|u| < 2¹⁵**, the same 16-bit Q15 range the prior paper used. v0.1 allowed ±2²³, which drove `r` to about 2⁶⁷, an int64 overflow. The AGC therefore targets an RMS of 2¹¹, giving 16× headroom.
- **S1 AGC.** `p ← p + ((x² ≫ s) − p) ≫ P_g`, with τ ≈ 4 s. The EWMA state carries **≥ 8 extra fractional bits** to remove the rounding dead-band `[G2-HW-11]`.
  - Gain: `g = rsqrt(p)`, computed as CLZ normalisation followed by a 64-entry Q15 lookup table with linear interpolation. Its max relative error is measured and frozen in T18 `[G2-HW-7]`.
  - Behaviour: g updates only every B_g samples, is slew-limited, is frozen inside trigger windows, and is seeded from the calibration segment.
- **S2 DC block.** `y = x − x₁ + (1 − 2^−P_hp)·y₁` (as in dcd-rls-eeg `main.tex:46`).
- **S3 Band-pass.** Biquads in DF-I with Q2.30 coefficients and an int64 accumulator: `y = (b₀x + b₁x₁ + b₂x₂ − a₁y₁ − a₂y₂) ≫ 30`.
  - The centre frequency is the subject's IAF from **calibration data only**.
  - Order and width come from the dev grid (§6.4).
- **S4 Decimation by D ∈ {1, 2, 4}.** This gives fs_ar = fs/D, so an AR order L spans L·D/fs seconds.
- **S5 DCD-RLS AR(L).** This is the leading-element ridge DCD-RLS from dcd-rls-eeg (Q15/Q30), repurposed from noise cancellation to one-step prediction.
  - Regressor and prediction error: `u = [y(m−1) … y(m−L)]ᵀ`, `e = y(m) − (wᵀu ≫ 15)`.
  - Autocorrelation update: `R ← R − (R ≫ P) + u·uᵀ`, where only the leading column is computed and the rest is shifted.
  - Cross-correlation update: `r ← r − (r ≫ P) + e·u − ((δ ≫ P)·w ≫ 15)`.
  - The DCD solve runs at most N_u updates over M_b bit levels with amplitude bound H, and updates `w`.
  - Forgetting factor λ = 1 − 2^−P. *Note:* P is the forgetting exponent and L is the filter order. Gate 1 erratum F1 corrected the earlier mix-up.
  - The error is saturated: `e` is clamped to ±2²⁴ before use `[G2-HW-1]`.
  - The ridge δ is set causally: `δ = γ · var̂(u)` from the **calibration segment only**, then frozen, with γ ≤ 1. That gives δ ≤ 2³⁰ `[G2-HW-2]`.
- **S6 Forecast.** `ŷ(m+j) = Σᵢ wᵢ·ŷ(m+j−i) ≫ 15` for j = 1 … k, using measured samples where j − i ≤ 0. Cost is L·k MACs. Because S7 is primary, the forecast now needs no extra N-sample look-ahead.
  - **Blow-up guard `[G2-HW-9]`.** If `max_j |ŷ(m+j)| > 4·EWMA|y|`, the step ABSTAINs with reason `FCAST_UNSTABLE`.
- **S7 Quadrature `[G2-HW-10]` (changed in v0.2).** Primary is a **two-sample quadrature** using the tracked frequency ω̂ = 2π f̂ / fs_ar:
  - `I = ŷ(m+k)`
  - `Q = (ŷ(m+k)·cos ω̂ − ŷ(m+k−1)) / sin ω̂`
  - `cos ω̂` and `1/sin ω̂` come from Q15 lookup tables over the 6–14 Hz range.
  - The estimate is exact for a pure sinusoid at ω̂ and needs no look-ahead.

  **Why v0.1's Hilbert FIR was dropped (orchestrator scipy, Hamming-windowed type-III Hilbert):**

  | fs_ar (Hz) | Taps | Look-ahead (ms) | Gain \|H\| at 8 / 10 / 12 Hz |
  |---|---|---|---|
  | 250 | 21 | 40 | 0.62 / 0.74 / 0.83 |
  | 250 | 41 | 80 | 0.94 / 0.99 / 1.00 |
  | 125 | 21 | 80 | 0.94 / 0.99 / 1.00 |

  Near-unity gain needs about 80 ms of look-ahead, meaning that much more forecast horizon. The Hilbert FIR, with gain correction at f̂, is kept as ablation A9.
- **S8 CORDIC.** 16 iterations of vectoring mode give φ as a uint16 binary angle (2¹⁶ = 2π) and amplitude A, corrected for the CORDIC gain K ≈ 1.6468.
- **S9 Frequency tracker.** `dφ ← dφ + (wrap(φ_m − φ_{m−1}) − dφ) ≫ P_f`.
- **S10 Gate** — see §7. It is one C function `pl_gate_schedule()`, and every baseline's phase stream is fed through it.
- **S11 Scheduler.** Let δ = wrap(φ* − φ(m+k)), where φ* is the target phase.
  - If 0 < δ ≤ dφ, fire at `offset = round(D·δ/dφ)` input samples.
  - That is one integer divide, and only per candidate, not per sample.
  - If `dφ < dφ_min` (below 6 Hz), ABSTAIN with reason `FREQ_COLLAPSE`, which also prevents a divide-by-zero `[G2-HW-6]`.
- **S12 Refractory and blanking.**
  - After a trigger the gate is refractory for T_ref, which defaults to 0.8 of the estimated period.
  - During T_blk the RLS is frozen and forecast samples replace input. This stands in for amplifier blanking after a stimulus, which replay cannot reproduce (F14).

### 3.2 Why the band-pass dominates the error budget (orchestrator scipy analysis, scipy 1.18.1)

Causal Butterworth band-passes, fs = 500 Hz. Values are identical at 1000 Hz.

| Filter | Phase response at 8 / 9 / 10 / 11 / 12 Hz (deg) | Group delay at the same frequencies (ms) |
|---|---|---|
| 8–12 Hz, 1st-order prototype (2-pole) | +45 / +23 / −6 / −30 / −45 | 50 / 74 / 77 / 54 / 33 |
| 8–12 Hz, 2nd-order | +90 / +36 / −8 / −50 / −90 | 141 / 140 / 111 / 121 / 94 |
| 8–12 Hz, 4th-order | −180 / −296 / −375 / −450 / −540 | 367 / 247 / 205 / 223 / 245 |
| 6–14 Hz, 2nd-order | +26 / +3 / −16 / −36 / −55 | 71 / 57 / 54 / 54 / 54 |
| 4–16 Hz, 2nd-order | 0 / −13 / −25 / −37 / −49 | 37 / 34 / 33 / 33 / 32 |

The phase-error budget follows from these numbers:

1. **Phase at the carrier is what matters, not group delay.** Group delay shifts the envelope, which affects the gate. Phase error at a frequency f is set by the phase response ∠H(f).
2. **A narrow band-pass is a frequency-dependent phase bias.** For a 2nd-order 8–12 Hz filter, ∠H swings ±90° across the band. If a subject's instantaneous frequency wanders 1 Hz from the filter centre, that alone produces a 40–50° bias.
3. **Consequences for the design:**
   - (a) Centre the filter at the calibration IAF.
   - (b) Compensate the known ∠H(f̂) at the tracked frequency f̂ through a 256-entry Q15 lookup table. This is applied equally to every method that uses a causal filter.
   - (c) Include "wider filter, longer forecast" in the dev grid.
4. **Retire the "< 10 ms closed loop including filter delay" target.** No narrow causal band-pass has an envelope delay below 10 ms at alpha. §4 replaces it with two targets.

### 3.3 Fixed-point formats

| Variable | Storage | Format and bound |
|---|---|---|
| x (input) | int32 | Binding quantises at 1/64 µV LSB (design choice) |
| AGC p, gain | int32; int16 + shift | Q15 |
| Biquad state | int32 | **Q23** (Q15 signal + 8 extra fractional bits, `PL_BQ_FRAC`; v0.4 erratum, §14), Q2.30 coefficients, **int64 accumulator**. Only the final cascade output is rounded back to Q15. |
| u (AR input) | int32 | Q15, **saturated at ±2¹⁵** `[G2-HW-1]` |
| Forecast ŷ and quadrature | int32 / int64 | **Q23** (Q15 + 8 extra fractional bits, `PL_FC_FRAC`; v0.4 erratum, §14). `amp_q15` is rounded back to Q15. |
| LUT row index | int64 | Q24 multiplier (`pl_lut_index`); nearest of 256 rows over 6–14 Hz (v0.4 erratum, §14) |
| w | int32 | Q15, \|w\| ≤ H = 16; clamps counted |
| **R** | **int64** | Q30. Prior peak was 35 bits on a different task; it is re-measured here (test T13). |
| **r** | **int64** | Q30 |
| e, ŷ accumulator | int64 → int32 | Q15 |
| Hilbert h | int16 const | Q15 |
| φ, φ*, dφ | uint16 / int32 | Binary angle; unsigned wrap is well defined |
| A, s, θ_A, q̂ | int32 | Q15 |

**Analytic worst-case bounds `[G2-HW-1]`.** These assume |u| < 2¹⁵, |w| ≤ H = 16 (2¹⁹ in Q15), L ≤ 16 (2⁴), P ≤ 13 and γ ≤ 1.

| Term | Bound |
|---|---|
| wᵀu | ≤ 2⁴·2¹⁹·2¹⁵ = 2³⁸ (int64) |
| e | saturated ±2²⁴ |
| e·u | ≤ 2³⁹ |
| r (steady state) | ≤ 2ᴾ·2³⁹ = 2⁵² |
| R_ij | ≤ 2ᴾ·2³⁰ = 2⁴³ |
| (δ ≫ P)·w | ≤ 2³⁰·2¹⁹ = 2⁴⁹ |
| Biquad accumulator | ≤ (Σ\|coeffs\|_Q2.30 ≈ 2³²)·(state bound 2¹⁵·G_peak) < 2⁵⁶ for peak gain G_peak ≤ 2⁸, asserted per design |

Test T13 now asserts that every **observed max is ≤ its analytic bound**, and drives the filter at full-scale input with `w` at the clamp.

**Rules for the per-sample path:**
- No `float` or `double` anywhere, enforced by a CI grep.
- No signed overflow. Builds use `-ftrapv` and UBSan in test.
- Right shift of a negative number goes only through `asr()`, because C11 leaves it implementation-defined.

**What runs in float64, offline, in Python (never in the per-sample path):**
- filter design and coefficient quantisation
- conformal calibration and ACI analysis
- ground truth
- all baselines

### 3.4 Fixed-point vs float64 reference rules

1. **Determinism across builds.** These builds must produce a SHA-256-identical integer output stream on the golden vectors and on 60 s of real dev-subject EEG, with **zero tolerance**:
   - the C test binary
   - Python ctypes loading the same `libphaselock.dylib`
   - the WASM build under Node
   - arm64 and x86_64 (x86_64 only if a CI runner exists)
2. **Fidelity (F12), as amended in v0.4 (§14, founder decision 2026-11-29).** A float64 numpy oracle of the same algorithm is test-only and never benchmarked. "Same algorithm" means it selects the same frequency-LUT row as the kernel (f̂ clamped to 6–14 Hz, nearest of 256 bins) and computes everything else in float64. On dev-subject data the fixed-point kernel must reach all of:
   - circular \|φ_fx − φ_f64\| median ≤ 0.2° and p99 ≤ **1.5°** (v0.3: 1°)
   - gate-decision agreement ≥ 99%
   - trigger-time difference ≤ 1 input sample for ≥ 99% of matched triggers
   - **amplitude** SNR, fixed vs float, ≥ **30 dB** (v0.3: forecast SNR ≥ 40 dB)

   **Protocol:** the frozen PHASELOCK configuration; each of the 20 dev subjects; S1, primary montage, first 60 s, scored after 6 s. Each metric is computed per subject. **T9 passes iff the median over the 20 dev subjects meets every limit.** Per-subject pass counts are always reported beside it.

   **Why the limits moved.** The kernel's DCD-RLS stage spends all its updates every step without converging, so any rounding flips its discrete coordinate decisions. Two float64 oracles that differ only by ±0.5 LSB (or 2⁻⁸ LSB) of input noise already disagree by a p99 of about 1.0–1.1° and an amplitude SNR of 31–34 dB, and an integer mirror reproduces the kernel bit-exactly. The new limits are set at that float-vs-float floor, with margin. Evidence: `benchmarks/results/20261129T100508Z_t9_fidelity_dev/` and §14.

   These thresholds are pre-registered as amended in v0.4, before filing. If they fail, the kernel is reported as failing fidelity; the thresholds are not loosened again.

---

## 4. Delay budget and latency targets

`D_tot = D_adc + D_acq + τ_p,AA(f) + τ_p,DC(f) + τ_p,BP(f) + D_hold + D_cmp + D_act`

Two terms are new in v0.2 `[G2-HW-5]`:
- **D_adc** is the amplifier's own decimation-filter delay. It is unknown for the source datasets and tagged `[UNVERIFIED — NEEDS DATA]`. It is set to 0 in the benchmark and stated as a limitation.
- **Firing quantisation** of ±1/(2·fs_in) enters the error floor: ±3.6° at 500 Hz and 10 Hz.

**One fixed D_cmp for every method:** one input sample, 2 ms at 500 Hz. Host p99 is reported separately and is not used in the budget `[G2-HW-4]`.

| Term | Definition | Source |
|---|---|---|
| D_acq | Block delay (B − 1)/fs; B = 1 in replay | config |
| τ_p,· (f) | −∠H(f)/(2πf) at the IAF, plus dispersion across 8–12 Hz | computed from the quantised coefficients; logged per run |
| D_hold | ≤ (D − 1)/fs from decimation | arithmetic |
| D_cmp | Host p99 per-sample µs | measured (§10); **host only** |
| D_act | Acoustic and bone-conduction actuation latency. Primary L = 10 ms; secondaries 0 and 20 ms. Jitter σ_act ∈ {0, 1, 3} ms is swept, not assumed. | `[UNVERIFIED — NEEDS DATA]`: no transducer measurement exists |

**Targets that replace the Gate 1 "< 10 ms" target:**
- **T-lat-1:** D_cmp host p99 < 100 µs per sample, which is ≪ 2 ms (the sample period at 500 Hz). An MCU estimate appears only as `[ESTIMATED — UNVERIFIED ON SILICON]`.
- **T-lat-2:** the forecast horizon covers the whole loop: k·T_ar ≥ D_tot − τ_compensated, with k ≤ k_max = a quarter of the alpha period (~25 ms).
- **T-lat-3:** report the phase-error floor from jitter alone, 360°·f·σ_act. At σ_act = 3 ms and 10 Hz that is 10.8°, which can swamp differences between estimators.

**Equal treatment (F4), per method `[G2-R2-7, G2-HW-4]`.** All methods face the same D_tot. How each reaches it is fixed in advance:

| Class | Methods | Rule |
|---|---|---|
| Native forecasters | PHASELOCK, phastimate-AR, ETP | Forecast natively to t + D_tot. PHASELOCK uses k = min(⌈(D_tot − τ_comp)/T_ar⌉, k_max). Only the remainder D_tot − k·T_ar − τ_comp gets a phase advance 2π·f̂·Δ. **There is no extra full 2π·f̂·D_tot advance.** |
| Non-forecasters | ecHT, c-ecHT, Fourier | Phase advanced by 2π·f̂·D_tot. f̂ comes from **one shared S9-style frequency tracker** applied to that method's own phase stream, using the same code and parameters for every method. |

**Filter-phase compensation.** ∠H(f̂) compensation (§3.2) applies only to PHASELOCK's own band-pass. Baselines keep their published endpoint and filter correction, and c-ecHT's calibration is exactly such a correction. Ablation A6 reports PHASELOCK without it.

**When the forecast can't reach the full delay.** If D_tot > k_max·T_ar (for example D_act = 20 ms at D = 4), the remainder is covered by phase advance. That cell is reported, flagged as "beyond forecast horizon".

---

## 5. Static memory (L = 16, k ≤ 16, two biquads)

**L_max = 16 `[G2-HW-3]`.** L = 32 is removed from the grid. With D = 4 at 500 Hz, L = 16 already spans 128 ms, more than one alpha cycle. The table below still lists the 168-byte forecast buffer sized for v0.1's N = 10. Two-sample quadrature drops that need, so the estimate is conservative. Storing R as a lower triangle in a circular index, about 1.1 KB, is a carry item `[G2-HW-13]`.

| Field | Bytes |
|---|---|
| R (int64 L×L) | 2048 |
| r (int64 L) | 128 |
| w, u | 128 |
| Forecast buffer | 168 |
| Filter / DC / AGC state | ~96 |
| Phase, EWMA, scheduler | ~64 |
| **Total** | **~2.6 KB per channel** `[ESTIMATED]` |

- Test T11 pins this with `static_assert(sizeof(pl_state_t) ≤ 3072)`.
- Constants live in `const`.
- WASM uses a static `pl_state_t g_st[PL_MAX_CH]`.
- Op estimate per AR step: ~480 MACs + ≤ 248 add/compare + 256 moves + a 16-iteration CORDIC. On an MCU this is roughly 1.5–4 k cycles per step `[ESTIMATED — UNVERIFIED ON SILICON]`.

### 5.1 C API

```c
int      pl_init(pl_state_t*, const pl_config_t*);   /* validates config; no allocation */
void     pl_reset(pl_state_t*);
pl_out_t pl_process_sample(pl_state_t*, int32_t x);
size_t   pl_process_block(pl_state_t*, const int32_t *x, pl_out_t *out, size_t n);
void     pl_get_state(const pl_state_t*, pl_probe_t*); /* w, A, s, clamp counters, max word bits */
pl_out_t pl_gate_schedule(pl_gate_t*, uint16_t phase, int32_t amp, int32_t dphi, int32_t score);
```

`pl_out_t = { flags, phase, fire_offset, amp, dphi, score }`. Bindings:
- **Python:** ctypes over the same `.dylib` the benchmark links, using `process_block` only.
- **WASM:** emscripten with `-O2`, `MODULARIZE` and no memory growth.

---

## 6. Datasets

Every figure here was verified by `cso-neuro` from the primary source unless tagged.

### 6.1 ds004148 — confirmatory (development and test)

- **Source:** OpenNeuro ds004148 v1.0.1 (doi:10.18112/openneuro.ds004148.v1.0.1); Wang et al., *Sci. Data* 2022 (doi:10.1038/s41597-022-01607-9).
- **Subjects and sessions:** 60 subjects, 3 sessions each. S1 and S2 are about 90 min apart; S3 is one month later.
- **Recording:** 61 channels, FCz reference, **500 Hz**. The eyes-closed (EC) recording is 5 min per session. Format is BIDS BrainVision, licence CC0.
- **Download size:** about 6.6 GB for EC only (arithmetic from one verified file).
- **Data note:** the paper says ICA was applied only to eyes-open data, so we use EC only. Whether the uploaded EC files are otherwise cleaned is `[UNVERIFIED — NEEDS DATA]`, to check against the dataset README in week 1.

### 6.2 MPI-LEMON — external test, never tuned on

- **Source:** Babayan et al., *Sci. Data* 2019 (doi:10.1038/sdata.2018.308).
- **Subject counts disagree.** The download page lists 215 subjects with raw EEG; the paper says 216 completed and 203 were preprocessed. We report the discrepancy.
- **Recording:** raw EEG at **2500 Hz**. The preprocessed release is 250 Hz and is **excluded** (below the 500 Hz floor). EC is 8 × 1-min blocks interleaved with eyes-open. Licence is PDDL plus agreement to the terms of use.
- **Subset:** 60 subjects drawn with seed 20261129, about 15 GB.
- **Decimation:** to 500 Hz through S0, a causal FIR whose delay counts toward D_tot.
- **Trimming:** 2 s after each block marker.
- **Excluded from v1.0 (founder decision G2-Q3):** ANPHY-Sleep (1000 Hz, 29 subjects, about 3 GB each). v1.0 is **awake, eyes-closed resting EEG only**, and this is stated as an explicit limitation. Testing at sleep onset (wake→N1, where alpha fragments) is planned for v2.0.
- **Disk constraint (2026-11-29).** The host has about 25 GiB free. Each raw file is streamed, reduced to the ≤ 10 channels in §6.3 (stored as float32 `.npy` with the raw file's SHA-256 recorded), and then deleted. If LEMON (H3) cannot be completed by the v1.0 freeze, it runs as a **post-v1.0 addendum under the identical frozen protocol**, declared as such. This is pre-declared here, before any data is seen.

### 6.3 Channels

- **Primary:** Oz referenced to the mean of TP9 and TP10 (posterior, where eyes-closed alpha is strongest).
- **Secondary (use-case proxy):** Fpz referenced to the mean of TP9 and TP10, standing in for a forehead headband. Elemind's actual montage is `[UNVERIFIED — NEEDS DATA]`. Forehead alpha is weaker and contaminated by eye movements, so we expect it to be worse for all methods, and we report it as the result that matters for the use case.
- No Laplacian, because a headband cannot form one.
- **Channel check on D1 `[G2-R2-12, G2-VC-11]`.** Confirm Oz, Fpz, TP9 and TP10 exist in both datasets' `.vhdr` files. Fpz may be the ground electrode on actiCAP layouts (Reviewer #2's recollection, unverified). Pre-registered substitutes:
  - Fpz → mean(Fp1, Fp2)
  - TP9 / TP10 → mean(T7, T8)
  - Oz → mean(O1, O2)

  The substitute actually used is logged before any method runs.
- **Alpha availability.** For each subject, report minutes of supra-threshold alpha at the primary and forehead channels, using the shared-gate envelope above its threshold.

### 6.4 Splits (seed 20261129)

- **ds004148:** 20 development subjects (all three sessions usable) and 40 test subjects.
  - **Tuned only on the 20 dev subjects.** The per-method grids are fixed in §7.1 `[G2-R2-8]`.
  - **Test subjects:** per-subject quantities (IAF, ETP period, c-ecHT f0, gate threshold) are estimated on **S1** only.
    - S1 is read **only by the automated calibration step, after the config hash is committed**.
    - Scoring is on **S3**.
    - **S2 is not opened before the freeze**, and after it is descriptive only `[G2-R2-10]`.
  - A pytest asserts:
    - the dev and test subject-ID sets are disjoint;
    - no test-subject file (S1, S2 or S3) is opened before the config hash is committed (checked against the file-access audit log).
- **LEMON:** dev-frozen config. Per-subject calibration uses EC blocks 1–2; scoring uses blocks 3–8.
- **Exclusions:** data quality only (a flat or missing channel), decided from header and amplitude checks before any method output exists. Low-alpha subjects are **kept** and results are stratified by alpha SNR.
- **LEMON calibration.** The LEMON S0 anti-alias FIR is designed and frozen before any LEMON file is opened.
- **Test data is opened once.** The test-set run happens exactly once, after the config hash is committed.
- **Rerun rule `[G2-R2-11]`.** The first run is primary. A rerun is allowed only for a documented bug, with an issue and commit. **Both results are reported**, and the deviation is logged in GATE_LOG.

---

## 7. Baselines, equal treatment and the gate

### 7.1 Baselines

| Method | Implementation | Verified facts |
|---|---|---|
| ecHT | `meegkit.phase.ECHT` (meegkit 0.2.0), wrapped to stream | `ECHT(l_freq, h_freq, sfreq, n_fft, filt_order)`. Its `transform` runs one FFT over the whole input, so it is **not streaming**. Our wrapper applies it to a sliding past window and reads the last sample. |
| c-ecHT | Osmers & Kolossa code, `f0` = calibration IAF | Repo URL is `github.com/eosmers/cecHT` per the paper, or `eikeosmers/cecHT` per the CSO. **Verify which in week 1.** Python ≥ 3.12. Licence `[UNVERIFIED — NEEDS DATA]`. |
| AR (Zrenner / phastimate) | Python port of `bnplab/phastimate` | 500-sample window @1 kHz, FIR order 128 at 8–13 Hz, edge 64, AR order 30, `aryule`, refit every call. Scaled to 500 Hz by keeping the durations fixed. |
| Fourier, ETP | Python port of `OpitzLab/CL-phase` (MIT) | AR settings p = 30, 250-sample window @500 Hz, edge 32, FIR order 128 at 8–13 Hz. ETP trains on 3 min of rest. |
| Burg-AR (2611.05374) | **v1.0 baseline** (founder decision G2-Q2, 2026-11-29). This is our reimplementation from the paper's text, because no code was released: a causal biquad band-pass, a Burg AR(p) fit to the last C·fs filtered samples, an AR forecast pad, then phase read from the padded, zero-phase-filtered window (the paper's z = 1 mode). | The paper tunes hyper-parameters by Bayesian optimisation. We **replace this with the pre-registered dev grid below**, so every method gets the same tuning protocol. Labelled "reimplementation; BO replaced by grid". |

The PLL baseline was dropped to fit the timebox.

**c-ecHT fallback `[G2-R2-9]`.** If the official c-ecHT code does not run by D2, H1a is run against **our reimplementation of c-ecHT from the paper's equations**, clearly labelled as such. H1a is not voided in that case. This is decided now, before any data is seen.

**Pre-registered tuning grids `[G2-R2-8]`.** Primary comparators get matched grid sizes (24 each). Other baselines use published settings plus small grids. Every grid is evaluated on dev subjects only.

| Method | Grid | Points |
|---|---|---|
| PHASELOCK | L {12, 16} × P {7, 9} × D {1, 2} × band {IAF±1, ±1.5, ±2}. Fixed: 2-pole band-pass, two-sample quadrature. | 24 |
| c-ecHT (H1a comparator) | band {IAF±3, ±4, ±5} × filt_order {1, 2} × window {0.125, 0.25, 0.375, 0.5} s | 24 |
| ecHT | Same grid as c-ecHT | 24 |
| phastimate-AR | window {500, 1000} samples × AR order {30, 50}. FIR 8–13 Hz, scaled to 500 Hz (§9.7). | 4 |
| Fourier (CL-phase) | window {0.25, 0.375, 0.5} s | 3 |
| ETP (CL-phase) | Published settings (3 min of training rest) | 1 |
| Burg-AR (2611.05374) | order p {30, 40, 50} × context C {1, 1.5} s × biquad band {IAF±2, IAF±3} | 12 |

**v0.4 grid extension (§14).** Dev tuning on the v0.3 grids put nearly every method's best point on a grid edge. Every grid was therefore moved past the edge it hit, keeping each method's grid size unchanged. Two dimensions cannot move further and are stated as limits rather than extended: **L ≤ 16** is the static-memory budget (§5, `PL_MAX_L`), and **filt_order = 1** is the smallest ecHT/c-ecHT filter order. A best point that again lands on an edge is reported, not chased: the grids are fixed at filing.

**Selection rule (v0.4).** For each method, the chosen point minimises the **median over the 20 dev subjects of the per-subject mean circular absolute error** in the primary cell (§9.2: S1 calibration, S3 scoring, Oz–mean(TP9,TP10), GT2, D_act = 10 ms, σ_act = 0, shared mask). Ties go to the first point in grid enumeration order. A subject with no fired triggers at a point is scored at 90°.

**Port validation.** The MATLAB originals cannot be run without MATLAB. Each Python port:
- is validated with GNU Octave on golden vectors if Octave runs the code, and is otherwise labelled **"reimplementation — not numerically validated against the original"**;
- gets unit tests on synthetic sinusoids with a known phase.

### 7.2 Equal treatment rules

1. **Same input.** Every method sees the same causal input stream: after S0 and the DC block, with no AGC, since baselines take float.
2. **Same latency compensation** (§4).
3. **Same gate.** Phase, amplitude and frequency from every method go through the same `pl_gate_step` C function.
4. **Equal tuning budget** for every method's own hyper-parameters, on dev subjects only.

### 7.3 Gate and operating points

**Shared gate (primary), redefined in v0.2 `[G2-R2-1, G2-VC-4]`.**
- **Envelope.** One causal amplitude envelope that does not depend on any method: a fixed Q15 biquad at IAF ± 2 Hz, then |·|, then EWMA.
- **Threshold.** θ_s is set **once per subject** on S1, as the median of that subject's S1 envelope. The gate is therefore open about 50% of the time.
- **Same mask for every method.** On the scored segment this produces **one open/closed mask, and it is byte-identical for every method** (asserted in T14).
- **Firing.** While the mask is open, each method fires at its own predicted target crossing, with a refractory period of 0.8 × the shared-tracker period.
- **Operating points.** "50%" means the shared mask. "100%" means the mask is all-open.
- **Yield.** Denominator is the number of GT2 alpha cycles in the scored segment. Numerator is fired triggers. Each method's realised yield is **reported, not matched**.

**Own gate (PHASELOCK, H1b and H5) — one conformal object `[G2-R2-6, G2-VC-3]`.**
- **Score and bins.** The nonconformity score is the circular error `ε = |wrap(φ̂ − φ_label)|`. Bins are 4 quantiles of the kernel's reliability statistic `s = EWMA(e²)/EWMA(y²)`, with edges fixed from S1.
- **Interval.** Mondrian ACI keeps a half-width q̂_{t,b} per bin, updated online in the kernel: `q ← q + γ(𝟙[ε > q] − α)`, with α = 0.1. This is a scalar update per labelled trigger; it is cheap and runs in integer arithmetic.
- **Fire rule.** **FIRE only if q̂_{t, b(s_t)} ≤ θ_tol.** That is, fire only when the conformal 90% error half-width for the current reliability bin is within tolerance.
- **Matched yield.** For matched-yield contrasts (H1b, H5), θ_tol is set per subject on S1 so that the own gate's S1 trigger count equals the shared gate's S1 trigger count. At that operating point the gate is **rate-controlled**, and the coverage of q̂ is a **descriptive** property, not a guarantee.
- **What coverage means.** Coverage is defined as P(ε ≤ q̂ | bin). It is reported per bin and among fired triggers. ACI gives no guarantee after selection.
- **Baselines** have no own gate. Their own-gate column reads "n/a".

**Brackets.** A random gate gives the lower bound and an oracle gate (true future amplitude) gives the upper bound. Together they show what gating alone can do.

### 7.4 Conformal procedure

- **Method.** Mondrian adaptive conformal inference (ACI; Gibbs & Candès 2021, arXiv:2106.00170), as defined in §7.3, with α = 0.1. **It is never cut** `[G2-VC-2]`.
- **Labels are delayed.** A trigger's label comes from a zero-phase estimate on data up to t + D_lab, where D_lab is the half-length of that filter. The label is only available after D_lab. **The full-record ground truth is never fed back.**
- **Sensitivity analysis.** Block conformal with 2 s blocks, calibrated on S1.
- **Reporting, per subject:** long-run miscoverage, and coverage among fired triggers only. We state plainly that ACI gives no guarantee after selection.
- **Coverage pass rule:** at least 90% of test subjects have miscoverage of 0.10 ± 0.05.

---

## 8. Ground truth

All ground truths are offline, full-record and non-causal. None uses exactly the same band as any method's causal filter. The residual overlap is stated below.

| ID | Definition | Role |
|---|---|---|
| **GT2 (primary)** | Circular mean of a 5-filter zero-phase ensemble at **7–14 Hz** (windowed FIR, least-squares FIR, Butterworth, Chebyshev, elliptic), following `phastimate_truephase`. Its circular variance flags samples where the ground truth itself is unreliable. **The primary analysis includes all samples.** Excluding the flagged samples is a secondary analysis `[G2-R2-3]`. | Primary. Fixed band, independent of the IAF. |
| GT1 | Zero-phase FIR at IAF_full ± 2 Hz, then Hilbert. | H6 |
| GT3 (shape-aware) | Cycle landmarks on a 1–40 Hz zero-phase signal: peak 0, falling zero-crossing π/2, trough π, rising zero-crossing 3π/2, linear in between. | H6 |
| GT4 | Complex Morlet wavelet, 7 cycles, at the IAF. | H6 |

*The CSO proposed GT1 as primary.* We changed this because GT1's band (IAF ± 2) can coincide with the dev-grid causal band. That is exactly the coupling Reviewer #2 flagged at Gate 1 (R2 fix 4).

**Coupling honesty `[G2-R2-2, G2-VC-7]`.** v0.1 claimed GT2 was "independent of every causal band". That was false: v0.1's GT2 used 8–13 Hz, the same band as the phastimate and CL-phase FIRs. v0.2 moves GT2 to 7–14 Hz, so **no causal method uses exactly that band.**
- Partial overlap remains. With IAF ± 3, PHASELOCK's band can span roughly 7–13.5 Hz.
- That residual coupling is quantified by H6. In particular **GT3 is band-free**, because its cycle landmarks come from a 1–40 Hz signal.

**Target phase.** φ* = π, the alpha trough.
- **Source.** IEEE Spectrum, as summarised in a Gate-1 search, reports that Elemind targets the alpha trough. The *Sci. Rep.* 2024 paper describes stimulation timed out of phase with alpha. The exact phase Elemind uses is `[UNVERIFIED — NEEDS DATA]` `[G2-VC-8]`.
- **Where the target is defined.** At **acoustic onset at the transducer**, meaning t + D_act. Buyers who define the target at the ear or at cortex are covered by sweeping D_act over {0, 10, 20} ms `[G2-VC-9]`.

---

## 9. Metrics, hypotheses and decision rules

### 9.1 Metrics

**Per subject and method:**
- the **per-subject statistic is the mean circular absolute error** of GT phase at the actuation instant relative to φ*, plus circular RMSE `[G2-R2-3]`;
- circular mean bias and circular SD, reported separately;
- realised yield;
- the **wrong-half-cycle rate**: the fraction of fired pulses with circular error > 90°.

**Across subjects.** The paired difference is summarised by the **Hodges–Lehmann estimator, with its Wilcoxon-consistent confidence bound** `[G2-R2-4]`. BCa bootstrap CIs of the median are descriptive only.

**Operating points:** shared mask ("50%") and all-open ("100%").

**Fixed in the primary cell:**
- σ_act = 0
- seed 20261129
- all samples inside the scoring window of §9.7 included

### 9.2 Co-primary hypotheses `[G2-VC-1, G2-R2-4]`

There are two co-primary hypotheses. Family-wise α = 0.05 is split by Bonferroni, so each is tested at **α = 0.025, one-sided**. Each is evaluated against a **one-sided 97.5% confidence bound**, which keeps the sidedness consistent.

**H1a — estimator.** On the 40 ds004148 test subjects, PHASELOCK has a **lower mean circular absolute error than c-ecHT**. Conditions:
- session S3
- channel Oz–mean(TP9, TP10)
- ground truth GT2 (7–14 Hz)
- D_act = 10 ms, σ_act = 0
- shared gate mask

Test: one-sided Wilcoxon signed-rank test on per-subject paired differences.

**H1b — gate.** On the same 40 subjects, using the **forehead proxy channel** Fpz–mean(TP9, TP10) or its pre-registered substitute, the PHASELOCK estimator with its **own conformal gate** has a **lower wrong-half-cycle rate** than with the **shared gate**, at matched S1 trigger count (§7.3). Same ground truth, latency and test as H1a.

**Pass rule, each hypothesis:** p < 0.025 **and** the one-sided 97.5% Hodges–Lehmann lower confidence bound (LCB) > 0.

**Result flag `[G2-VC-5]`.** The demo reads this flag; it is never set by hand.

| Flag | Condition |
|---|---|
| `WIN` | H1a passes **and** LCB ≥ 5° (the smallest effect of interest, SESOI) |
| `SMALL_WIN` | H1a passes **and** 0 < LCB < 5° |
| `TIE` | Both confidence bounds lie inside ±5° |
| `LOSS` | Upper confidence bound < 0 |
| `INCONCLUSIVE` | Anything else |

**Precedence (v0.4, founder decision 2026-11-29).** The conditions are checked in this order: `WIN`/`SMALL_WIN`, then `LOSS`, then `TIE`, then `INCONCLUSIVE`. When both the `TIE` and the `LOSS` conditions hold (both bounds inside ±SESOI and the upper bound < 0), the flag is **`LOSS`**.

H1b gets its own flag, built the same way with a SESOI of 5 percentage points of wrong-half-cycle rate.

**Power `[G2-R2-4]`.** On the dev subjects only, the SD of the paired differences is estimated. From it we compute the minimum detectable effect (MDE) for a Wilcoxon test with n = 40, α = 0.025 and power 0.8. If the MDE > SESOI, the result is reported **as underpowered for the SESOI**. This is pre-registered; the sample is not changed.

### 9.3 Secondary hypotheses

Gatekeeping `[G2-R2-5]`:
- H2–H4 are tested only if **H1a** passes.
- H5 is tested only if **H1b** passes.
- H6 is a sub-family tested only if H1a passes.
- Holm correction is applied within each family, at the α its parent passed at (0.025).

| | Hypothesis |
|---|---|
| H2 | H1a holds at 100% yield (all-open mask). |
| H3 | H1a replicates on LEMON (60 subjects). |
| H4 | H1a holds on the forehead proxy channel. |
| H5 | H1b's own-gate advantage also holds for mean circular absolute error, not only for wrong-half-cycle rate. It is interpreted against the random/oracle brackets and the GT2-variance strata, because H5 *is* the selection-bias contrast `[G2-R2-16]`. |
| H6 | H1a holds under each of **GT1, GT3 and GT4 separately**: one-sided Wilcoxon per ground truth, Holm across the three. "Same sign" is no longer the test. |

**Always reported, whatever the outcome of H1a and H1b:**
- all five baselines against each other;
- the jitter sweep;
- the latency sweep (0 / 10 / 20 ms);
- stratification by amplitude decile and by GT2 circular variance;
- results against the random and oracle gate brackets.

### 9.4 Pre-registered decision rules

- **Practical tie** if both one-sided confidence bounds lie inside ±5° (flag `TIE`). That counts as H1a failed.
- **Losing outcome (F16).** If H1a fails (and likewise H1b), we publish the negative or tie result exactly as measured. No re-tuning and no subject changes. PHASELOCK is then positioned as an open-source, leakage-free causal phase-triggering benchmark plus a deterministic fixed-point C/WASM kernel with calibrated abstention.
- **Ablation rule (F11).** Compare DCD-RLS AR against batch Yule-Walker AR at the same L and D. Yule-Walker runs on a window of the RLS effective memory 2ᴾ samples, refit at every AR step `[G2-R2-14]`. If the 95% CI lies inside ±2°, we drop any claim that DCD-RLS adds accuracy. The claim then rests only on cost and determinism.
- **"Better gating, not better phase."** If PHASELOCK's advantage disappears in the lowest amplitude tercile or under GT3, the write-up must say exactly that.

### 9.5 Ablations

Each toggles one component:
1. Forecast on/off (k = 0).
2. Conformal vs shared vs no gate.
3. Fixed point vs float64 oracle.
4. DCD-RLS vs batch Yule-Walker.
5. L × P × D grid, run on dev subjects only and reported.
6. ∠H(f̂) compensation on/off.
7. AGC on/off.
8. Blanking on/off.
9. Two-sample quadrature vs a Hilbert FIR (41 taps at fs_ar = 250 Hz) with gain correction at f̂.
10. 4-pole vs 2-pole band-pass.

### 9.6 Statistics

- Paired Wilcoxon tests with effect sizes and BCa CIs.
- Holm correction within each family.
- All subjects reported, with per-subject CSVs in `benchmarks/results/`.
- No p-values without effect sizes.

### 9.7 Operational definitions fixed before filing (v0.4)

v0.3 left these points open. The Gate 3 build had to choose them, and each is fixed here before filing. They were chosen on dev data only.

1. **Scoring window.** Every method is scored from 6.0 s after record start (the kernel warm-up, applied to all methods) to 1.0 s before record end (ground-truth edge margin).
2. **Crossing rule (S11).** With δ = (φ* − φ_act) mod 2π, a method fires at a sample iff 0 < δ ≤ dφ, where dφ is the shared-tracker phase increment per input sample. The fire offset is round(δ/dφ) input samples.
3. **Gate evaluation order.** Out-of-band dφ (FREQ) → refractory (0.8 × period) → gate closed (shared mask, or own-gate q̂ > θ_tol) → no crossing. The first failing condition is the abstain reason.
4. **Scored instant.** The ground-truth phase is read at decision sample + fire offset + round(D_tot·fs), with D_tot = D_act + D_cmp (1 sample), i.e. 12 ms at 500 Hz in the primary cell.
5. **PHASELOCK abstains.** Samples where the kernel reports WARMUP or FCAST_UNSTABLE are treated as gate-closed.
6. **Calibration.** IAF, the shared-gate threshold, the kernel's AGC seed and ridge δ, and the own-gate bin edges and θ_tol come from S1 only.
7. **Baseline port details.**
   - phastimate-AR is scaled from 1 kHz to 500 Hz with durations fixed: FIR order 64, edge 32, Hilbert window 64.
   - Fourier/CL-phase: FIR order min(3·⌊fs/8⌋, ⌊(W−1)/3⌋ − 1), so the window exceeds three times the order.
   - ETP is evaluated as a per-sample phase stream, like every other method.
   - Burg-AR: 1st-order Butterworth band-pass (one biquad); forecast pad = ahead + 0.15 s; the z = 1 zero-phase step is a backward pass of the same biquad over the forward-filtered, padded window.
8. **Own gate (H1b, H5).**
   - Label candidates come from the no-gate stream, so a blocked bin still receives labels.
   - Labels come from a 3-cycle Morlet at the IAF using data up to t + D_lab only (≈ 0.19 s).
   - ACI γ = 0.01, α = 0.1, initial q̂ = 90°, and the q̂ state is carried over from S1 into S3.
9. **MDE.** Normal approximation to the Wilcoxon test with asymptotic relative efficiency 3/π: MDE = (z₀.₉₇₅ + z₀.₈)·SD_diff / √(n·3/π). This is an approximation, labelled as such.
10. **Precondition for the test run.** The single held-out test run starts only after T9 (§3.4, as amended) passes on the frozen PHASELOCK configuration and the frozen-config hash is committed.

---

## 10. Host performance benchmarks

- **Build:** pinned compiler and flags (`-O2`, `-march=native` off), logged CPU model and git SHA.
- **Protocol:** 10 s warm-up, then ≥ 10⁶ samples of real dev EEG. Per-call `mach_absolute_time`.
- **Reported:** p50 / p95 / p99 / max µs per sample and per 10 ms block, labelled **"host: MacBook Air, <chip>"**.
- **Footprint:** `sizeof(pl_state_t)`, `size` of `libphaselock.o`, and the WASM module bytes.
- **MCU op-count table:** a static count of MAC / add / move / CORDIC per AR step, labelled `[ESTIMATED — UNVERIFIED ON SILICON]`. No µW figure anywhere.

---

## 11. Automated TDD acceptance criteria (Gate 3 exit)

Every item is a CI job that must pass.

| ID | Test |
|---|---|
| T1 | Golden vectors give committed SHA-256 outputs on C, Python and WASM: impulse, step, DC, zero, sinusoids at 8 / 10 / 12 Hz, an AM/FM chirp, and a 60 s real dev-EEG clip. |
| T2 | **Zero input:** all outputs 0, no FIRE. **Full-scale input:** saturation counters increment and nothing wraps. |
| T3 | The DC-block step response matches the analytic time constant within 1 sample. |
| T4 | The biquad is **bit-exact (zero tolerance) against a Python integer model** of the same arithmetic. Against float `sosfilt` on the quantised coefficients, the error is ≤ noise-gain × LSB over 60 s `[G2-HW-8]`. |
| T5 | Inputs are CLZ-normalised before CORDIC `[G2-HW-12]`. Max error over all 2¹⁶ angles is ≤ the bound stated in the code (measured, then frozen). |
| T6 | Phase error ≤ 5° median (pre-registered) on each of: pure sinusoids at **8, 10 and 12 Hz**, and an **FM sinusoid** (10 ± 1 Hz at 0.2 Hz), all at 20 dB SNR `[G2-HW-10]`. |
| T7 | `pl_reset` ≡ a fresh `pl_init`, and a repeated run gives the same hash. |
| T8 | Blanking freezes `w` and `R` bit-identically. The refractory period is enforced. |
| T9 | The §3.4 fidelity thresholds pass on dev data. |
| T10 | Passes `-Wall -Wextra -Wconversion -Werror`, ASan, UBSan and `-ftrapv`. A grep finds no `malloc` / `float` / `double` in `src/kernel/`. |
| T11 | `static_assert(sizeof(pl_state_t) <= 3072)`. |
| T12 | The latency benchmark runs and writes a `results/` record (§10). |
| T13 | Word-length probe: every observed max (\|R\|, \|r\|, \|e·u\|, \|(δ≫P)w\|, biquad accumulator) is **≤ its §3.3 analytic bound**, on dev data and on a full-scale stress input with `w` at the clamp. `w` clamps on ≤ 0.1% of dev updates. |
| T14 | Equal treatment: a baseline phase stream gives a byte-identical yield curve through the C gate and through the Python harness. **The shared-gate open/closed masks are byte-identical across all methods** `[G2-VC-4]`. |
| T15 | Leakage: the dev and test ID sets are disjoint. S3 / LEMON blocks 3–8 are unread before the config hash is committed (file-access audit log). No non-causal call (`filtfilt`, `resample_poly`, full-record statistics) is reachable from a causal method's code path (import-graph check). |
| T16 | Each baseline wrapper recovers a known phase on a synthetic sinusoid within a stated tolerance. ecHT's streaming wrapper matches meegkit's batch output at the window's last sample. |
| T17 | Scheduler: when dφ < dφ_min, the output is ABSTAIN with `FREQ_COLLAPSE`, and no division occurs (UBSan clean) `[G2-HW-6]`. |
| T18 | AGC: the rsqrt lookup table's max relative error is ≤ its stated bound. After a 1 s step to the rail, the AGC recovers within the stated time. The clipping rate on dev data is logged and is ≤ 0.1% `[G2-HW-7, F8]`. |
| T19 | Forecast blow-up: injecting AR weights with poles outside the unit circle produces `FCAST_UNSTABLE` ABSTAINs, and no output saturates silently `[G2-HW-9]`. |
| T20 | *(carry)* Adding 50 Hz line noise at 0 dB relative to alpha power is logged as a robustness result `[G2-HW-14]`. |

---

## 12. Schedule (2026-11-30 → 2026-12-10)

Gates 3 and 4 each still need jury review and founder sign-off.

| Day | Date | Work |
|---|---|---|
| D1 | 11-30 | Fetch scripts and checksums. Verify dataset READMEs (open items). Founder files the OSF pre-registration from §6–§9. Verify the c-ecHT repo and licence. |
| D2–D4 | 12-01 → 12-03 | Kernel built test-first (T1–T11, T13). ctypes binding. Float64 oracle. *In parallel:* baseline wrappers (T16) and the GT pipeline. |
| D5 | 12-04 | Dev-subject tuning grid. Freeze the config and commit its hash. |
| D6 | 12-05 | **Single** test-set run (ds004148 S3, then LEMON). Results written to `benchmarks/results/`. |
| D6–D7 | 12-05 → 12-06 | **Gate 3** jury and founder sign-off. |
| D7–D9 | 12-06 → 12-08 | WASM build, workbench UI (DESIGN.md), playwright and impeccable QA. |
| D9 | 12-09 | **Gate 4** jury and founder sign-off. |
| D10 | 12-10 | **v1.0 tag.** Gate 5 materials. |
| — | 12-12 | Demo Day. |

**Cut order when behind**. Revised `[G2-VC-2]`: ACI is no longer first in line.
1. LEMON (H3) moves to a post-v1.0 addendum, declared as such.
2. *(Burg-AR is no longer cuttable: it was promoted to v1.0 at G2-Q2.)*
3. UI polish beyond DESIGN.md §must-have.
4. The MCU op-count table. If kept, it is a worst-case formula in N_u, M_b, L and k `[G2-HW-16]`.

**Never cut:**
- bit-exactness and fidelity tests;
- equal latency compensation and the shared gate;
- the Mondrian ACI gate (needed for H1b);
- the Yule-Walker ablation;
- the leakage tests (T15);
- the single-shot test-set rule.

---

## 13. Open items and risks (to resolve in week 1 or carry to Gate 3)

| # | Item | Owner |
|---|---|---|
| O1 | Exact c-ecHT repo URL and licence. Does it run on our Python version? | sub-benchmark-qa |
| O2 | ds004148 EC cleaning status. LEMON data DOI and exact channel labels (check the .vhdr). | cso-neuro |
| O3 | Whether 2611.05374 used LEMON (unconfirmed by the orchestrator), and its reported error, for honest comparison. | sub-literature-scout |
| O4 | Octave availability for validating the MATLAB ports. | sub-test-runner |
| R1 | Fixed-point AR on a narrowband signal: R is ill-conditioned, `w` saturates at H, and fidelity fails. Mitigated by ridge δ, decimation D, clamp counters and a blow-up gate. | sub-dsp-kernel |
| R2 | Phase error from the forecast horizon plus band dispersion may exceed every method's accuracy at Fpz. That is still a result. | cso-neuro |
| R3 | Actuation jitter dominates (T-lat-3). It is swept, never assumed. | cto-systems |
| R4 | Eleven days covers Gates 3 and 4 with only about 1 day of slack. | orchestrator |

---

## 14. v0.4 amendment log (pre-filing, founder-approved 2026-11-29)

All changes were made with dev data only. The access log `data/access_log.jsonl` held dev-subject rows only (817 rows at the time of writing), and no test-subject or LEMON file had been opened.

| # | Change | Section | Evidence |
|---|---|---|---|
| A1 | Tuning grids moved past the edges hit on the v0.3 dev tuning, grid sizes unchanged; L ≤ 16 and filt_order ≥ 1 stated as structural limits | §7.1 | `benchmarks/results/20261129T060218Z_544505c_tune_dev/tuning_table.md` (pre-fix kernel; descriptive) |
| A2 | Selection rule: median over dev subjects of per-subject mean circular absolute error; ties to first grid point; empty subject = 90° | §7.1 | `benchmarks/run_tune.py` |
| A3 | T9 limits: p99 1° → 1.5°, forecast SNR ≥ 40 dB → amplitude SNR ≥ 30 dB; oracle defined as selecting the kernel's LUT row; pass = median over dev subjects | §3.4 | `benchmarks/results/20261129T100508Z_t9_fidelity_dev/`, kernel diagnosis (integer mirror bit-exact; float-vs-float floor) |
| A4 | Format erratum: biquad state and forecast/quadrature carry 8 extra fractional bits (int32 storage); Q24 LUT index | §3.3 | commit a9cce31; T13 bounds still pass (biquad accumulator 54 bits < 56) |
| A5 | Operational definitions 1–10 | §9.7 | `src/py/phaselock/pipeline.py`, `src/kernel/pl_gate.c`, `src/py/phaselock/baselines/`, `src/py/phaselock/conformal.py`, `src/py/phaselock/stats.py` |
| A6 | Kernel implementation details not in v0.3 (engineering, §10–§12 class): the AGC's x² term is capped at 16·p; the ridge δ is also applied as R + δI inside the DCD solve; phase_act is extrapolated per input sample between AR steps | §3 | `src/kernel/pl_agc.c`, `src/kernel/pl_ar.c`, `src/kernel/pl_kernel.c` |
| A8 | Result-flag precedence: `LOSS` before `TIE` when both hold (the v0.3 table overlapped) | §9.2 | `src/py/phaselock/stats.py::result_flag`, `tests/test_stats.py::test_flags` |
| A9 | T9 pass rule (median over the 20 dev subjects meets every limit) confirmed by the founder; frozen candidate passes, per-subject counts p99 16/20, trigger match 19/20 | §3.4 | `benchmarks/results/20261129T142938Z_t9_fidelity_dev/run.log` |
| A7 | §7.2 names the gate function `pl_gate_step` (v0.3 said `pl_gate_schedule`) | §7.2 | `src/kernel/phaselock.h` |

**Dev result that motivated A1, stated so the registration is honest.** On the v0.3 grids (pre-fix kernel), c-ecHT beat PHASELOCK on 17 of 20 dev subjects: mean paired difference −2.3°, 97.5% bounds −3.3° to −1.3°. H1a is nevertheless kept unchanged as a superiority hypothesis (founder decision 2026-11-29).
