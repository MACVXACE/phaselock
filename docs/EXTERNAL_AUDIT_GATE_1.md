# External Audit Packet: Gate 1 (Wedge Selection)

**Date:** 2026-11-29
**Status:** Awaiting founder answers and approval. Gate 2 has not started.
**Purpose:** A self-contained packet that a second model or human can audit without access to the original conversation.
**Full debate and candidate specs:** `docs/gate1/CANDIDATES.md`
**Agent definitions:** `.claude/agents/*.md`
**Workflow rules:** `CLAUDE.md`

---

## 1. What was done

1. **Created 13 subagents** in `.claude/agents/` and a project `CLAUDE.md`.
   - Each agent file has `name`, `description`, `tools` and `model` frontmatter, checked by parsing each file with PyYAML.
   - The three jurors have only `Read, Grep, Glob`. No juror has `Write`, `Edit` or `Bash`.
   - Model routing:
     - opus: 4 executives (CEO, CTO, CSO, CFO) and 3 jurors
     - sonnet: design director, scout, 3 builders
     - haiku: test runner
2. **Read the founder's prior repos** and quoted their actual outcomes (§2).
3. **Ran the C-Suite and scout debate.** All six roles were played in sequence by one orchestrator, so they are not independent. It produced three candidates.
4. **Ran the jury** as three separate read-only agents, each loading its own persona file. They did not see each other's output.
5. **Corrected one error the jury found** (§6) without changing the scores, which are reported as given.

**Disclosure on agent loading.** The jury could not run as the named `.claude/agents` types because those files are loaded only when a session starts. Each juror ran as a read-only Explore agent on opus with this instruction: "Read your persona file and adopt it exactly." The named types are now registered and will be used from Gate 2.

## 2. Grounding: prior assets as they actually stand

- **dcd-rls-eeg.** The fixed-point ridge DCD-RLS matches float64 to within 0.04 dB. Its pre-registered real-data test P1 **failed** against NLMS: −2.116 dB, 95% CI [−2.535, −1.971].
  - Implication: fixed-point RLS engineering is an asset; "RLS beats NLMS" is not a claim we can make.
- **confbci.** On Liu2024 (50 acute stroke patients), cross-subject decoding is near chance and the predictor abstains on about 60% of trials. Worst-decile coverage rises from 0.50 to 0.64 with re-centering.
  - Implication: calibrated abstention is an asset; MI-on-stroke is a weak base for a headline number.
- **openbdn.** A numerical EQS-HBC channel only. Its own README says it models no tissue or electrode physics.

## 3. The three candidates

| | Candidate | Bottleneck | Core idea |
|---|---|---|---|
| A | **PHASELOCK** | Causal phase estimation for closed-loop neuromodulation degrades at low SNR, under frequency drift and with loop latency. At 10 Hz, 1 ms of latency = 3.6° of phase error. | Fixed-point DCD-RLS AR forecaster, analytic phase, and a conformal "fire or abstain" gate in one C11 kernel with Python and WASM bindings. Benchmarked against ecHT, c-ecHT, ETP, AR and PLL on public resting and sleep EEG. |
| B | **DRIFTGUARD** | MI decoders degrade from session to session. | Streaming fixed-point Riemannian re-centering plus drift detection, on Stieger2021 (62 subjects, 598 sessions) and others. |
| C | **BODYLINK** | Raw EEG at 32 kb/s (8 ch × 250 Hz × 16 bit) exceeds the 1–10 kb/s of the 415 nW EQS-HBC node (Maity, JSSC 2021). | Task-aware on-node feature coding over a simulated HBC channel. |

## 4. Jury scorecards (1–10)

Scores are listed in juror order: **Hardware / Reviewer #2 / VC**.

| Dimension | A: PHASELOCK | B: DRIFTGUARD | C: BODYLINK |
|---|---|---|---|
| Biophysical & algorithmic depth | 8 / 7 / 7 | 6 / 6 / 6 | 4 / 4 / 4 |
| Systems / hardware realism | 5 / 5 / 5 | 6 / 6 / 6 | 3 / 3 / 2 |
| Defensibility ("not a weekend build") | 6 / 6 / 4 | 4 / 4 / 5 | 3 / 3 / 3 |
| Feasibility in 3–4 weeks on a MacBook Air | 7 / 7 / 7 | 3 / 4 / 4 | 6 / 7 / 6 |
| Industry outreach & Demo Day impact | 8 / 7 / 8 | 4 / 4 / 3 | 3 / 3 / 3 |
| **Total out of 50** | **34 / 32 / 31 (mean 32.3)** | **23 / 24 / 24 (mean 23.7)** | **19 / 20 / 18 (mean 19.0)** |
| **Verdicts** | **CONDITIONAL PASS ×3** | **REJECT ×3** | **REJECT ×3** |

All three jurors agree on the two weakest dimensions for A:
- **Systems realism (5).** There is no MCU board, so every cycle, memory and power figure is still an estimate.
- **Defensibility (4–6).** "Slightly better phase than ecHT" is something an incumbent could build in a weekend. The defensible part is the bit-exact fixed-point kernel, with worst-case bounds and calibrated abstention under non-stationarity.

### Key quotes from the jurors

- **Hardware:** "Can the int64-accumulator DCD-RLS AR forecaster beat c-ecHT on held-out subjects? It has to do so within one end-to-end delay budget measured worst-case on a real Cortex-M4F, at matched trigger yield, with per-subject conformal coverage under non-exchangeable streaming. That budget must include causal filter group delay, acquisition, compute and actuation."
- **Reviewer #2, on the main trap:** "Selection bias in the accuracy–yield curve. The gate fires during high-amplitude bursts, and that is exactly where offline-Hilbert ground truth is most sinusoidal and most reliable. So a gated method beats an ungated ecHT even if its estimator is no better."
- **VC, on the number that would earn a call:** "Median circular trigger-phase error at 10 ms loop latency and matched 50% yield on held-out subjects: PHASELOCK X° [95% CI] vs latency-compensated, amplitude-gated ecHT Y°, with a measured on-MCU cycle count. A gap of about 10° or more with a CI excluding zero, holding in the majority of subjects, earns a call. 2° does not."
- **VC, on what makes them walk away:** "The gain disappears once ecHT gets the same latency compensation and gate. Coverage collapses below nominal. Host timing presented as MCU timing."

The full verdict texts are reproduced in Appendix A.

## 5. Final ranked recommendation

1. **A (PHASELOCK): advance**, contingent on the consolidated fix list below. Each item becomes a pre-registered clause in SPEC.md before any data is touched.
2. **B (DRIFTGUARD): reject as the showcase.** Kept as a fallback if A turns out to be infeasible.
3. **C (BODYLINK): reject.** It cannot be fixed within this Iterate.

### Consolidated fix list for A (becomes the Gate 2 entry criteria)

**Kernel and hardware**

| # | Fix | Raised by |
|---|---|---|
| F1 | Fix the P (forgetting exponent) vs L (taps) confusion. Re-derive the cost: ~4L multiplies + ~248 additions/comparisons at L = 16. *Erratum applied in CANDIDATES.md; full cost table due in SPEC.* | Hardware, Reviewer #2 |
| F2 | State the word length of every state variable. Use int64 accumulators where the prior paper observed peaks above 31 bits (R: 35 bits). | Hardware |
| F3 | End-to-end latency budget: causal filter group delay + acquisition + compute + actuation. The forecast horizon must cover all of it. Sampling-limited timing resolution goes into the error budget. | Hardware |
| F8 | Causal input scaling / AGC (the prior Stage 3 used a per-record percentile). Measure the clipping rate and saturation recovery. | Hardware |
| F9 | Worst-case cycles and jitter measured on a real Cortex-M4F with the DWT cycle counter. atan2 via CORDIC or a lookup table, with its error stated. Power = datasheet µA/MHz × measured cycles, otherwise "unmeasured". | Hardware, VC |
| F12 | Re-establish fixed-point vs float64 fidelity for the new k-step-prediction task. The 0.04 dB result does not carry over. | Reviewer #2 |

**Evaluation design**

| # | Fix | Raised by |
|---|---|---|
| F4 | Every baseline gets the same latency compensation (advance the phase by 2π·f̂·latency from its own causal frequency estimate). | VC |
| F5 | Every baseline gets the same gate, swept to matched trigger yield. Primary contrast: estimator vs estimator under an identical gate. | VC, Reviewer #2 |
| F6 | Conformal under non-exchangeability: block or adaptive (ACI-style) conformal with a circular nonconformity score. Report empirical coverage for every subject. | All three |
| F7 | Ground truth independent of the method: a band different from the causal band; at least 3 ground-truth definitions including a waveform-shape-aware one; individual alpha frequency estimated only on calibration data. | Reviewer #2, Hardware, VC |
| F10 | Verify the dataset descriptors: sampling rates (EEGMMI may be 160 Hz, i.e. 6.25 ms/sample = 22.5° at 10 Hz), baseline durations, and minutes of supra-threshold rhythm per subject. Prefer high-fs, long-recording datasets. | All three |
| F11 | Ablations: RLS-AR vs batch Yule–Walker AR at the same order and refit cadence (if they tie, drop DCD-RLS); forecast on/off; gate on/off; fixed vs float; order vs memory. | Reviewer #2 |
| F13 | Statistics: per-subject paired Wilcoxon, effect sizes, bootstrap CIs, Holm correction across cells; mean bias and circular SD reported separately. | Reviewer #2 |
| F17 | Verify that `meegkit.phase.ECHT` and Shirinpour's code exist and run, and record their versions. | Reviewer #2 |

**Claims and pitch**

| # | Fix | Raised by |
|---|---|---|
| F14 | Label the demo "replayed open-loop EEG". Simulate post-trigger blanking. Make no closed-loop claim. | Hardware, Reviewer #2 |
| F15 | Source every named buyer title, or tag it `[UNVERIFIED]`. | VC |
| F16 | Pre-register the losing outcome. If the forecaster ties gated c-ecHT, the deliverable is the calibrated latency–accuracy–yield benchmark plus a deterministic fixed-point kernel, and the failure is reported as a failure. | VC, Hardware |

## 6. Errors found and corrected in this gate

- **P vs L confusion (my error).** CANDIDATES.md said "order-P … 4P multiplies". In dcd-rls-eeg, λ = 1−2^−P (`main.tex:46`), so P is the forgetting exponent, not the filter order. Erratum added. Scores are left as the jury gave them.
- **YAML truncation (my error).** `jury-reviewer-two.md` had an unquoted `#2` in its description, which YAML parsed as a comment and cut off. The description is now quoted and re-parsed.
- **Juror misreading.** The VC juror wrote of "the dcd-rls-eeg pattern: a pre-registered failure that the pitch then reframes". The preprint reports P1 as a failure in its abstract, so this misreads the record. Their underlying point stands: do not reframe failures.

## 7. Explicit assumptions

1. The founder has a MacBook Air (Apple Silicon) and no MCU board. All edge figures stay `[UNVERIFIED]` until one is obtained (see Q2).
2. The kernel is C11, because that matches the prior fixed-point work. Rust is not chosen unless the founder asks for it.
3. Only public, de-identified datasets are used. No IRB-governed human testing in this Iterate.
4. "Real-time" in the demo means replay of recorded EEG through the compiled kernel at its real sample rate. It is open-loop.
5. These claims come from the literature scan and are not independently verified at the primary source:
   - Liufu 2025 ranking (citing paper only; full text not read)
   - Osmers & Kolossa 2026 c-ecHT (abstract only)
   - Zrenner 2018 AR detail (citing papers only)
6. These figures are unverified:
   - EEGMMI, LEMON and Sleep-EDF subject counts, sampling rates and durations
   - the existence and roles of sync2brain, Neuroelectrics, Magstim/MagVenture and Ixana
7. Elemind is a general-wellness product, not FDA-cleared, per its own app listing and Sleep Review. The FDA databases were not checked directly.
8. Timeline: 3–4 weeks at roughly full-time effort. Unconfirmed (see Q4).

## 8. Five clarifying questions for the founder

1. **Wedge and first rhythm.** Do you approve PHASELOCK? If so, which target first?
   - **(a) Alpha 8–12 Hz, sleep-onset/wellness (Elemind-type).** Recommended: abundant resting data, and a buyer and regulatory path that are already sourced.
   - **(b) Mu, TMS-EEG triggering.** Stronger clinical-research pull, but data at 1 kHz or above and no stimulation artifacts in replay.
   - **(c) Slow oscillations, sleep closed-loop auditory stimulation (CLAS).** No open human CLAS dataset was found.
2. **Hardware.** Can you obtain a Cortex-M4F board (e.g. an STM32 Nucleo-F4) by the end of week 2? If not, the jury requires every cycle, memory and power claim to be removed from the demo.
3. **Losing outcome.** Do you accept pre-registering F16? If the forecaster does not beat equally gated, latency-compensated c-ecHT, we report that publicly. The pitch then rests on the benchmark, the kernel and the gate.
4. **Time box.** What is the Demo Day date, and how many hours a week can you commit? Is the target 3 or 4 weeks?
5. **Access and venue.** Do you have any real contacts or lab access (Elemind, a TMS-EEG lab, a sleep lab) that could run the kernel on a live amplifier? Separately, is a paper (e.g. JNE or TBME) a goal? If so, we register the hypotheses on OSF before the benchmark runs.

---

## Appendix A: Full jury verdicts (verbatim)

### A.1 jury-hardware-principal

**Candidate A (PHASELOCK): CONDITIONAL PASS — FIX LIST**

| Dimension | Score | Justification |
|---|---|---|
| Depth | 8 | Phase forecasting under latency is a real problem, but the latency arithmetic omits filter group delay. |
| Systems | 5 | The compute sketch misreads the prior paper, ignores the word-length evidence, and has no board. |
| Defensibility | 6 | ecHT, c-ecHT, ETP and AR already exist. The moat is the fixed-point kernel with worst-case bounds and the gate, not "better phase". |
| Feasibility | 7 | Single-channel O(L), but W2 is overloaded with TDD, bindings and cross-compile. |
| Impact | 8 | The polar error dial plus latency slider is a strong 60 s demo. |

Fixes:
1. P is the forgetting exponent λ = 1−2^−P, not the order. The cost is in taps L (4L). The sketch omits up to 248 additions/comparisons.
2. R peaks at 35 bits and r at 31–32 bits, so int64 accumulators are needed and their cost must be budgeted.
3. A narrow causal IIR alpha band-pass has a group delay of roughly tens of ms (estimate). Budget filter delay + acquisition + compute + actuation.
4. Stage 3 of the prior paper used a non-causal per-record 99.9th-percentile scaling. Use causal AGC and measure clipping and recovery.
5. DCD iterations go up to N_u×M_b = 64 and the k-step forecast costs L·k MACs. atan2 needs CORDIC or a LUT with stated error. Measure worst-case cycles and jitter on a real M4F with DWT. Power = datasheet µA/MHz × measured cycles.
6. EEGMMI may be 160 Hz (uncertain). That is 6.25 ms/sample = 22.5° at 10 Hz, which must go into the error budget.
7. Streaming EEG is not exchangeable. Use block-wise or adaptive conformal with a circular score, and per-subject coverage.
8. Offline replay is open-loop. Simulate post-trigger blanking.
9. Waveform-shape sensitivity analysis.

**B (DRIFTGUARD): REJECT.** Scores 6/6/4/3/4. Positive-definiteness of recursive covariance in Q-format is a project on its own. Fixes if revived: C ≤ 8 with eigensolver cost; a proven eigenvalue floor; Stieger segmentation; what it adds beyond confbci.

**C (BODYLINK): REJECT.** Scores 4/3/3/6/3. The 415 nW figure covers the transceiver only, not sensing or compute. Bandwidth arithmetic is correct. Fixes: measure node power or drop it; a validated tissue model; one domain.

**Advance A.** Hardest Gate 2 question: as quoted in §4.

### A.2 jury-reviewer-two

**A (PHASELOCK): CONDITIONAL PASS — FIX LIST**

| Dimension | Score | Justification |
|---|---|---|
| Depth | 7 | AR forward prediction for phase triggering is published (Zrenner 2018 per citing papers; Shirinpour 2020). Novelty is the gate plus fixed point. |
| Systems | 5 | No board; replay only demonstrates host speed. |
| Defensibility | 6 | The fixed-point bit-exact kernel plus calibrated abstention is real. "AR beats ecHT by a few degrees" alone is a MATLAB weekend. |
| Feasibility | 7 | Wrapping five baselines in W1 is optimistic. |
| Impact | 7 | The Elemind fit is plausible but unconfirmed. |

Fixes:
1. P vs L.
2. The 0.04 dB fidelity came from a different task; re-establish it for prediction.
3. Equal gates for all baselines, swept to the same trigger rate.
4. Ground-truth band ≠ causal band; at least 3 ground-truth definitions; IAF from calibration only.
5. Per-subject coverage; confbci's own worst decile was 0.50.
6. Ablations, including RLS-AR vs batch Yule–Walker.
7. Wilcoxon, effect sizes, bootstrap CIs, Holm; bias and circular SD separately.
8. Call it "replayed open-loop".
9. Verify the descriptors (EEGMMI 109 subjects, 160 Hz, single 1-min eyes-closed baseline, recalled not verified; Sleep-EDF SC mostly 2 nights at 100 Hz) and that meegkit has ECHT.

**B: REJECT.** Scores 6/6/4/4/4. Fixes if revived: causal-only re-centering (no transductive leakage); RPA, online-EA and deep continual-fine-tuning baselines; pre-registered Stieger epoching; fixed-point SPD error vs condition number.

**C: REJECT.** Scores 4/3/3/7/3. Fixes if revived: measured HBC hardware or nothing; one domain.

**Advance A** once fixes 1, 3 and 4 are written into SPEC. The trap is quoted in §4. Credible win: lower error than equally gated baselines at matched yield, across ground-truth definitions, in a paired per-subject test.

### A.3 jury-deep-tech-vc

**A (PHASELOCK): CONDITIONAL PASS — FIX LIST**

| Dimension | Score | Justification |
|---|---|---|
| Depth | 7 | DCD-RLS is a different solver for a known model. |
| Systems | 5 | Without a board, "edge" is static analysis. |
| Defensibility | 4 | `meegkit.ECHT` + latency compensation + an amplitude gate is a weekend build. The moat must be calibrated abstention under non-stationarity, and that is not yet in the repo. |
| Feasibility | 7 | — |
| Impact | 8 | Best 60 s visual of the three. |

Fixes:
1. The latency slider is a strawman unless baselines get the same latency compensation.
2. Same abstention gate for all, at matched yield; pre-register the ablation as the primary contrast.
3. Justify conformal validity on autocorrelated series.
4. Check usable data volume (EEGMMI baselines ~1 min/subject, recalled not verified); report minutes of supra-threshold alpha.
5. Waveform-shape sensitivity analysis.
6. Source a real buyer title or tag it.
7. Get an M4F board by W2 or drop the cycle and power claims.
8. Write the losing pitch now.

**B: REJECT** (fallback only). Scores 6/6/5/4/3. **C: REJECT.** Scores 4/2/3/6/3; not fixable within this Iterate.

**Advance A** once fixes 1–3 are in SPEC. The number and the walk-away conditions are quoted in §4.

---

## Appendix B: Sources used in Gate 1

- Schreglmann et al., *Nat. Commun.* 12:363 (2021), via the meegkit docs: https://nbara.github.io/python-meegkit/modules/meegkit.phase.html
- Osmers & Kolossa, arXiv:2601.13962 (2026): https://arxiv.org/abs/2601.13962
- Liufu et al., *J. Neural Eng.* (2025), via PMC: https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12551589/ ; bioRxiv: https://www.biorxiv.org/content/10.1101/2024.08.24.609522.full.pdf
- Shirinpour et al., *J. Neural Eng.* (2020), doi:10.1088/1741-2552/ab9dba: https://experts.umn.edu/en/publications/experimental-evaluation-of-methods-for-real-time-eeg-phase-specif/
- Zrenner 2018, as described by citing papers: https://pmc.ncbi.nlm.nih.gov/articles/PMC6596251
- Elemind:
  - MIT News: https://news.mit.edu/2024/startup-elemind-helps-people-fall-asleep-0925
  - IEEE Spectrum: https://spectrum.ieee.org/elemind-neuromodulation
  - *Sci. Rep.* 2024: https://link.springer.com/10.1038/s41598-024-63385-1
  - Wellness status: https://apps.apple.com/us/app/elemind/id6502909319 ; https://sleepreviewmag.com/sleep-diagnostics/consumer-sleep-tracking/wearable-sleep-trackers/elemind-headband-promises-sleep-on-demand/
- Stieger et al., *Sci. Data* 8:98 (2021): https://pmc.ncbi.nlm.nih.gov/articles/PMC8016873
- Continual fine-tuning on Stieger data: https://arxiv.org/pdf/2502.06828
- Euclidean Alignment, He & Wu: https://arxiv.org/abs/1808.05464
- Maity et al., Sub-µWRComm, *IEEE JSSC* 56(3), 2021: https://engineering.purdue.edu/~shreyas/SparcLab/static/pdfs/j/SM_Sub-uWRComm.pdf
- Prior assets: `~/Downloads/dcd-rls-eeg/main.tex`, `~/Downloads/confbci/paper/confbci.tex`, `~/Downloads/openbdn/README.md`
