# Outreach briefs (Gate 5)

**Status:** revised after the final jury, 2026-11-30. **Nothing here has been sent.** Decisions G5-1…G5-6 were recorded by the founder on 2026-12-02 (below). No outreach may request or accept a recording or code until the G5-2 data-handling terms exist. No company, person or job title is named: every fit is a segment hypothesis marked `[UNVERIFIED — NEEDS DATA]` until the founder confirms a named target and a dated, sourced reason to contact them.

**Positioning (VC juror's recommendation, approved by the founder):** a pre-registered test bench and latency-budgeting service for causal phase-triggering, built by authors who lost on it. **Not** a better estimator.

## Rules for every message
1. **Open with the loss sentence** (§0), including the erratum status.
2. **No "why now"** unless it cites a dated, sourced trigger. None is verified, so no brief has one.
3. **Banned:** "first", "beats", "state of the art", "calibrated abstention", "low-power", "MCU-ready", "real-time", "leakage-locked", "the same way", any cycle, power or price figure, and "sleep" except inside the limitation sentence.
4. **Numbers come from the one-pager or from a named results file.** No new numbers in messages.
5. **Never offer to rerun the 40-subject held-out set**, and never call a new scoring run "held-out": both datasets are public.
6. **Say "our implementations of published methods"**, not "published methods": four of the six are our ports or reimplementations.

## 0. Standard sentences

**Loss sentence.** "We registered a held-out test of seven causal alpha-trough trigger methods on OSF (osf.io/4r79m; erratum 1 submitted 2026-11-30, pending OSF approval), and our own kernel came fifth: its median paired error was 4.2° worse than calibrated ecHT's (Hodges–Lehmann; mean difference 4.7°), and it was better on only 1 of 40 subjects."

**Offer.** "What we have is the test bench: one shared gate, one latency model and one ground truth for every method, with tuning on separate development subjects and logged data access. If you send us a recording or your method, we'll build a scoring run for it next to the seven methods, with the code and logs open. It would be descriptive, not a held-out test, because our data are public."

**Limit.** "This is awake, eyes-closed resting EEG from one public dataset, replayed open-loop, so it says nothing about drowsiness or sleep; no stimulation artifact, amplifier saturation or blanking is simulated, and we have host timing only, with no hardware or power measurement."

---

## Active briefs

### Brief 1 — Phase-triggered TMS-EEG system vendors and labs
**Fit hypothesis** `[UNVERIFIED — NEEDS DATA]`: teams that sell or run EEG-triggered TMS need to know how much phase accuracy their trigger chain loses to latency, and have no neutral way to compare their estimator with published ones.
**Lead number:** "From 0 to 20 ms of actuation latency, our implementations of six published methods lose 4.0–6.7° of trough-phase accuracy, about 0.2–0.34° per millisecond on average (trigger rates not matched)." What phase error matters for their protocol is `[UNVERIFIED — NEEDS DATA: sourced tolerance for alpha/mu-triggered TMS]`; do not state one.
**Ask:** one recorded session with their measured end-to-end latency. A run at a latency other than 0, 10 or 20 ms is a new, descriptive cell (every method was tuned at 10 ms).
**Do not claim:** anything about TMS-evoked responses, closed-loop performance or clinical effect.
**Draft message (≈110 words):**
> [Loss sentence.] The part we think matters to you is latency: from 0 to 20 ms, our implementations of six published methods lose 4.0–6.7° of trough-phase accuracy on the same data, about 0.2–0.34° per millisecond. [Offer.] If you share a recording and your end-to-end latency, the run would include that latency as a new, descriptive cell. [Limit.] Would a 20-minute call be useful?

### Brief 2 — The c-ecHT authors
**Fit:** their method, run from their repository at a pinned commit, was statistically indistinguishable from the top-ranked method on a pre-registered held-out test and clearly ahead of ours. This is a fact from our results; only their interest in collaborating is `[UNVERIFIED]`.
**Ask:** (a) check how we ran their code: pinned commit, tuning grid, and the settings it chose (on a grid edge); (b) co-design the MPI-LEMON addendum as a separately registered OSF question.
**Do not claim:** that our result validates or refutes their paper; ours is a different dataset, latency model and gate.
**Draft message:**
> [Loss sentence.] Your c-ecHT, run from your repository at a pinned commit, was statistically indistinguishable from the top-ranked method (paired Hodges–Lehmann difference 0.02° in c-ecHT's favour, 95% interval 0.43° in its favour to 0.47° against; ranks are by mean and descriptive) and 4.2° ahead of ours by the same paired estimate. Before we cite it, we'd value your check of how we ran your code: the grid and chosen settings are in our frozen configuration. We'd also welcome your input on a second-dataset addendum, registered separately. [Limit.]

---

## Parked briefs (VC juror: four audiences dilute the wedge; send only if the founder reopens them)

### Parked A — EEG/BCI front-end chip applications engineering
**Fit hypothesis** `[UNVERIFIED — NEEDS DATA]`: applications engineers asked about phase-locked stimulation need a reference algorithm and a test bench, not a claim. Weak while the kernel ranks 5th and has no microcontroller measurement.
**What must be in any message to this audience:**
- Kernel output is bit-exact across C, Python and WebAssembly; **execution time is not characterised and is data-dependent** (DCD early exit; a per-AR-step 64-bit divide in `src/kernel/pl_ar.c` and a per-fire-candidate 64-bit divide in `src/kernel/pl_gate.c`, both variable-time library calls on Cortex-M).
- C11 plus the GCC/Clang `__builtin_clz*` extensions; int64 arithmetic throughout; operation counts are estimates, not reconciled.
- Memory, arm64 host `sizeof`: 2,560 B `pl_state_t` (includes an 8 B pointer) + 2,176 B `pl_config_t` (2,048 B of it constant tables that could be shared or held in flash) + 52 B per gate + 128 B stack; 32-bit target not measured. Host timing (M2): 0.54 µs median, 0.79 µs p99, 56 µs worst observed per sample.
- **Input contract for a recording:** at least 500 samples/s, at most 24-bit samples with the LSB stated in µV, an occipital channel plus mastoid or temporal references, eyes-closed rest. Other rates need resampling, which is outside the frozen protocol and makes the result descriptive only.

### Parked B — Sleep-onset neurotechnology teams
**Fit hypothesis** `[UNVERIFIED — NEEDS DATA]`. None of our numbers transfer: the data are awake. The only offer is the bench itself on a recording they supply, with the standard Limit sentence carrying the caveat.

---

## Founder decisions (2026-12-02)
| # | Decision |
|---|---|
| G5-1 | Option (a): the submitter's own recording, scored descriptively. A confirmatory comparison only under a new registration made before the evaluation subjects are named (option c). |
| G5-2 | Deferred. Accept no third-party recordings or code until written data-handling terms exist. |
| G5-3 | Contact line: https://github.com/MACVXACE/phaselock/issues (no personal email). Named targets: none yet; the founder supplies them. |
| G5-4 | Deferred to after v1.0. Until an intake path exists, the offer stays a bespoke, descriptive scoring run. |
| G5-5 | Publish aggregate counts of every scoring run and its outcome. |
| G5-6 | Success: one c-ecHT author reply or one recording received within 4 weeks of the initial send; otherwise reposition. |

## Decision options as drafted before the founder's choice
- **G5-1 What a submitted method is scored on.** The 40-subject held-out set is spent, and every dataset in play (ds004148, MPI-LEMON) is public, so an outside author could have developed on it.
  - (a) Their own recording, scored with the same offline ground truth. Descriptive. The protocol uses a calibration session and a separate scoring session per subject; a single-session variant must be defined.
  - (b) The 20 development subjects. Descriptive; the submitter must be held to the same development-only tuning.
  - (c) A confirmatory comparison needs the outside method registered and frozen **before** the evaluation subjects are named, or data the submitter cannot access.
  - Recommendation: offer (a) now, labelled descriptive; (c) only with a new registration.
- **G5-2 Data-handling terms** for received recordings and code (licence, de-identification, retention, who sees the report). `[UNVERIFIED — NEEDS DATA]`. Accept nothing before these exist.
- **G5-3 Named targets and a contact line.** The founder supplies them; the orchestrator does not search for or contact anyone.
- **G5-4 Build an intake path before outreach.** Today every method, the dataset, the montage and the latencies are hard-coded (`benchmarks/run_confirm.py`, `src/py/phaselock/pipeline.py`, `src/py/phaselock/data.py`). A third-party method would enter as a causal phase estimator (phase, amplitude, frequency per sample), not as fire decisions, so it goes through the shared gate. A local "run it yourself" mode would spare vendors from sending proprietary code.
- **G5-5 Publication of submitted results.** "Yours to publish or not" lets losses disappear. Options: publish aggregate counts of runs and outcomes, or state the file-drawer risk in every report.
- **G5-6 Success criterion and stop rule** for outreach, e.g. one c-ecHT author reply or one recording received within an agreed number of weeks, otherwise reposition.
