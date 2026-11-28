# External Audit Packet — Gate 2 (SPEC + DESIGN)

**Date:** 2026-11-29

**Status:** awaiting founder review. No application code has been written.

**Artifacts:**
- `SPEC.md` v0.2
- `DESIGN.md` v0.2
- `docs/gate2/analysis/*.py` and their `.out.txt` outputs
- Gate 1 context: `docs/EXTERNAL_AUDIT_GATE_1.md`

**Important for the auditor:** the jury reviewed **v0.1**, and all three jurors returned CONDITIONAL PASS. v0.2 then applied their must-fix items. Every change carries an inline `[G2-<juror>-<n>]` tag. **The jury has not re-reviewed v0.2.** The fix mapping in §5 is the orchestrator's own account and should be audited as such.

---

## 1. Process

1. **Gate 1 committed** as `ad46726`.
2. **Founder inputs settled** through clarifying questions, because the pasted answers still contained template placeholders:
   - no MCU board;
   - v1.0 by 2026-12-10, Demo Day 2026-12-12;
   - replay-only data, protocol pre-registered for TBME/JNE.
3. **Three C-Suite agents ran in parallel**, each as a separate process using its `.claude/agents` definition:
   - **`cso-neuro`** checked datasets and baselines at their primary sources (54 tool calls) and drafted the protocol.
   - **`cto-systems`** drafted the kernel architecture, fixed-point plan, delay budget and tests.
   - **`cxo-design-director`** drafted the information architecture, the 60-second script, chart rules and typography options.
4. **`ui-ux-pro-max` v2.15.0 queried** for a design system, typography and charts.
   - The design-system preset was **rejected**. It returned a landing-page pattern with an orange primary colour.
   - The typography and chart rules were kept.
5. **Orchestrator analyses**, all re-runnable from `docs/gate2/analysis/`:
   - causal filter phase and group delay;
   - Hilbert FIR gain;
   - WCAG contrast.
6. **Verification spot-checks:**
   - arXiv:2611.05374 exists, titled "A Bayesian Optimized Biquad Filter-Burg Model for Real-Time EEG Phase Estimation". Its use of LEMON is **not** confirmed by the orchestrator.
   - The c-ecHT repo URL conflicts: the paper says `eosmers/cecHT`, while the CSO found `eikeosmers/cecHT`. Logged as open item O1.
7. **SPEC v0.1 and DESIGN v0.1 drafted**, then reviewed by the three jurors as separate read-only agent types (Read, Grep, Glob only).
8. **v0.2 written** to apply the fixes.

## 2. Key technical findings (from analysis, not from the literature)

**F-A: phase dispersion of the causal band-pass.**
- A causal Butterworth band-pass has near-zero phase at its centre: −8° at 10 Hz for a 2nd-order 8–12 Hz filter.
- Across the band it swings **±90°**, with 94–141 ms of envelope delay.
- Consequences:
  - The real budget term is a frequency-dependent phase *bias*, not a latency.
  - The design centres the filter on the individual alpha frequency (IAF) and compensates ∠H(f̂) with a lookup table.
  - The "< 10 ms including filter delay" target is retired and replaced by T-lat-1/2/3 (SPEC §3.2, §4).
- The hardware juror independently confirmed the ±N·45° band-edge values.

**F-B: Hilbert FIR gain.**
- A 21-tap Hilbert FIR at fs_ar = 250 Hz has |H| = 0.74 at 10 Hz.
- Reaching unity gain needs about 80 ms of look-ahead.
- So the quadrature stage changed to a two-sample quadrature at the tracked ω̂, which needs no look-ahead (SPEC S7). The Hilbert FIR becomes ablation A9.

**F-C: contrast.**
- Every text token is ≥ 6.0:1 on panel surfaces.
- Grid and border lines are 1.40:1. They are therefore restricted to decoration, and a separate `--border-control` token at 6.03:1 marks interactive control edges.

## 3. Jury verdicts on v0.1

| Dimension (1–10) | Hardware | Reviewer #2 | VC | Mean |
|---|---|---|---|---|
| Biophysical & algorithmic depth | 8 | 7 | 8 | 7.7 |
| Systems / hardware realism | 6 | 5 | 5 | 5.3 |
| Defensibility | 6 | 6 | 5 | 5.7 |
| Feasibility (11 days) | 5 | 5 | 6 | 5.3 |
| Industry & Demo Day impact | 7 | 6 | 6 | 6.3 |
| **Total / 50** | **32** | **29** | **30** | **30.3** |
| **Verdict** | **CONDITIONAL PASS** | **CONDITIONAL PASS** | **CONDITIONAL PASS** | — |

These totals are not directly comparable with Gate 1's 32.3. Gate 1 scored a candidate, while Gate 2 scores a specification, and feasibility now counts against a fixed 11-day window.

### The single most important finding from each juror

**Hardware principal.** The fixed-point overflow bounds were copied from dcd-rls-eeg but never re-derived for v0.1's ±2²³ headroom. The prior paper used |u| < 2¹⁵.
- r reaches about **2⁶⁷**, overflowing int64.
- The ridge term reaches about 2⁶².
- e saturates int32.

This was an orchestrator error. v0.2 restores the 16-bit range and adds an analytic bound table that is checked by T13.

**Reviewer #2.** In v0.1, "50% yield" was tracked per method against each method's own ungated rate. Each method's gate therefore opened on *different* epochs, which reintroduced the Gate-1 selection-bias trap. Three further errors:
- GT2's 8–13 Hz band was identical to two baselines' causal FIRs.
- A one-sided α = 0.05 test was paired with a two-sided 95% CI.
- H6's "same sign" criterion was not a statistical test.

**Deep-tech VC.** The TIE_OR_LOSS pitch rested on abstention. Yet abstention (H5) was tested only if H1 passed, the conformal object was not connected to the fire decision, and online ACI was first in the cut order.

The VC juror estimated a **10–20%** chance (their judgement) that the losing branch gets a VP call. Their highest-leverage change was a co-primary: the **wrong-half-cycle pulse rate on a forehead channel**, comparing the conformal gate with the shared gate at matched trigger count.

## 4. Changes from v0.1 to v0.2 (closure mapping)

**Fixed point and hardware**

| Juror fix | Change in v0.2 | Where |
|---|---|---|
| HW-1 overflow | \|u\| < 2¹⁵, e saturated to ±2²⁴, analytic bound table; T13 asserts observed ≤ bound under a full-scale stress test | SPEC §3.1, §3.3, T13 |
| HW-2 δ | δ = γ·var̂(u) from calibration only, then frozen; γ ≤ 1 | S5 |
| HW-3 L = 32 vs T11 | L_max = 16 | §5, §7.1 grid |
| HW-4 / R2-7 double compensation | Per-class rule: native forecasters vs non-forecasters (phase advance via one shared tracker); fixed D_cmp of 1 sample; beyond-horizon cells flagged | §4 |
| HW-5 missing delay terms | D_adc `[UNVERIFIED]` and firing quantisation (±3.6°) added | §4 |
| HW-6 divide by zero | `FREQ_COLLAPSE` abstain; T17 | S11, T17 |
| HW-7 AGC sqrt | CLZ plus 64-entry Q15 rsqrt lookup table; T18 checks recovery and clipping | S1, T18 |
| HW-8 T4 infeasible | Bit-exact against a Python integer model, plus a noise-gain bound against float | T4 |
| HW-9 forecast blow-up | `FCAST_UNSTABLE` guard; T19 | S6, T19 |
| HW-10 Hilbert / T6 | Two-sample quadrature (F-B); T6 extended to 8 / 12 Hz and FM | S7, T6 |
| HW-11, 12, 13, 15, 16 (carry) | EWMA fractional bits, CLZ before CORDIC, latency key step = 1 sample, MCU formula: applied. Lower-triangle R: still carried. | various |
| HW-14 auditory evoked response / line noise | Added to non-claims; T20 (carry) | §1, T20 |

**Statistics, gating and protocol**

| Juror fix | Change in v0.2 | Where |
|---|---|---|
| R2-1 / VC-4 yield matching | One per-subject threshold from S1, giving **one mask byte-identical across all methods**; yield reported, not matched | §7.3, T14 |
| R2-2 / VC-7 ground-truth coupling | GT2 moved to 7–14 Hz; the false "independent" claim corrected; GT3 band-free | §8 |
| R2-3 primary cell | σ_act = 0, seed, mean circular absolute error per subject, all samples | §9.1 |
| R2-4 statistics | Hodges–Lehmann estimate with a Wilcoxon-consistent one-sided bound; α split; SESOI now used in the flags; MDE power analysis on dev data | §9.2 |
| R2-5 H6 / gatekeeping | Per-ground-truth Wilcoxon with Holm; explicit gatekeeping tree | §9.3 |
| R2-6 / VC-3 one conformal object | Mondrian ACI on circular error, bins defined by s; FIRE iff q̂ ≤ θ_tol; rate-controlled vs α-controlled stated | §7.3, §7.4 |
| R2-8 grids | Per-method grids listed; PHASELOCK and c-ecHT each get 24 points | §7.1 |
| R2-9 c-ecHT fallback | Labelled reimplementation; H1a is not voided | §7.1 |
| R2-10 leakage | Test-subject S1 read only after freeze by automated calibration; S2 unopened; LEMON S0 filter frozen first | §6.4 |
| R2-11 reruns | First run is primary; bug-only reruns; both reported | §6.4 |
| R2-12 / VC-11 channels | D1 `.vhdr` check, pre-registered substitutes, minutes of usable alpha reported | §6.3 |
| R2-14 Yule–Walker spec | Window of 2ᴾ samples, refit every step | §9.4 |
| R2-15 demo subject / "first" / precomputed lanes | Median-Δ subject by rule; "first" removed; coverage claim conditional; "baseline precomputed" footer | DESIGN §1, §7 |
| R2-16 | H5 framed as the selection-bias contrast | §9.3 |
| R2-17 | Freeze scope set to §6–§9 | header |

**Commercial and pitch**

| Juror fix | Change in v0.2 | Where |
|---|---|---|
| VC-1 co-primary | H1a (estimator) and **H1b (gate: wrong-half-cycle rate, forehead proxy, matched trigger count)** at α = 0.025 each | §9.2 |
| VC-2 ACI cut position | ACI moved to never-cut; LEMON is cut first | §12 |
| VC-5 result flags | WIN / SMALL_WIN / TIE / LOSS / INCONCLUSIVE, for each of H1a and H1b | §9.2, DESIGN §7 |
| VC-8 / 9 target phase | Trough source stated and tagged; target defined at acoustic onset; D_act swept | §8 |
| VC-10 "first" | Removed | §1, DESIGN §7 |

### Still open, or needing a founder decision

| Item | Status |
|---|---|
| **VC-6 / R2-18** | Promote Burg-AR (2611.05374) to a v1.0 baseline? → **founder decision Q2** |
| **F15** | No named buyer title is sourced yet. Elemind's exact target phase is `[UNVERIFIED]`. |
| **O1–O4** | c-ecHT repo and licence; ds004148 cleaning status and LEMON channel labels; 2611.05374's dataset and its reported errors; whether Octave is available. All due on D1–D2. |
| **F9** | MCU cycles and power remain unmeasured. This is accepted under founder decision 2026-11-29. |
| **Feasibility** | All jurors scored 5–6/10, with about 1 day of slack (R4). The scope grew in v0.2 (H1b, Mondrian ACI, T17–T20). |

## 5. Assumptions

1. **Download sizes are arithmetic from one verified file.** ds004148 eyes-closed data is about 6.6 GB; the 60-subject LEMON subset is about 15 GB.
2. **Python versions.** meegkit 0.2.0 API as documented; c-ecHT needs Python ≥ 3.12, and runnability is unverified.
3. **Typography.** IBM Plex Mono's zero glyph style is `[UNVERIFIED]` and will be checked in Gate 4 with a playwright screenshot.
4. **Equal-grid parity is approximate.** PHASELOCK and the primary comparator c-ecHT each get 24 points. The other baselines get fewer, because their published settings are used.
5. **Jury estimates are flagged as estimates.** Several numbers from the jurors are their own estimates and are tagged as such where they appear:
   - the EWMA dead-band bias of about 0.1 Hz;
   - the "10–20% call probability".

## 6. Questions for the founder

1. **Co-primary H1b.** Do you approve the α split (0.025 / 0.025) and H1b?
   - H1b: on a forehead proxy channel, the conformal gate vs the shared gate, at matched trigger count. The outcome measure is the wrong-half-cycle pulse rate.
   - It makes the losing-branch pitch testable, but halves α for H1a.
2. **Burg-AR baseline.** Promote the 2611.05374 Burg-AR reimplementation to v1.0? It costs about 0.5 day.
   - The VC juror says a VP will ask about it first.
   - Leaving it out must be disclosed.
3. **Sleep-onset data.** Add 3–5 ANPHY-Sleep subjects as an **exploratory, labelled** wake-to-N1 example? That is about 10–15 GB and roughly 0.5 day. The alternative is to state "awake eyes-closed only" as a limitation. Also confirm you have about 25–35 GB of free disk.
4. **OSF filing.** The pre-registration must be filed from your account before any test-subject file is opened (D1). Will you file it, or do you want an OSF-ready export of §6–§9 generated for you?
5. **Confirmation re-review.** Run a short jury confirmation pass on v0.2 now, all three jurors, closure check only, roughly 15–20 min? Or accept the §4 mapping on your own review and sign off?

---

## Appendix A — Jury verdicts on v0.1 (condensed, faithful to the originals)

### A.1 jury-hardware-principal — CONDITIONAL PASS

Scores: 8 / 6 / 6 / 5 / 7.

**Spot-checks that held:**
- §3.2 phase values
- the 10.8° jitter floor
- the 2632 B memory sum

**Gate-1 items:**
- F1, F2, F3, F4, F8 and F9 PARTIAL (F9 with founder waiver).
- F12 CLOSED.
- F14 CLOSED, with a gap: the auditory evoked response and phase reset are unaddressed.

**Must-fix:**
1. Derive int64 bounds. r ≈ 2⁶⁷ and ridge ≈ 2⁶² at u = 2²³. Saturate e.
2. Make δ causal.
3. Resolve the L = 32 vs T11 conflict.
4. Define the PHASELOCK residual advance, a fixed D_cmp, and what happens when D_tot > k_max.
5. Add firing quantisation and D_adc to the budget.
6. Guard dφ against divide-by-zero.
7. Specify the AGC rsqrt and add recovery/clipping tests.
8. Rewrite T4.
9. Add a forecast blow-up guard and test.
10. Extend T6; address Hilbert |H|.

**Carry:**
11. EWMA fractional bits.
12. CORDIC CLZ normalisation.
13. Lower-triangle R.
14. Auditory evoked response limitation; 50 Hz line-noise test.
15. Latency key step vs the 2 ms sample period.
16. MCU estimate as a formula.

**Other observations:**
- D_cmp from host p99 is optimistic.
- The forecast horizon is actually k+N.

### A.2 jury-reviewer-two — CONDITIONAL PASS

Scores: 7 / 5 / 6 / 5 / 6.

**Gate-1 items:**
- F1 and F12 CLOSED.
- F16 CLOSED in SPEC, OPEN in DESIGN.
- F4, F5, F6, F7, F10, F11, F13, F14 and F17 PARTIAL.

**Must-fix before freeze:**
1. Define one matched-yield mask for all methods, with an explicit denominator.
2. Remove ground-truth/causal-band coupling and correct the "independent" claim.
3. Fully specify the primary cell: σ_act, seed, mean vs median, flagged samples.
4. Statistics: sidedness vs CI, Hodges–Lehmann, use of the SESOI, power analysis.
5. Make H6 a real test; set out gatekeeping.
6. Use one conformal object; state whether the gate is rate- or α-controlled.
7. Per-method latency compensation, f̂ source, ∠H for baselines.
8. Pre-register baseline grids; question the equal-count rule.
9. c-ecHT fallback.
10. Leakage controls for S1/S2, LEMON S0 and dev sessions.
11. Rerun rule.
12. Verify channels; pre-register substitutes.

**Carry:**
13. Minutes of usable alpha.
14. Yule–Walker window.
15. Demo subject rule, "first", conditional coverage claim, precomputed lanes.
16. H5 brackets.
17. Freeze scope.
18. Burg-AR disclosure.

**Recollection flagged as uncertain:** Fpz is often ground on actiCAP layouts.

### A.3 jury-deep-tech-vc — CONDITIONAL PASS

Scores: 8 / 5 / 5 / 6 / 6. The WIN branch rates about 8 and the TIE_OR_LOSS branch about 4.

**Gate-1 items:**
- F4 and F14 CLOSED.
- F5, F6, F7, F10 and F16 PARTIAL.
- F9 OPEN (accepted).
- F15 OPEN.

**Fixes:**
1. Take H5 out from behind H1 and make it co-primary.
2. Move ACI out of the first cut position.
3. Connect the conformal object to the FIRE decision.
4. One shared threshold per subject; identical masks.
5. Split WIN into WIN / SMALL_WIN / TIE_OR_LOSS.
6. Promote Burg-AR.
7. A ground-truth band that no causal method uses.
8. Source or tag buyer claims.
9. Define where the target phase is measured.
10. Remove "first".
11. Minutes of alpha; verify `.vhdr`.

**Assessment:** the TIE_OR_LOSS branch has about a 10–20% chance of a call (juror's judgement). The single biggest lift is the wrong-half-cycle-rate co-primary on the forehead channel. The second is 3–5 ANPHY wake-to-N1 subjects.

## Appendix B — Sources added in Gate 2

All were verified by `cso-neuro` at the primary source unless noted otherwise.

**ds004148**
- Paper (Wang et al. 2022): https://pmc.ncbi.nlm.nih.gov/articles/PMC9470564/
- Data files: https://s3.amazonaws.com/openneuro.org?prefix=ds004148/sub-01/&list-type=2
- Dataset description: https://raw.githubusercontent.com/OpenNeuroDatasets/ds004148/main/dataset_description.json

**MPI-LEMON**
- Paper (Babayan et al. 2019): https://pmc.ncbi.nlm.nih.gov/articles/PMC6371893/
- Download pages:
  - https://fcon_1000.projects.nitrc.org/indi/retro/MPI_LEMON.html
  - https://ftp.gwdg.de/pub/misc/MPI-Leipzig_Mind-Brain-Body-LEMON/EEG_MPILMBB_LEMON/EEG_Info

**ANPHY-Sleep**
- Paper: https://pmc.ncbi.nlm.nih.gov/articles/PMC11330504/
- Files: https://api.osf.io/v2/nodes/r26fh/files/osfstorage/

**ecHT (meegkit)**
- Docs: https://nbara.github.io/python-meegkit/modules/meegkit.phase.html
- Source: https://raw.githubusercontent.com/nbara/python-meegkit/master/meegkit/phase.py

**c-ecHT**
- Paper: https://arxiv.org/abs/2601.13962
- Repo, URL in conflict (O1): https://github.com/eikeosmers/cecHT vs github.com/eosmers/cecHT

**Shirinpour et al. (CL-phase)**
- Repo: https://github.com/OpitzLab/CL-phase
- AR code: https://raw.githubusercontent.com/OpitzLab/CL-phase/master/AR/Closed_Loop_AR.m
- Preprint: https://www.biorxiv.org/content/10.1101/860874v1.full

**Zrenner et al. (phastimate)**
- Repo: https://github.com/bnplab/phastimate
- Main script: https://raw.githubusercontent.com/bnplab/phastimate/master/main_script.m

**Other**
- Burg-AR prior art (exists; title confirmed by the orchestrator): https://arxiv.org/abs/2611.05374
- ACI (Gibbs & Candès 2021): https://arxiv.org/abs/2106.00170
- Elemind: https://link.springer.com/10.1038/s41598-024-63385-1 ; https://spectrum.ieee.org/elemind-neuromodulation
