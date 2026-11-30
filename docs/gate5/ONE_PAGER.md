# A pre-registered test bench for causal alpha-trough triggers

**Our own method lost, and we published that.** On a single held-out test of 40 people (pre-registered on OSF, osf.io/4r79m), our fixed-point kernel PHASELOCK was **4.2° worse** than the open-source calibrated ecHT (95% interval, one-sided 97.5% bounds: 3.5° to 5.0° worse) and ranked **5th of 7** methods. Its own conformal gate was also worse than a plain amplitude gate. An erratum correcting part of the registered fidelity justification and a confidence-bound bug (no result flag changed) has been **submitted to OSF, pending approval** (2026-11-30).

## What we offer
**An independent, frozen evaluation harness** for any method that decides, causally, when to fire a stimulus at a target phase of the alpha rhythm (8–12 Hz).
- **Same treatment for every method:** one shared amplitude gate (byte-identical mask), the same tuning budget on development subjects, the same latency model, one held-out scoring pass.
- **Leakage-locked:** frozen-configuration hash (SHA-256 `80db4f10…`), every data-file access logged, held-out run gated on the OSF ID.
- **Reported as measured:** circular trigger-phase error against an offline ground truth, realised trigger rate (yield), wrong-half-cycle rate, latency and jitter costs. Losses are reported as losses.
- **Reference kernel:** deterministic integer-only C11, bit-identical across C, Python and WebAssembly; a live browser workbench replays recorded EEG through it.

## What the harness has measured so far (ds004148, 40 held-out subjects, 10 ms actuation latency)
| Rank | Method | Mean error at the trough | Yield |
|---|---|---|---|
| 1 | Burg-AR (reimplemented from the paper text) | 26.96° | 0.377 |
| 2 | c-ecHT (authors' code, pinned commit) | 27.10° | 0.395 |
| 3 | ecHT (meegkit) | 29.05° | 0.355 |
| 4 | phastimate-AR (Python port) | 31.48° | 0.361 |
| 5 | PHASELOCK (ours) | 31.78° | 0.345 |
| 6 | Fourier (Python port) | 36.17° | 0.218 |
| 7 | ETP (Python port) | 39.88° | 0.328 |

Two findings that do not depend on which estimator wins:
- **Latency is expensive.** From 0 to 20 ms of actuation latency, the six baselines lose **4.0–6.7°** (trigger rates not matched). Actuation jitter of σ = 3 ms adds 1.1–2.0°.
- **Gating matters about as much as the estimator.** At the same trigger rate (PHASELOCK lane), a plain amplitude gate is **8.2° better** than random firing, a gate that knew the true future amplitude would gain **6.0°** more, and the top three estimators are within **2.1°** of each other.

## The ask
Send us **one recorded session** or **your trigger implementation**. We score it on the frozen harness and send you the full report. The result is yours to publish or not. *(Which data a submitted method is scored on is set out in each brief; the 40-subject held-out set has been used once and is not reused for new confirmatory claims.)*

## Limits (read before citing)
- Awake, eyes-closed resting EEG from one public dataset (OpenNeuro ds004148, CC0). Open-loop replay: no stimulus, no evoked response, no stimulation artifact or blanking simulated.
- Timing is host-only (MacBook Air M2: 0.54 µs median per sample). No microcontroller and no power measurement.
- MATLAB-origin baselines are Python ports, not numerically validated against the originals. Most methods, ours included, chose settings at the edge of their tuning grids; the direction of any bias is unknown.
- A second dataset (MPI-LEMON) is a pre-declared addendum and has not been run.

**Code:** MIT licence. **Data:** ds004148 v1.0.1 (Wang et al., *Sci. Data* 2022), CC0. **Contact:** `[UNVERIFIED — NEEDS DATA: founder to supply contact line and repository URL]`.
