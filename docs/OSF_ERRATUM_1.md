# OSF Erratum 1 — PHASELOCK (osf.io/4r79m)

**Prepared:** 2026-11-30. **Submitted** by the founder as a transparent registration update on osf.io/4r79m on 2026-11-30 (approved by OSF on 2026-11-30; update page: https://osf.io/4r79m/overview). Nothing here changes a hypothesis, the frozen configuration, or any confirmatory result.

## E1. T9 justification: the float-vs-float amplitude-SNR floor was misstated

**Registered text** (SPEC v0.4 §3.4 "Why the limits moved", §14 A3): two float64 oracles that differ only by ±0.5 LSB (or 2⁻⁸ LSB) of input noise "already disagree by a p99 of about 1.0–1.1° and an amplitude SNR of 31–34 dB", with the cited evidence `benchmarks/results/20261129T100508Z_t9_fidelity_dev/`.

**Correction.** That directory did not contain these numbers, and no script producing them had been committed. They have now been reproduced by a committed script (`benchmarks/run_t9_floor.py`; results in `benchmarks/results/20261130T030155Z_t9_floor_dev/`, run on committed code at 527409e). Values are medians over the 20 development subjects, frozen configuration:

| Perturbation | p99 phase gap | Amplitude SNR |
|---|---|---|
| kernel input ±0.5 LSB | 1.00° | 56.4 dB |
| AR-stage input ±0.5 LSB | 1.13° | 53.0 dB |
| kernel input ±2⁻⁸ LSB | 0.82° | 63.6 dB |
| AR-stage input ±2⁻⁸ LSB | 0.95° | 59.9 dB |

- **The p99 statement holds** (1.0–1.1°).
- **The amplitude-SNR statement does not hold for the frozen configuration:** the float-vs-float floor is 53–64 dB, not 31–34 dB. The 31–34 dB figure corresponds to the *kernel-vs-oracle* amplitude SNR of the kernel's default configuration (median 33.9 dB, `benchmarks/results/20261129T142938Z_t9_fidelity_dev/run.log`), not to a float-vs-float floor; the float-vs-float floor of that default configuration is 35–39 dB. Neither is the frozen configuration.
- **Consequence for T9:** none for the outcome. The frozen configuration passes the registered limits (median p99 1.14° ≤ 1.5°, amplitude SNR 52.4 dB ≥ 30 dB). The 30 dB limit therefore has a wide margin and could have been set much higher. The 1.5° p99 limit sits close to the measured floor.
- **Also now committed:** the claim that "an integer mirror reproduces the kernel bit-exactly". `src/py/phaselock/intmirror.py` is bit-exact against the C kernel on all 20 development subjects for three configurations (`benchmarks/results/20261130T030155Z_t9_floor_dev/run.log`); a fast subset (20 s of one subject plus synthetic and saturation cases) runs in CI as `tests/kernel/test_intmirror.py`.

## E2. Fixed-point bound table (SPEC v0.4 §3.3)

After the +8 fractional-bit changes, the registered bound table understated or omitted three rows. The corrected bounds, measured maxima on all 20 development subjects (S1 + S3, frozen configuration; `benchmarks/results/20261130T030151Z_t13_t18_dev/`, committed code at 527409e), and full-scale stress maxima:

| Term | Bound | Dev max | Stress max |
|---|---|---|---|
| Biquad accumulator | < 2⁵⁶, now enforced by `pl_init` (Σ\|coeff\| ≤ 8.0002·2³⁰, state < 2²³) | 52 bits | 54 bits |
| Forecast accumulator | ≤ 2⁵¹ (forecasts saturated at 2²⁸ before reuse) | 37 bits | 50 bits |
| Quadrature ŷ·cos | < 2⁴⁰ (after the FCAST guard) | 36 bits | — |
| Quadrature num·csc | < 2⁴⁴ at fs_ar = 250 Hz | 36 bits | — |

On development EEG: no observed maximum exceeded its bound, there were 0 weight clamps in 9.16 M updates, and input saturation was ≤ 0.063% per record (limit 0.1%).

## E3. Confidence-bound implementation (affects reported bounds, not flags)

The Hodges–Lehmann confidence bound used one order statistic too many, which made it slightly anti-conservative. It was found in the jury review, fixed, and checked against the exact Wilcoxon test on 30,000 cases with 0 mismatches. All bounds were recomputed from the saved test outputs without re-running any method (`benchmarks/results/20261130T020530Z_edd623b_80db4f10_stats_recompute/`). **Every flag is unchanged:** H1a LOSS (97.5% bounds −5.03 / −3.50), H1b LOSS (−2.07 / −0.41).

## E4. Ablation F11 (DCD-RLS vs batch Yule-Walker): run late, exploratory

SPEC §12 lists F11 as never cut, but it was not run before the confirmatory analysis. It has now been run **on development data only, labelled exploratory** (founder decision W-1; `benchmarks/results/20261130T024929Z_d20ffb0_f11_dev_exploratory/`, clean tree). DCD-RLS was nominally 0.6–0.7° better (Hodges–Lehmann), with the 95% CI inside ±2°. By the registered rule (§9.4), **no claim is made that DCD-RLS adds accuracy.**
