# External Audit Packet — Gate 4 (live instrumentation workbench)

**Date:** 2026-11-30
**Status:** awaiting founder review. Gate 5 has not started.
**Repo state:** commit `0a9c3ba`.
**Context:** the pre-registered held-out run lost H1a and H1b (OSF osf.io/4r79m; `docs/EXTERNAL_AUDIT_GATE_3.md`). The founder approved a benchmark-first Gate 4 (decisions W-1…W-5, `docs/GATE_LOG.md`).

This document is self-contained for an independent second-model audit.

---

## 1. What Gate 4 delivered

| Deliverable | Evidence |
|---|---|
| **Gate 3 conditions F-1…F-5, T20, F11** | `docs/GATE_LOG.md` (entry "G3 conditions closed"). Evidence runs repeated on committed code at `527409e`: `20261130T030151Z_t13_t18_dev`, `20261130T030155Z_t9_floor_dev`, `20261130T030458Z_t20_linenoise_dev`. Also `20261130T024720Z_kernel_bench_real_frozen` and `20261130T024929Z_d20ffb0_f11_dev_exploratory`. |
| **DESIGN v0.3 / v0.3.1** (benchmark-first, LOSS script, banned wording) | `DESIGN.md` §1, §7, §9, §10 |
| **README** stating the loss in its first lines | `README.md` |
| **Workbench** (`web/`) | 7-method leaderboard with PHASELOCK at 5 of 7. H1a and H1b stated in words with 95% intervals. Gating-effect panel at matched yield. Six-baseline latency and jitter costs. Live WASM replay of the median-difference subject (sub-36) beside precomputed baseline lanes. Provenance shows the OSF ID, run ID, WASM hash and kernel-source hash. |
| **Tests** | `make check` (C: 3983 + 93 checks; 29 kernel/binding tests incl. the real-EEG golden, frozen config, C = ctypes = WASM); `make web-test` 39/39; pytest 137 passed. |
| **OSF erratum (draft)** | `docs/OSF_ERRATUM_1.md` corrects the registered T9 amplitude-SNR justification (wrong), the bound table and the confidence-bound bug, and adds F11. **Not yet filed.** |

**Web tests (39) enforce:**
- the WASM worker matches ctypes over all 150,000 samples at three latencies;
- gate and output struct offsets match C `offsetof`;
- the live replay reproduces sub-36's benchmark row (480 fires exactly, mean error within 0.01°);
- leaderboard and H1 numbers equal the results files;
- signs are stated in words;
- none of the banned words appears;
- every displayed number has a source;
- the build hashes are correct.

---

## 2. Jury verdicts (review of commit `fd3015d`, before the fix pass)

| Juror | Verdict | Score |
|---|---|---|
| jury-hardware-principal | CONDITIONAL PASS | 26 / 40 |
| jury-reviewer-two | CONDITIONAL PASS | 27 / 40 |
| jury-deep-tech-vc | CONDITIONAL PASS | 25 / 40 (Gate 3: 20) |

**Consensus.** Every number spot-checked traced to a results file. The export cross-checks against the published JSON, and WASM parity is real, not tautological. The replay subject was chosen by rule, and the rule went against PHASELOCK's interest. The defects were in the words around the numbers, plus provenance and QA gaps.

**The jury has not re-reviewed the fix pass (§3).** The mapping in §3 is the orchestrator's own account and should be audited as such.

---

## 3. Fix list and status

### 3.1 Closed (orchestrator-verified)

| # | Finding (juror) | Resolution |
|---|---|---|
| 1 | README called the [3.5, 5.0] interval "97.5%" (R2) | Now "95% interval from one-sided 97.5% bounds", in README and UI. |
| 2 | "PHASELOCK was tuned at 10 ms, so its 0 ms value is not comparable" was special pleading (R2) | Removed everywhere. Every method was tuned at 10 ms. The fact is now stated plainly: PHASELOCK alone gets worse at 0 ms, and the cause is not investigated. |
| 3 | Latency range included PHASELOCK, giving a 0.33° minimum (R2, VC) | Range is now over the six baselines only, 4.0–6.7°, shown on screen with "yield not matched". |
| 4 | The gating claim left out that the gate halves yield (R2, VC) | Rewritten at matched yield (PHASELOCK lane, yield ≈ 0.34): random 40.0°, amplitude gate 31.8°, oracle 25.8°. The yield cost of the unmatched gain is stated. Legend added. |
| 5 | Grid-edge argument was one-sided (R2) | Now symmetric: most methods, PHASELOCK included, sit on grid edges, and the direction of any bias is unknown. Each row is marked. |
| 6 | H1b had no scope (R2) | The forehead proxy channel and matched S1 trigger count are stated, plus S3 yields: own gate 0.231 vs shared 0.306. |
| 7 | "CMP(HOST) 2 ms" mislabelled a scoring convention (HW, R2) | Now "CMP 1 sample (convention)". |
| 8 | Title and emphasis centred on PHASELOCK (VC) | Title is method-neutral ("Causal alpha-trough trigger benchmark · 7 methods"). Tag changed from "THIS REPO" to "OURS". The headline reads "PHASELOCK: 5 of 7". |
| 9 | Live rose could contradict the benchmark (VC, R2) | The rose now shows mean \|error\| plus sub-36's held-out row beside the live values, greys out below n = 20, and starts after warm-up. A test ties the live lane to the benchmark row. |
| 10 | Gate-struct offsets were hand-coded (HW) | Tested against C `offsetof` and ctypes. |
| 11 | Evidence runs F-3, F-4 and T20 were on a dirty tree (HW) | Repeated on committed code with identical results; the erratum is re-pointed to them. |
| 12 | Erratum contradicted itself on the 31–34 dB figure (HW) | Corrected: 31–34 dB matches the default configuration's kernel-vs-oracle value (33.9 dB), not a float floor. |
| 13 | GATE_LOG lacked the Gate 3 closure and Gate 4 entries, though commit `cf9af33` claimed them (R2, HW) | A failed `grep -c` in the same `&&` chain had skipped the append. Entries restored, with a process erratum (`527409e`). |
| 14 | Even-n tie rule for the replay subject existed only in code (R2) | Logged in GATE_LOG: rank 20, the middle subject unfavourable to PHASELOCK, written after unblinding. |
| 15 | No statement that blanking is not simulated (HW) | Stated in the README and on screen. |
| 16 | RAM per channel understated (HW) | README now says 4,736 B (state plus run-time config), plus a stack array. |
| 17 | Scope unreadable: a 10 s sweep drew a solid band (orchestrator QA) | 2 s sweep. |
| 18 | `web/data` was git-ignored by an unanchored rule (orchestrator QA) | Rule anchored to the root; data committed (12 MB, derived from one CC0 subject). |

### 3.2 Open: needs the founder

| # | Item |
|---|---|
| W4-1 | **File `docs/OSF_ERRATUM_1.md` on OSF** and log the update URL and date. No outreach should cite osf.io/4r79m before then (VC). |
| W4-2 | **Choose the repository licence** (README is still `[UNVERIFIED]`) (VC). |
| W4-3 | **Physical-device QA, DESIGN §8.2:** 60 s at 1× and 8× in headed Chrome on the MacBook Air at native DPR and at the Demo Day output resolution, including a mid-run latency change. Measured so far, headless only: 60 fps at 1× (orchestrator, 20 s; builder, 30 s) and at 8× (builder, 20 s). Headless Chrome caps rAF at 60 Hz. Do it, or waive it (HW). |
| W4-4 | **§8.3** headline-counter pixel-diff jitter test, and **§8.5** full keyboard and focus-ring walk-through: not done. Do or waive. `impeccable detect` was run by the builder (0 findings after three fixes); the `/impeccable critique` and `/impeccable polish` passes were not run. |
| W4-5 | **Fonts:** IBM Plex is not bundled, so the fallback stack renders. Bundle the fonts for an offline demo, or accept the fallback. |

### 3.3 Open: engineering, not blocking a replay demo

- **Per-AR-step 64-bit divide** (`pl_ar.c`): becomes a variable-time library call on Cortex-M. Replace it with a compare.
- **Op counts:** reconcile into one worst-case figure, tagged `[ESTIMATED]`.
- **`make check` coverage:** it does not yet include `web-test` or T9/T14/T15/T16 (`make check-all` covers pytest and T9).
- **Leakage evidence for third parties:** the access log is git-ignored, so leakage tests skip on a clean clone. Commit a hash or copy.
- **README "1.1–2.0°" jitter** was corrected from my hand-typed "1.2–2.0°" after the builder flagged the discrepancy.

---

## 4. Disclosures

- **demo_export access.** The demo export re-read one test subject (sub-36, S1 and S3) twice after unblinding: 4 `demo_export` rows in total. This is logged and tested; no other test subject was touched.
- **Builder's Playwright source.** The builder ran Playwright from a pre-existing local checkout (`~/.openclaw-src`, playwright-core 1.58) with the system Chrome. No network install was made. The orchestrator's own QA used the Playwright MCP browser.
- **Autoplay pre-roll.** Autoplay starts 20 s after warm-up so the live rose never shows n = 0. This is a presentation choice, disclosed on screen ("Row = per_subject.csv …").

---

## 5. Recommendations for Gate 5 (VC juror; orchestrator concurs)

- **Positioning:** an independent, pre-registered evaluation harness and latency-budgeting service, not a better estimator.
- **Lead numbers.** Both come from the results files, with caveats on screen.
  - **Latency:** the six baselines lose 4.0–6.7° from 0 to 20 ms; yield not matched.
  - **Gating:** at matched yield, a plain amplitude gate is 8.2° better than chance, with 6° of oracle headroom; PHASELOCK lane only.
- **Ask:** "Send one recorded session or your trigger implementation; we score it on the frozen harness, and the result is yours to publish or not."
- **Audiences:** all company and title fits are `[UNVERIFIED — NEEDS DATA]` until the founder confirms them.
  1. phase-triggered TMS-EEG vendors;
  2. AFE/BCI chip applications engineering;
  3. the c-ecHT authors (LEMON addendum as a new OSF question);
  4. sleep-onset players, last and with the awake-data caveat.
- **Rules for every brief:**
  - open with the loss sentence;
  - no "why now" without a sourced, dated trigger;
  - banned: "first", "beats", "state of the art", "calibrated abstention", "low-power", "MCU-ready", any cycle, power or price figure, and "sleep" except in the limitation.
