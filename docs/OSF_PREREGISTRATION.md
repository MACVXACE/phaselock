# OSF Pre-registration: PHASELOCK

**Title:** Causal alpha-phase triggering with a fixed-point recursive AR forecaster and calibrated abstention: a pre-registered, equal-treatment benchmark on public resting EEG

**Prepared:** 2026-11-29

**Source:** `SPEC.md` v0.4, SHA-256 `01b008961a1f8c92f10dc3b4df23a834ca6025f4bba5fc04d8460fc20f6fec40`. Sections 6–9 below are copied verbatim from that file, followed by its §14 amendment log. Inline tags such as `[G2-R2-4]` are review-trace identifiers and can be ignored.

**Frozen configuration:** `benchmarks/configs/frozen.json`, SHA-256 `80db4f103cbd8f84efc74584e5c9bb998b21f642755e8068f99b671970a72ff7`, committed in git commit `59a9004c26a4ca33a23c6ebf45a9a68719a82a5b` (freeze commit). The frozen protocol is that file plus the repository code at that commit. The test runner refuses to open test data unless the committed hash matches and an OSF registration ID is supplied.

**Data status at the time of preparation:** no test-subject data (ds004148 test subjects, any session) and no LEMON data has been accessed. The 20 development subjects (S1 and S3, eyes-closed) were used for kernel fidelity checks and for tuning, as the protocol allows. Their S2 files were downloaded and channel-reduced but never loaded by any analysis. Every data access is recorded in a file-access audit log (§6.4, test T15).

---

## OSF template fields and where each is answered

| OSF field | Answer / location |
|---|---|
| **Hypotheses** | Two co-primary hypotheses, H1a (estimator) and H1b (gate), each one-sided at α = 0.025. Secondaries H2–H6 are gatekept. See §9.2–§9.3. |
| **Study type** | Secondary analysis of existing public EEG datasets. Observational and open-loop: no participants are recruited and no stimulation is delivered. |
| **Blinding** | The analyst has had no access to test-subject data. Test files (ds004148 test subjects S1/S2/S3; LEMON) are opened only after the configuration hash is committed, enforced by a file-access audit log (§6.4, test T15). |
| **Design** | Within-subject paired comparison of causal phase estimators and gates. The split is subject-disjoint for tuning and session-disjoint for calibration (§6.4). |
| **Sampling plan** | ds004148: all 60 subjects, randomised with seed 20261129 into 20 development and 40 test subjects. LEMON: 60 subjects drawn with the same seed (external test; may run as a pre-declared addendum, §6.2). Exclusions: data quality only, decided before any method output exists (§6.4). |
| **Sample size rationale** | Fixed by the dataset. Power (MDE) is computed from development data only and reported. If the MDE exceeds the SESOI, results are reported as underpowered (§9.2). |
| **Measured variables** | Circular absolute error of the ground-truth phase at the actuation instant relative to the trough; wrong-half-cycle rate; circular bias and SD; realised yield (§9.1). |
| **Indices** | Per-subject mean circular absolute error. Hodges–Lehmann paired difference (§9.1). |
| **Statistical models** | One-sided Wilcoxon signed-rank test with a Hodges–Lehmann confidence bound; Holm correction within families; gatekeeping (§9.2–§9.6). |
| **Inference criteria** | p < 0.025 **and** a one-sided 97.5% lower confidence bound > 0. Result flags: WIN / SMALL_WIN / TIE / LOSS / INCONCLUSIVE, with a SESOI of 5° (H1a) and 5 percentage points (H1b) (§9.2). |
| **Data exclusion** | Flat or missing channels only. Low-alpha subjects are retained and results are stratified (§6.4). |
| **Missing data** | Pre-registered channel substitutes (§6.3). Any substitute used is logged before any method runs. |
| **Exploratory analyses** | Ablations (§9.5), descriptive S2 session results, GT2-variance-flagged sample exclusion, random/oracle gate brackets, latency and jitter sweeps (§9.3 "Always reported"). |
| **Deviations** | Logged in `docs/GATE_LOG.md`. The first test run is primary; reruns happen only for a documented bug, and both results are reported (§6.4). |
| **Amendments before filing** | SPEC v0.3 → v0.4, founder-approved 2026-11-29, dev data only: extended tuning grids and selection rule (§7.1), amended kernel-fidelity limits (§3.4, engineering), operational definitions (§9.7). Full list with evidence in the appendix (SPEC §14). H1a and H1b are unchanged. |
| **Pre-declared limitations** | Awake, eyes-closed resting EEG only; no sleep onset. Replay is open-loop, with no auditory evoked response or phase reset. No MCU timing or power measurements. Baselines originally written in MATLAB are Python reimplementations that have not been validated against the originals (no MATLAB/Octave available). The Burg-AR method is reimplemented from paper text, with Bayesian optimisation replaced by a grid search. |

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

## Appendix — 14. v0.4 amendment log (pre-filing, founder-approved 2026-11-29)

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

