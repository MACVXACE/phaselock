# A pre-registered test bench for causal alpha-trough triggers

**Our own method lost, and we published that.** We registered a held-out test of seven methods on OSF (osf.io/4r79m; erratum 1 submitted 2026-11-30, pending OSF approval) and ran it once, on 40 people. Our fixed-point kernel PHASELOCK ranked **5th of 7**. Against the open-source calibrated ecHT, its median paired error was **4.2° worse** (Hodges–Lehmann; 95% interval 3.5° to 5.0° worse; the difference in means is 4.7°), and it was better on only **1 of 40** subjects. Its own conformal gate also lost to a plain amplitude gate (H1b: 1.2 percentage points more wrong-half-cycle pulses, forehead proxy channel, matched calibration trigger count; 95% interval 0.4 to 2.1 points worse). The erratum corrects part of the registered fidelity justification and a confidence-bound bug; no result flag changed.

## What exists today
A test bench for methods that decide, causally, when to fire a stimulus at a target phase of the alpha rhythm (8–12 Hz). It was built by the PHASELOCK authors, who also entered and lost with their own method; two baselines are their authors' code (c-ecHT, pinned commit) or a maintained package (ecHT, meegkit); the other four are our own ports or reimplementations of published methods.
- **One shared gate and latency model for every method:** a byte-identical amplitude mask, the same latency compensation, the same offline ground truth.
- **Tuning on development subjects only**, each method on its own registered grid (1 to 24 points; ETP uses published settings), so tuning effort is not equal across methods.
- **Logged access:** every data read through the bench's API is logged; the log's SHA-256 and counts are committed (`docs/ACCESS_LOG_SNAPSHOT.json`). The held-out run refused to start without the committed frozen-configuration hash (`80db4f10…`) and an OSF ID.
- **Reference kernel:** integer-only C11 whose output is bit-identical across C, Python and WebAssembly; a browser workbench replays recorded EEG through it.

## What it measured (ds004148, 40 held-out subjects, 10 ms actuation latency)
| Rank | Method | Mean error at the trough | Yield |
|---|---|---|---|
| 1 | Burg-AR (reimplemented from the paper text) | 26.96° | 0.377 |
| 2 | c-ecHT (authors' code, pinned commit) | 27.10° | 0.395 |
| 3 | ecHT (meegkit) | 29.05° | 0.355 |
| 4 | phastimate-AR (Python port) | 31.48° | 0.361 |
| 5 | PHASELOCK (ours) | 31.78° | 0.345 |
| 6 | Fourier (Python port) | 36.17° | 0.218 |
| 7 | ETP (Python port) | 39.88° | 0.328 |

Ranks are by mean and descriptive. Ranks 1–2 and 4–5 are not statistically separable (paired 95% intervals include zero); the only registered test was PHASELOCK against c-ecHT.

Two descriptive findings:
- **Latency is expensive.** From 0 to 20 ms of actuation latency, our implementations of six published methods lose **4.0–6.7°**, about 0.2–0.34° per millisecond on average (trigger rates not matched). At 10 ms, simulated jitter of σ = 3 ms adds 1.1–2.0° across all seven methods.
- **Gating matters.** On PHASELOCK's lane at a matched trigger rate (≈ 0.34), a plain amplitude gate is **8.2° better** than random firing, and an oracle amplitude gate would gain **6.0°** more. Part of any gating gain may come from the ground-truth phase being more reliable at high amplitude.

## The ask
Send us **a recording** or **your method**, and we will build a scoring run for it next to the seven methods above, with the code and logs open. That run is **descriptive**: our datasets are public, so it is not a held-out test. There is no self-serve submission path yet (see the Gate 5 audit).

## Limits (read before citing)
- Awake, eyes-closed resting EEG from one public dataset (OpenNeuro ds004148, CC0). Open-loop replay: no stimulus, no evoked response, no stimulation artifact, amplifier saturation or blanking simulated.
- Timing is host-only (MacBook Air M2, per sample: 0.54 µs median, 0.79 µs p99, 56 µs worst observed). Not a worst-case execution time; no microcontroller and no power measurement.
- MATLAB-origin baselines are Python ports, not numerically validated against the originals. Most methods, ours included, chose settings at the edge of their tuning grids; the direction of any bias is unknown.
- A second dataset (MPI-LEMON) is a pre-declared addendum and has not been run.

**Code:** MIT licence. **Data:** ds004148 v1.0.1 (Wang et al., *Sci. Data* 2022), CC0. **Repository and contact:** https://github.com/MACVXACE/phaselock (questions and requests: https://github.com/MACVXACE/phaselock/issues).
