# Gate 1: C-Suite debate and three candidates

Date: 2026-11-29. Status: input to the Adversarial Jury. Nothing here is a measured result. Every number either cites a public source, follows from arithmetic shown inline, or is tagged `[UNVERIFIED — NEEDS DATA]`.

**How the debate was run.** The six C-Suite and scout roles (`.claude/agents/`) were played in sequence by a single orchestrator in one context. They were not independent processes. The jury, in contrast, ran as three separate read-only agents. Read the debate as a structured design review, not as six independent opinions.

---

## 0. Grounding: what the founder has already shown (read from the repos)

| Asset | What it actually established | Implication for this Iterate |
|---|---|---|
| `dcd-rls-eeg` | The Q15/Q30 ridge DCD-RLS matches float64 ridge RLS to within 0.04 dB at P ≥ 9. On 23 real PhysioNet motion-artifact records, pre-registered P1 **failed**: −2.116 dB vs NLMS, 95% CI [−2.535, −1.971], with DCD ahead on 1/23 records. | Fixed-point RLS engineering is a proven asset. "RLS beats NLMS for artifact removal" is not, so the pitch must not lean on it. Do not repeat that benchmark. |
| `confbci` | Conformal sets on Liu2024 (50 acute stroke patients). Decoding is near chance and the predictor abstains on about 60% of trials. Re-centering raises worst-decile coverage from 0.50 to 0.64. | Calibrated abstention is a proven asset. Cross-subject MI on stroke patients is a weak base for a showcase number. |
| `stroke_rehab_bci` | LOSO CSP / Riemannian / RPA pipelines on Liu2024. | MI decoding infrastructure already exists. |
| `openbdn` | A numerical EQS-HBC baseband channel with an NLMS equaliser. It models no electrode or tissue physics, by its own README. | Any HBC candidate would rest on a simulated channel. |
| `bdn04-digital-twin` | A 2-state Kalman observer on synthetic MEA signals. | Not relevant to a real-data showcase. |

**Lesson from the TKS Learn article:** pick one bottleneck. Each candidate below is scored partly on how well it resists domain cramming.

---

## 1. Literature scout: verified anchors

| Item | Source | What I could verify |
|---|---|---|
| ecHT, a real-time phase estimator | Schreglmann et al., *Nat. Commun.* 12:363 (2021) | Phase-locked cerebellar stimulation for essential tremor. A Python implementation exists in `meegkit` (`meegkit.phase.ECHT`). |
| ecHT endpoint-error calibration | Osmers & Kolossa, arXiv:2601.13962 (Jan 2026) | Closed-form endpoint error and a calibrated c-ecHT with near-zero mean phase error (from the abstract). |
| Real-time phase method comparison | Liufu et al., *J. Neural Eng.* (Oct 2025); bioRxiv 10.1101/2024.08.24.609522 | ecHT vs HT vs phase mapping on rodent theta, human alpha and tremor. A citing paper says ecHT was the most accurate. Exact numbers `[UNVERIFIED — NEEDS DATA]` because the full text was not read. |
| ETP vs Fourier vs AR phase prediction | Shirinpour et al., *J. Neural Eng.* (2020), doi:10.1088/1741-2552/ab9dba | Open code for all three methods. Also evaluates how SNR affects accuracy. |
| μ-phase-triggered TMS | Zrenner et al., *Brain Stimulation* (2018), as described by citing papers | Real-time μ-phase-triggered TMS. The AR-forecast detail is `[UNVERIFIED — NEEDS DATA]` until checked in the primary source. |
| Commercial phase-locked stimulation | Elemind (MIT News, 2024-09-25; IEEE Spectrum; *Sci. Rep.* 2024, doi:10.1038/s41598-024-63385-1) | A headband plays pink-noise bursts locked to alpha phase (7.5–12.5 Hz) through bone conduction. Sold as a **general wellness product, not FDA-cleared** (its own app listing; Sleep Review). |
| Multi-session MI dataset | Stieger, Engel & He, *Sci. Data* 8:98 (2021), doi:10.1038/s41597-021-00883-1 | 62 participants, 598 sessions, up to 11 sessions each, 64-channel EEG, CC BY 4.0, on figshare. |
| Alignment for cross-session/subject MI | He & Wu, Euclidean Alignment (arXiv:1808.05464; IEEE TBME 2020); Zanini et al., Riemannian re-centering (IEEE TBME 2018) | Both are well established and heavily cited, so the area is crowded. |
| EQS-HBC power | Maity et al., "Sub-µWRComm", *IEEE JSSC* 56(3), 2021 | 415 nW total at 1–10 kb/s, 65 nm. A separate broadband HBC transceiver reaches 6.3 pJ/bit at 30 Mb/s. Do not mix the two figures. |
| Up-state CLAS open human dataset | none found | No public human slow-oscillation CLAS dataset was confirmed. |

---

## 2. Candidates

### Candidate A: PHASELOCK, a fixed-point causal phase forecaster with calibrated trigger abstention for closed-loop neuromodulation

**Bottleneck (one sentence).** Closed-loop neuromodulation must fire at a target phase of a 1–30 Hz brain rhythm, but causal estimators lose accuracy at low SNR, during frequency drift and during amplitude dropouts, and every millisecond of loop latency costs phase error.

**Why the latency matters, from arithmetic.** At 10 Hz, 1 ms of latency equals 3.6° of phase. A 10 ms loop therefore costs 36° unless the estimator forecasts ahead. At 20 Hz (beta) the same loop costs 72°.

**Why now.** Phase-locked stimulation already ships as a consumer product (Elemind, 2024). Peer-reviewed benchmarks of real-time phase estimators are recent and still moving: Liufu 2025 and a calibrated ecHT in Jan 2026. TMS-EEG phase triggering is an active clinical-research workflow (Zrenner 2018; Shirinpour 2020).

**Founder leverage.** This combines both proven assets without rerunning either benchmark:
1. The fixed-point DCD-RLS engine (dcd-rls-eeg), repurposed as a recursive AR predictor or adaptive line enhancer. Its job is forward prediction of a narrowband rhythm, not artifact cancellation.
2. Calibrated abstention (confbci), repurposed as "fire only when the predicted phase-error interval is narrower than the tolerance".

**Architecture.**
```
 EEG ch(s) ─► spatial pick/Laplacian ─► causal band-pass (IIR, Q15)
            ─► recursive AR predictor (DCD-RLS, Q15/Q31, order P) ─► k-step forecast
            ─► analytic phase/amp of forecast window (ecHT-style, fixed-point)
            ─► reliability gate: conformal interval on |phase error|, amplitude floor
            ─► TRIGGER(t + latency) | ABSTAIN
 one C11 kernel, caller-owned state struct, no heap; Python (cffi) + WASM bindings
```

**Primary metric (to be pre-registered at Gate 2).** Circular absolute error of the triggered phase against an offline non-causal ground truth (zero-phase FIR + Hilbert on the full record). It is reported as an **accuracy–yield curve**: error at matched trigger rate, scored per subject across subjects.

**Baselines.** ecHT (`meegkit`), calibrated c-ecHT, ETP, the Fourier and AR methods from Shirinpour's open code, and a PLL. Every baseline runs under the same latency budget.

**Datasets (real, public).**
- PhysioNet EEG Motor Movement/Imagery: 109 subjects with eyes-open and eyes-closed baselines. Counts are as I recall them and must be checked against the descriptor at Gate 2 `[UNVERIFIED — NEEDS DATA]`.
- MPI LEMON resting EEG (Babayan et al., *Sci. Data* 2019) `[UNVERIFIED — NEEDS DATA]`.
- Sleep-EDF Expanded for slow oscillations and delta, which may provide two nights per subject for a cross-session test `[UNVERIFIED — NEEDS DATA]`.
- Splits: calibration and conformal fitting on subject or session A, testing on held-out subjects or sessions.

**Compute budget sketch (CTO, unmeasured).** *Erratum, added after jury review:* the version the jury reviewed said "Order-P … 4P multiplies". That conflated two different quantities. In dcd-rls-eeg, P is the forgetting-factor exponent, λ = 1−2^−P (`main.tex:46`). Filter order is the tap count L. Corrected: about 4L multiplies per sample plus up to about 248 additions/comparisons per sample at L = 16 (`main.tex:53`). Peak word lengths were 35 bits for **R**, so the accumulators must be int64. Total cost is a few hundred multiply-accumulates per sample per channel at fs ≤ 500 Hz, which is well inside a Cortex-M4 class MCU. Cycles, RAM and power are all `[UNVERIFIED — NEEDS DATA]` until measured.

**3–4 week roadmap.**
- W1: SPEC with pre-registration. Ground-truth pipeline. Baselines wrapped and reproduced against their papers where possible.
- W2: C kernel built test-first (bit-exact against float64). Python bindings. Cross-compile for Cortex-M4F and report static size and cycles if a board exists.
- W3: Conformal gate. Full benchmark across datasets. Ablations (no forecast, no gate, float vs fixed, order P).
- W4: WASM live workbench (polar phase-error histogram, accuracy–yield curve, live trigger raster on replayed real EEG). Demo rehearsal.

**Targets.** Elemind (Head of Algorithms / VP Engineering). TMS-EEG closed-loop vendors and labs: sync2brain (the bossdevice) `[UNVERIFIED — NEEDS DATA]`, Neuroelectrics `[UNVERIFIED — NEEDS DATA]`, Magstim/MagVenture research divisions `[UNVERIFIED — NEEDS DATA]`. Sleep CLAS groups.

**Demo Day (60 s).** Replay a held-out subject's real EEG. Show live traces with our triggers next to ecHT's on a polar error dial. Then slide the latency budget from 0 to 20 ms: the baseline error grows by 3.6°/ms while the forecaster holds, or it doesn't, and we show whichever happens. Finish on the accuracy–yield curve with its CI and a byte or cycle count.

**Main risks.** (1) The AR forecaster may not beat ecHT. DCD-RLS already lost once to a simpler method, so the gate must be ablated separately to show where any gain comes from. (2) Without an MCU board, the "edge" claim is static analysis only. (3) Ground truth from offline Hilbert is the field standard but debatable for non-sinusoidal waveforms.

---

### Candidate B: DRIFTGUARD, streaming fixed-point Riemannian re-centering with drift detection for calibration-light multi-session MI-BCI

**Bottleneck.** MI decoders degrade across sessions because of electrode re-placement, impedance drift and user learning, so re-calibration is required at every session.

**Why now.** Large multi-session data now exists (Stieger 2021: 598 sessions), and 2025 work on continual fine-tuning uses it (arXiv:2502.06828).

**Founder leverage.** Extends the re-centering and abstention in confbci and stroke_rehab_bci into a streaming fixed-point kernel.

**Architecture.**
```
 EEG ─► band-pass ─► recursive covariance (fixed-point, forgetting factor)
     ─► online re-centering (recursive geometric-mean approx)
     ─► tangent-space linear / MDM decoder
     ─► drift statistic (Riemannian distance to reference) ─► re-center | abstain
```

**Datasets.** Stieger2021 (verified), Lee2019 MI (54 subjects, 2 sessions) `[UNVERIFIED — NEEDS DATA]`, BNCI2014_001 (2 sessions), Liu2024.

**Metric.** Session-k accuracy with zero labelled trials from session k, compared with EA, RA and RPA, and no-adaptation baselines, across subjects.

**Roadmap.** W1 spec and baselines. W2 fixed-point covariance and matrix square root / inverse-square-root kernels (the hard numerical part). W3 benchmark and ablations. W4 UI.

**Targets.** g.tec, BCI research-device vendors, and stroke-rehab BCI companies, all `[UNVERIFIED — NEEDS DATA]`.

**Demo.** A session-by-session accuracy strip for one held-out user, with and without DRIFTGUARD, and a live drift meter.

**Main risks.** The field is crowded: EA, RA, RPA and online variants already exist, so novelty is mostly a fixed-point implementation. It also partly rewrites confbci's re-centering. The MI effect sizes are modest, and Stieger's task is continuous cursor control, which complicates trial-wise evaluation.

---

### Candidate C: BODYLINK, task-aware on-node neural feature coding for sub-10 kb/s EQS-HBC uplinks

**Bottleneck.** The radio dominates power in multi-node wearable EEG. EQS-HBC reaches 415 nW, but only at 1–10 kb/s (Maity, JSSC 2021). Raw 8-channel EEG at 250 Hz × 16 bit is 32 kb/s (arithmetic), which is 3.2–32× more than that link carries.

**Founder leverage.** OpenBDN's channel model, fixed-point DSP, and the MI and decoding pipelines.

**Architecture.** On-node fixed-point feature extraction (band power or covariance) feeds a quantiser, an entropy coder and a rate controller. The coded stream crosses a simulated HBC channel (OpenBDN) to a hub decoder. Output is a Pareto curve of decoding accuracy against bits per second.

**Datasets.** Real EEG for decoding (MOABB MI, Sleep-EDF). The channel is simulated.

**Roadmap.** W1 spec. W2 feature coder. W3 rate–accuracy benchmark. W4 UI.

**Targets.** HBC start-ups such as Ixana `[UNVERIFIED — NEEDS DATA]` and wearable-EEG makers.

**Demo.** A slider sets the link budget in kb/s, and the accuracy curve and a node power estimate update live.

**Main risks.** The channel and power figures are simulated or quoted, not measured, and no HBC hardware is available. Feature compression for EEG is well studied. It combines two domains (HBC plus decoding), which is the cramming the founder wants to avoid. The buyer market is pre-commercial.

---

## 3. C-Suite debate (condensed)

**CEO.** A is the only candidate with a shipping consumer product (Elemind) and an active clinical-research workflow (TMS-EEG) that buy exactly this capability, and its key number is easy to explain: "degrees of phase error at a given trigger rate." B asks a VP to care about a 3–5 point accuracy gain in a crowded subfield. C is a two-domain story, the cramming problem again. **Ranking: A > B > C.** Strongest argument against A: if ecHT already does nearly as well, "slightly better phase" isn't a company.

**CSO.** A has a ground truth defined independently of the method, lots of public resting and sleep EEG, and a per-subject metric suited to Wilcoxon tests. Its weakness is that offline-Hilbert ground truth is biased for non-sinusoidal rhythms (mu is arch-shaped), so a waveform-shape sensitivity analysis should be added. B is statistically clean but its effect sizes are small. C's channel is simulated. **A > B > C.**

**CTO.** A fits under 10 ms as a single-channel, O(P)-per-sample kernel with no matrix inversion, so its latency budget is the actual research question. B needs fixed-point matrix square roots and logs, which is real systems depth but risky in 3–4 weeks. C needs no hard real-time loop. **A > B > C**, conditional on obtaining an MCU board so cycles and power are measured rather than estimated.

**CFO.** A's buyer has a clear pain point and a wellness regulatory path exists (Elemind sells as general wellness, sourced). Clinical TMS triggering would follow a different, device-specific pathway `[UNVERIFIED — NEEDS DATA]`. The sellable unit is an evaluation license for the kernel plus a benchmark harness. B's buyers are research-device vendors with thin margins `[UNVERIFIED — NEEDS DATA]`. C has no near-term buyer. **A > B > C.**

**CXO (design).** A produces the best 60-second demo: a polar dial, a trigger raster and a latency slider, where one number lands visibly. B is a strip of bar charts. C is a slider over a curve. **A > B > C.**

**Dissent recorded.** The CTO notes that B's fixed-point Riemannian kernel would be the more defensible engineering artifact if it were finished, though it is the riskiest to finish. The CEO notes that A depends on a result the team does not yet have, and that its pitch must survive the forecaster losing. In that case the conformal gate and the latency analysis remain the deliverable.

**Provisional C-Suite ranking:** A (PHASELOCK) > B (DRIFTGUARD) > C (BODYLINK). The jury result follows.
