# External Audit Packet — Gate 3 (compiled core, SDK, tests, benchmark)

**Date:** 2026-11-30
**Status:** awaiting founder review. Gate 4 has not started.
**Repo state:** commit `a41e007` (jury fixes on top of the test-run commit `a35ace1`).
**Pre-registration:** OSF **osf.io/4r79m**, filed from `docs/OSF_PREREGISTRATION.md` (commit `0bb1d54`; SPEC v0.4 SHA-256 `01b00896…`; frozen config SHA-256 `80db4f10…`; freeze commit `59a9004`).

This document is self-contained for an independent second-model audit. Every number cites the result file that holds it. Numbers that only a juror reported, and that the orchestrator did not re-derive, are marked *(juror-reported)*.

---

## 1. Headline

**Both co-primary hypotheses lost on the single held-out test run.** They are reported as losses, as pre-registered (§9.4). No re-tuning, no re-run of any method.

| Hypothesis | Contrast (40 test subjects) | HL | 97.5% bounds (corrected) | p (one-sided) | Flag |
|---|---|---|---|---|---|
| **H1a** PHASELOCK beats c-ecHT | err(c-ecHT) − err(PHASELOCK), deg | −4.22° | −5.03 / −3.50 | ≈ 1 | **LOSS** |
| **H1b** own conformal gate beats shared gate | wrong-half(shared) − wrong-half(own), pp | −1.23 pp | −2.07 / −0.41 | 0.998 | **LOSS** |

- PHASELOCK is better than c-ecHT on **1 of 40** test subjects (recomputed by the orchestrator from `per_subject.csv`).
- Secondary hypotheses H2, H4, H5, H6 (GT1/GT3/GT4) were **not tested** (gatekeeping, §9.3). All are descriptively LOSS. The loss holds under the band-free GT3 (HL −1.78°) and under GT1, whose band equals PHASELOCK's own (HL −2.79°).
- H3 (LEMON) was not run: it is the pre-declared addendum (§6.2). Because H3 sits in the H1a-gated family, it can now only ever be descriptive.
- Dev had already predicted the loss: dev mean difference −3.85°, written into the registration itself (SPEC §14) before filing.

**Primary-cell mean circular absolute error, test** (`always_reported.json` → `method_means_primary_cell`):

| Rank | Method | Mean error |
|---|---|---|
| 1 | Burg-AR (reimplementation) | 26.96° |
| 2 | c-ecHT (official code, pinned 75cc65b) | 27.10° |
| 3 | ecHT | 29.05° |
| 4 | phastimate-AR | 31.48° |
| 5 | **PHASELOCK** | 31.78° |
| 6 | Fourier | 36.17° |
| 7 | ETP | 39.88° |

Sources: `benchmarks/results/20261129T193734Z_bf4a88f_80db4f10_test_confirm/` (run.log, hypotheses.json, always_reported.json, per_subject.csv, meta.json) and the corrected statistics in `benchmarks/results/20261130T020530Z_edd623b_80db4f10_stats_recompute/`.

---

## 2. What Gate 3 built

| Component | Evidence |
|---|---|
| Fixed-point C11 kernel, integer-only, no heap, 2560 B state | `src/kernel/`; `make check`: test_stages 3975 checks, test_kernel 92 checks, ASan + UBSan + ftrapv + release, 0 failed |
| Python ctypes + WASM bindings, byte-identical to C on 8 golden vectors | `tests/kernel/` (23 passed), `tests/golden/*.sha256` |
| Harness: data with access log, 4 ground truths, 6 baselines, one shared gate in C, Mondrian ACI, statistics | `src/py/phaselock/`, 122 Python tests passed at `a41e007` |
| Host latency, frozen config (L16 P9 D2), M2, **not MCU** | p50 / p95 / p99 = 0.50 / 0.71 / 0.75 µs per sample: `benchmarks/results/20261130T020207Z_kernel_bench_cfg_frozen/` |
| Dev tuning, T9 fidelity, confirmatory runner, single test run | §3 below |

---

## 3. Process timeline (all in `docs/GATE_LOG.md`)

1. The split was committed before any EEG was downloaded (`b1c4999`).
2. Kernel and harness were built TDD. Dev data only (20 subjects).
3. **T9 failed** on real dev EEG. Root causes were fixed test-first: an oracle bug, plus three kernel rounding defects (`a9cce31`). T9 then still failed on p99 and amplitude SNR.
4. The founder approved pre-filing amendments in SPEC v0.4: extended grids, the T9 limit change, operational definitions, LOSS-over-TIE precedence. Dev re-tune followed, then the freeze (`59a9004`), then OSF filing.
5. The confirmatory runner was completed **after the freeze and before unblinding** (disclosed). It was dry-run on dev and reproduced the tuning numbers exactly. `git diff 59a9004 bf4a88f` touches **no** kernel, method, gate, pipeline or conformal file; only the `data.py` fetch plumbing changed.
6. **Single test run** at clean `bf4a88f`, 15,739 s.
7. Jury review. The off-by-one fix was followed by a stats-only recompute (§5).

**Leakage audit (orchestrator):** the access log has 1,875 rows. All 480 `role=test` rows carry `git_sha bf4a88f`. They are timestamped from 2026-11-29T19:37:36Z, after the OSF-ID commit (15:47:37Z) and after the bf4a88f commit (19:37:27Z). They cover all 40 test subjects, S1 and S3 only, at 12 rows per subject, exactly what the run needs. There are 0 LEMON rows. The new post-unblinding T15 tests assert all of this. **Caveat:** `data/access_log.jsonl` is gitignored, so a third party cannot yet check it (open item F-6).

---

## 4. Jury verdicts

| Juror | Verdict | Score |
|---|---|---|
| jury-hardware-principal | CONDITIONAL PASS | 25 / 40 |
| jury-reviewer-two | CONDITIONAL PASS | 27 / 40 |
| jury-deep-tech-vc | CONDITIONAL PASS | 20 / 40 |

All three ran as read-only agent types (Read, Grep, Glob) and could not build or run code.

**Consensus.** The loss is clean, robust and honestly reported. Pre-registration, the hash lock, the single run, the official c-ecHT and equal treatment (one shared mask, brackets, band-free GT3) are genuine strengths. None of the jurors judged the loss itself to be grounds for rejection. What holds back a full PASS is the evidence package and the protocol items listed in §5.

---

## 5. Consolidated fix list

### 5.1 Closed by the orchestrator during the review (verified)

| # | Finding (juror) | Resolution |
|---|---|---|
| C1 | **HL confidence bound off by one order statistic, anti-conservative** (R2) | Confirmed: 1,922 of 30,000 random cases disagreed with the exact Wilcoxon test before the fix, 0 after. Fixed test-first, with a hand case and a small-n equivalence test. Stats-only recompute from the saved test `per_subject.csv`: **every flag unchanged**, bounds moved ≤ 0.025. Original and corrected values are reported side by side (§6.4 rerun rule). |
| C2 | Latency record stale (pre-fix commit, L=8, dirty tree) (HW, VC) | Re-run at HEAD on the frozen config. **Still synthetic input**, not the real dev EEG §10 requires, and `pl_gate_step` is not timed. That part stays open as F-2. |
| C3 | T15 tests stale after unblinding (R2) | Replaced by post-unblinding invariants; 122/122 Python tests pass. |
| C4 | Method code might have changed between freeze and test run (R2) | Verified with `git diff --stat 59a9004 bf4a88f`: only `data.py` fetch plumbing, the runner, tests and docs changed. |
| C5 | NaN circular SD from R > 1 (R2) | R clamped to ≤ 1. |

### 5.2 Open: engineering and evidence (no founder decision needed; about 1 day)

| # | Item | Juror |
|---|---|---|
| F-1 | **T1 real-EEG golden is missing.** Add a 60 s dev clip with the **frozen** config; C, ctypes and WASM must give the same SHA-256. Every current golden uses the default L=8 config. | HW |
| F-2 | T12 on ≥ 10⁶ samples of real dev EEG, time `pl_gate_step` too, clean tree. | HW |
| F-3 | **T13 and T18 on dev data.** The probe counters (bits, w clamps, u saturation, AGC clipping) over all 20 dev subjects with the frozen config, asserted against the bounds. Today both run on synthetic signals. | HW |
| F-4 | **T9 amendment evidence is not committed.** SPEC §3.4 and §14 A3 cite a float-vs-float floor (p99 1.0–1.1°, 31–34 dB) and a bit-exact integer mirror. The cited run log contains no such rows, and no such script exists in the repo. This breaks the evidence rule *inside the filed registration.* Commit the script and its results, or add an erratum on OSF marking the claim `[UNVERIFIED]`. The orchestrator confirmed this gap. | HW |
| F-5 | §3.3 bound table and the in-code bound comments must match the +8-bit erratum. Add rows for the forecast accumulator (≈ 2⁵¹) and the quadrature product. `pl_init` should validate Σ\|coeff\|, because 5·(2³¹−1) ≈ 2^33.3 would exceed the 56-bit assertion. Add T13 probes for the new Q23 paths. | HW |
| F-6 | **Make the leakage audit verifiable:** commit a copy of the access log, or its SHA-256, to the repo or OSF. Account for the dev rows added between filing and the dry run (1277 → 1307, 1387 → 1395). | R2 |
| F-7 | Re-run the dev dry-run at clean `bf4a88f` and show its `per_subject.csv` hash equals the dirty `710bbf6` dry-run's. | R2 |
| F-8 | Pre-registered analyses missing from the outputs: §7.4 block-conformal sensitivity, per-bin coverage, the §8 analysis excluding GT2-flagged samples, §6.3 per-subject alpha minutes. Compute them from saved outputs or by labelled re-scoring, or have them waived. | R2 |
| F-9 | Per-GT method rankings, edge-of-grid flags on every baseline, H1b yield mismatch (own 0.23 vs shared 0.31) *(juror-reported)* stated next to the H1b headline. | R2, VC |
| F-10 | Kernel housekeeping: replace the 64-bit divide per AR step with a compare; make the MCU op counts consistent with a worst-case formula tagged `[ESTIMATED]`; report the RAM figure including the run-time `pl_config_t` (~4.7 KB per channel, *juror-reported*); reconcile WASM `_malloc` with SPEC's static state; add T9, T14, T15 and T16 to `make check`; fix the stale v0.3 header comment. | HW |

### 5.3 Open: these need the founder

| # | Decision | Notes |
|---|---|---|
| W-1 | **F11 (DCD-RLS vs batch Yule-Walker) was not run, although SPEC §12 lists it as "never cut".** All three jurors flag this as a protocol breach. Choose one: **(a)** implement it and run it on dev as a labelled exploratory analysis (applying it to test would be post hoc), or **(b)** waive it in writing. Either way, per §9.4 there is no claim that DCD-RLS adds accuracy. Descriptively, PHASELOCK vs float batch-AR phastimate gives HL −0.18° [−0.86, +0.55] *(juror-reported)*. | Orchestrator recommends (a): about half a day, dev only. |
| W-2 | **T20 (50 Hz line-noise robustness) is not implemented.** Implement it or waive it. | SPEC marks it "carry". |
| W-3 | **The Gate 3 exit says "multi-dataset benchmarks"; only ds004148 ran.** Waive explicitly, citing the gatekeeping argument (H3 can only be descriptive after the H1a loss), or run LEMON as the addendum. | VC recommends spending LEMON on a new, OSF-filed addendum question, not on re-confirming a known loss. |
| W-4 | **Remove "calibrated abstention" as a selling point** from every Gate 4/5 artifact. ACI long-run coverage holds largely by construction; as a firing gate it lost to an amplitude threshold (H1b). Miscoverage among fired triggers reaches 1.0 on some subjects *(juror-reported)*. | All three jurors |
| W-5 | **Gate 4 scope** (§6). | |

---

## 6. Gate 4 implications (VC juror; orchestrator concurs)

- **Proceed, re-scoped to lead with the benchmark.** The UI shows a seven-method causal phase-triggering leaderboard plus replay. The WASM kernel is the live engine, labelled **"PHASELOCK, rank 5 of 7"**.
- **DESIGN.md must change before any UI work:**
  - drop "at matched yield" (yield is reported, not matched);
  - show all seven methods ranked, with realised yield and wrong-half rate;
  - state the headline sign in words ("PHASELOCK 4.2° worse [3.5, 5.0]"), never a bare "−4.2°";
  - re-script the abstention beat as shared across methods;
  - no coverage claim without the H1b loss next to it;
  - the LOSS spoken line names Burg-AR and the H1b loss.
- **Add a README.md** that states the loss on its first screen, gives a one-command reproduction and lists the licences.
- **Most buyer-useful descriptive findings to surface:**
  - the shared amplitude gate is worth about 6–8° for every method (PHASELOCK 38.7° open → 31.8° gated; c-ecHT 32.6° → 27.1°);
  - 0 → 20 ms actuation latency costs every method about 4–6°.

  Both numbers are *juror-reported, from `always_reported.json`*. The orchestrator will re-derive them before they appear in any UI.
- **Optional spike, VC juror:** a fixed-point c-ecHT inside the same kernel framework, on a separate branch, time-boxed to 2026-12-08. It would make fidelity and cost claims only; the ds004148 test set is spent, so no superiority claim.

---

## 7. Known limitations (carry into every write-up)

- **Data:** awake, eyes-closed resting EEG; no sleep onset. Open-loop replay, with no evoked response.
- **Timing:** host timing only. No MCU measurement and no power figures.
- **T9 history:** PHASELOCK failed its original v0.3 fidelity limits. The limits were amended before filing and the frozen config passes only on the median-over-subjects rule. Per subject, p99 passes on 16 of 20, with a worst case of 7.1°. The float-vs-float justification is currently uncommitted (F-4).
- **Under-tuned baselines:** c-ecHT, Burg-AR, phastimate-AR and Fourier still sit on grid edges, so their rankings are lower bounds and the PHASELOCK loss is conservative.
- **Port validation:** Burg-AR is reimplemented from the paper's text. The ports of MATLAB originals are not numerically validated, because neither MATLAB nor Octave is available.
- **TIE/LOSS overlap:** H1b's bounds satisfy the TIE condition as well. It is labelled LOSS by the precedence rule the founder fixed before unblinding.
