# External Audit Packet — Gate 5 (demo choreography, one-pager, outreach briefs)

**Date:** 2026-11-30
**Status:** **APPROVED** by the founder on 2026-12-02 (§6). **Nothing has been sent to anyone.**
**Repo state:** commit `765aa2c` (jury reviewed `ce7acf1`; fix pass at `765aa2c`, not re-reviewed).
**Context:** the pre-registered held-out run lost H1a and H1b (OSF osf.io/4r79m; erratum 1 submitted 2026-11-30, pending OSF approval). The founder approved Gate 4 and Gate 5 together on 2026-11-30, with the VC juror's framing: a pre-registered test bench, not a better estimator (`docs/GATE_LOG.md`).

This document is self-contained for an independent second-model audit.

---

## 1. Gate 4 founder decisions applied before Gate 5 (`4e9e99b`)

| Item | Done | Evidence |
|---|---|---|
| W4-1 OSF erratum | Submitted by the founder by hand, 2026-11-30, pending approval; link recorded as given (https://osf.io/4r79m/overview) | GATE_LOG; erratum header; UI header now shows the status |
| W4-2 Licence | MIT | `LICENSE`; README |
| W4-3 Physical-device 60 s QA | Waived by the founder | GATE_LOG |
| W4-4 Remaining design QA | §8.3 pixel diff PASS after one fix; §8.5 keyboard walk-through PASS; `/impeccable critique` 25/40; `/impeccable polish` fixed the P0/P1 items | `docs/gate4/qa/QA_LOG.md` (post-sign-off section) |
| W4-5 IBM Plex | Bundled (woff2 400/500/600, OFL), from `brew fetch` archives, no install, no runtime network | `web/fonts/`; `tests/web/fonts.test.mjs` |

**Defect the critique found that the Gate 4 jury and QA missed:** the provenance footer was painted over by the bottom row at heights up to about 900 px (measured even at 1440 × 900: notes panel to y = 610, bottom row from y = 586). Fixed: the main area now scrolls instead; 0 px overflow at 1440 × 900.

## 2. Gate 5 deliverables

| Deliverable | File |
|---|---|
| 60 s demo choreography: setup with no show-day rebuild, 126-word script with projector key presses, failure recovery with local fallbacks, hard-question answers | `docs/gate5/DEMO_CHOREOGRAPHY.md` |
| One-pager: loss first, what exists, results table with tie note, two descriptive findings, the ask (descriptive), limits | `docs/gate5/ONE_PAGER.md` |
| Outreach briefs: standard sentences, 2 active briefs (TMS-EEG vendors and labs; c-ecHT authors), 2 parked (chip apps engineering; sleep-onset teams), decisions G5-1…G5-6 | `docs/gate5/OUTREACH_BRIEFS.md` |
| Copy tests: banned words anywhere outside the rule lines; "sleep" only in an awake limitation; every citation of 4r79m carries the erratum status; one-pager table equals the results; **every degree figure equals a results value at the precision shown**; script ≤ 150 words; access-log snapshot matches the claims | `tests/test_gate5_copy.py` (7 tests) |
| Supporting evidence | `docs/ACCESS_LOG_SNAPSHOT.json` (SHA-256 and counts of the git-ignored access log; `benchmarks/snapshot_access_log.py`); `benchmarks/results/20261130T080826Z_09b3d91_80db4f10_pairwise_recompute/` (21 pairwise comparisons with corrected bounds; `benchmarks/recompute_pairwise.py`) |

**Tests at `765aa2c`:** `make check` (C 93 checks, kernel/binding 29), `make web-test` 43/43, pytest 144 passed.

## 3. Final jury (review of `ce7acf1`, before the fix pass)

| Juror | Verdict | Score |
|---|---|---|
| jury-deep-tech-vc | CONDITIONAL PASS | 21 / 40 |
| jury-reviewer-two | CONDITIONAL PASS | 22 / 40 |
| jury-hardware-principal | CONDITIONAL PASS | 26 / 40 |

**Consensus.** The numbers held: every figure they checked traced to the results files, the loss led every document, and nothing claimed MCU readiness, power or price. The defect was **the offer**: "send us your code or a recording and we'll score it the same way on the frozen harness" cannot be delivered by this repo (methods, dataset, montage and latencies are hard-coded; the protocol needs two sessions per subject; the test set is spent; both datasets are public). Secondary defects: unlabelled mixing of the Hodges–Lehmann and mean differences, ranked statistical ties, matched and unmatched yield joined in one sentence, dropped H1b scope and ground-truth caveat, the false "same tuning budget", "leakage-locked" without third-party evidence, the OSF citation without erratum status, imprecise memory and timing figures, and a demo that was too long and pointed at off-screen panels.

**The jury has not re-reviewed the fix pass.** §4 is the orchestrator's account and should be audited as such.

## 4. Fix list and status

### 4.1 Closed in `765aa2c` (orchestrator-verified)

| # | Finding (juror) | Resolution |
|---|---|---|
| 1 | Offer not deliverable (VC F1, R2 2–4) | Every offer now says: "we'll build a scoring run for it next to the seven methods … descriptive, not a held-out test, because our data are public"; the one-pager states there is no self-serve path. Building one is decision G5-4. "the same way" is banned in the copy test. |
| 2 | "Same tuning budget" false (R2 1) | "each method on its own registered grid (1 to 24 points; ETP uses published settings), so tuning effort is not equal". README Limitations says the same. |
| 3 | 4.2° (HL) beside a table of means (VC F3, R2 7) | "median paired error 4.2° worse (Hodges–Lehmann …; the difference in means is 4.7°)" in the one-pager and the loss sentence; Brief 2 uses one estimator per sentence. |
| 4 | Ranked ties (VC F5, R2 8) | Corrected pairwise bounds computed (new results dir). Note under the table: ranks 1–2 and 4–5 not separable; only PHASELOCK vs c-ecHT was a registered test. The c-ecHT brief says "statistically indistinguishable from the top-ranked method (HL 0.02° …)". The copy test caught a 0.03° rounding error during the fix. |
| 5 | Gating claim mixes matched and unmatched yield; GT caveat dropped; "perfect gate" (VC F4, R2 6) | Gating sentence is PHASELOCK lane, matched yield only; the 2.1° unmatched spread is removed from the claim; ground-truth caveat restored; "oracle amplitude gate". |
| 6 | H1b scope dropped (R2 9) | Restored in the one-pager and the demo's hard questions (metric, forehead proxy, matched calibration count, interval). |
| 7 | "We registered that outcome" (R2 10) | "We registered a test … in advance". |
| 8 | OSF cited without erratum status (R2 11) | In the loss sentence, the one-pager, the UI header and the UI footer (constant `OSF_ERRATUM`, web test). The copy test requires "erratum" in every sentence citing 4r79m. |
| 9 | "Leakage-locked"; access log not checkable (VC F2, R2 5, HW 12) | Phrase banned. `docs/ACCESS_LOG_SNAPSHOT.json` commits the log's SHA-256 and counts (480 test reads all at `bf4a88f`; 4 `demo_export`; 0 LEMON). Paths are not committed (they contain the local home directory). The OSF-ID gate is described as a format check. |
| 10 | "Independent" undisclosed (VC F9, R2 14) | "built by the PHASELOCK authors, who also entered and lost"; baseline provenance stated per method. |
| 11 | "Six published methods" (R2 12) | "our implementations of six published methods"; Rule 6 in the briefs. |
| 12 | Jitter range scope (VC F11, R2 13, HW 13) | "At 10 ms, simulated jitter of σ = 3 ms adds 1.1–2.0° across all seven methods." |
| 13 | Memory figure imprecise (HW 3) | README and parked chip brief itemise `pl_state_t` 2,560 B (with 8 B pointer), `pl_config_t` 2,176 B (2,048 B constant tables), 52 B per gate, 128 B stack; arm64 host `sizeof`; 32-bit not measured. |
| 14 | Median timing only (HW 4) | p50 0.54 / p99 0.79 / max 56 µs per sample, "not a worst-case execution time", the same in every place. |
| 15 | "Deterministic" read as timing; builtins; open items (HW 1, 2, 5) | "bit-exact output; execution time not characterised and data-dependent"; both 64-bit divides by file; `__builtin_clz*`; op counts unreconciled; `make check` scope. In README Limitations and the parked chip brief. |
| 16 | Input contract missing (HW 6) | In the parked chip brief: ≥ 500 samples/s, ≤ 24-bit with LSB in µV, occipital plus mastoid/temporal, eyes-closed; resampling makes it descriptive. |
| 17 | Limit sentence lacks stimulation artifact (HW 7) | Added: "no stimulation artifact, amplifier saturation or blanking is simulated". |
| 18 | Demo implies baselines run live (HW 8, R2 16) | "Our kernel runs live in the browser; the comparison lane is precomputed from the same recording." |
| 19 | Script points at off-screen panels (HW 9) | `4` before the gating beat, `2` before the latency beat; checked with Playwright at 1280 × 720. The results-path footer is still cut off after `2`, so the last step points at the header (same OSF ID, erratum status, run ID). |
| 20 | No static fallback; show-day rebuild (HW 10, 11) | Fallback screenshots named; a rehearsal recording is a founder task. Serve committed files with `python3 -m http.server`; check the WASM hash against `build.json`. |
| 21 | Script too long; loss said twice (VC F6) | 126 spoken words (tested ≤ 150); the loss is said once; H1b is in the hard questions; it ends on the offer. |
| 22 | No buyer-unit number; 1 of 40 missing (VC F7) | "about 0.2–0.34° per millisecond on average" (derived, trigger rates not matched); "better on only 1 of 40" in the loss sentence and the demo. The phase tolerance that matters for TMS is marked `[UNVERIFIED — NEEDS DATA]`. |
| 23 | Four audiences dilute the wedge (VC F8) | Two active briefs (TMS-EEG; c-ecHT authors); chip apps engineering and sleep-onset teams parked. |
| 24 | Copy test coverage (VC F10, R2 17) | Rewritten (§2). It now scans every line of the three documents outside the two rule lines, adds unit, price, "real-time", "leakage-locked" and "the same way" patterns, and checks every degree figure. |

### 4.2 Open: needs the founder (block any outreach)

| # | Decision |
|---|---|
| G5-1 | What a submitted method is scored on (recommendation: the submitter's own recording, descriptive; confirmatory only with a new registration made before evaluation subjects are named). |
| G5-2 | Data-handling terms for received recordings and code. |
| G5-3 | Named targets and a contact line (one-pager contact is `[UNVERIFIED]`). |
| G5-4 | Build an intake path (a third-party method enters as a causal phase/amplitude/frequency estimator through the shared gate; a local "run it yourself" mode is preferred). Until then the offer is a bespoke, descriptive run. |
| G5-5 | Publication policy for submitted results ("yours to publish or not" was removed pending this decision). |
| G5-6 | Success criterion and stop rule for outreach. |
| — | Record the rehearsal video and time the script on the real laptop and projector. |
| — | When OSF approves the erratum, update `OSF_ERRATUM` in `web/js/report.js`, the loss sentence and GATE_LOG. |

### 4.3 Open: design items from the critique, deferred (none changes a number)

These items were deferred: projector re-layout (gating beside the leaderboard), the idle-state "paused" frame, scope trace clipping and label overdraw, raster abstain rendering, a help dialog that explains metrics, the DATA paired-strip box overlay, the σ stepper offering only {0, 3}, and a visible response for `Shift+G`.

### 4.4 Open: engineering (unchanged from Gate 4 §3.3)

These are not done:
- the two 64-bit divides;
- op-count reconciliation;
- adding `web-test` and T9/T14/T15/T16 to `make check`.

## 5. Disclosures

- **What the orchestrator did and did not see of the OSF erratum.** The orchestrator prepared the justification text and copied it to the founder's clipboard. The founder filled in and submitted the OSF form in their own browser. The orchestrator did not see the submitted form, and automated no browser session on OSF.
- **What the critique sub-agents accessed.** The design-critique sub-agents were read-only, visited only the local server, and wrote screenshots only to the scratchpad and the git-ignored `.playwright-mcp/` folder.
- **No external contact.** No outreach was sent, no company or person was researched, and nothing was posted.

## 6. Founder sign-off (2026-12-02)

Every open item in §4.2–§4.4 is closed or explicitly waived. No kernel, method, gate, frozen configuration or result file changed; no test data were read.

| # | Item | Decision |
|---|---|---|
| 1 | Jury re-review of fix pass `765aa2c` | Waived (as at Gate 4); the copy test enforces the fixes |
| 2 | G5-1 | Submitter's own recording, descriptive; confirmatory only under a new registration made before evaluation subjects are named |
| 3 | G5-2 | Deferred; accept no third-party recordings or code until written data-handling terms exist |
| 4 | G5-3 | Contact line https://github.com/MACVXACE/phaselock/issues in the one-pager (no personal email); named targets supplied later by the founder |
| 5 | G5-4 | Deferred to after v1.0; the offer stays a bespoke, descriptive scoring run |
| 6 | G5-5 | Publish aggregate counts of every scoring run and its outcome |
| 7 | G5-6 | One c-ecHT author reply or one recording within 4 weeks of the initial send, otherwise reposition |
| 8 | Rehearsal video and script timing on the real laptop and projector | Waived for sign-off; a founder task before Demo Day |
| 9 | OSF erratum approval | Tracked follow-up (external); all copy says "submitted, pending" until then |
| 10 | §4.3 design items | Waived for v1.0 |
| 11 | §4.4 64-bit divides, op-count reconciliation | Waived for v1.0 (kernel frozen); listed as open in README Limitations |
| 12 | §4.4 web-test and T9/T14/T15/T16 in `make check` | Waived; `make check-all` runs T9 and the whole pytest suite, `make web-test` the web tests, as the README states |
| 13 | README still said "leakage-locked" (banned in fix 9; the copy test scans only `docs/gate5/`) | Fixed: "pre-registered" |
| 14 | README headline cited 4r79m without the erratum status (fix 8) | Fixed: erratum status added to the sentence |
