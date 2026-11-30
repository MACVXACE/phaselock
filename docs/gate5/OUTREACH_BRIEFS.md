# Outreach briefs (Gate 5)

**Status:** draft for jury and founder review, 2026-11-30. **Nothing here has been sent.** No company, person or job title is named: every fit below is a segment hypothesis, marked `[UNVERIFIED — NEEDS DATA]` until the founder confirms a named target and a dated, sourced reason to contact them.

**Positioning (VC juror's recommendation, approved by the founder):** an independent, pre-registered evaluation harness and latency-budgeting service for causal phase-triggering. **Not** a better estimator.

## Rules for every message
1. **Open with the loss.** Use the standard sentence (§0) before anything else.
2. **No "why now"** unless it cites a dated, sourced trigger (a paper, a product release, a public call). None has been verified yet, so no brief contains one.
3. **Banned:** "first", "beats", "state of the art", "calibrated abstention", "low-power", "MCU-ready", any cycle, power or price figure, and "sleep" except in the limitation line.
4. **Every number comes from the results files** (the one-pager's table and the two findings). No new numbers in messages.
5. **Cite the OSF registration with the erratum status:** "osf.io/4r79m (erratum submitted 2026-11-30, pending OSF approval)" until OSF approves it.
6. **Never offer to rerun the 40-subject held-out set.** It has been used once (see decision G5-1).

## 0. Standard sentences

**Loss sentence.** "We pre-registered a benchmark of seven causal alpha-trough trigger methods on OSF, and our own kernel came fifth: 4.2° worse than calibrated ecHT on 40 held-out subjects."

**Offer.** "What we have is the harness: one shared gate, matched tuning budgets, a latency model and a logged, frozen test protocol. Send us one recorded session or your trigger implementation, and we'll score it the same way and send you the full report. The result is yours to publish or not."

**Limit.** "This is awake, eyes-closed resting EEG from one public dataset, replayed open-loop; we have host timing only and no hardware or power measurement."

---

## Brief 1 — Phase-triggered TMS-EEG system vendors and labs
**Fit hypothesis** `[UNVERIFIED — NEEDS DATA]`: teams that sell or run EEG-triggered TMS need to know how much phase accuracy their trigger chain loses to latency and gating, and have no neutral way to compare their estimator with published ones.
**Lead number:** latency. "From 0 to 20 ms of actuation latency, six published methods lose 4.0–6.7° of trough-phase accuracy (trigger rates not matched); σ = 3 ms of jitter adds 1.1–2.0°."
**Ask:** their trigger implementation, or one recorded session plus their measured end-to-end latency, scored at their latency.
**Do not claim:** anything about TMS-evoked responses, closed-loop performance or clinical effect (open-loop replay; no stimulus).
**Draft message (≈110 words):**
> [Loss sentence.] The finding we think matters to you is the latency cost: from 0 to 20 ms, six published methods lose 4.0–6.7° of trough-phase accuracy on the same data. [Offer.] If you tell us your end-to-end latency, we'll score at that latency. [Limit.] Registration: osf.io/4r79m (erratum submitted 2026-11-30, pending OSF approval). Would a 20-minute call be useful?

## Brief 2 — EEG/BCI front-end chip applications engineering
**Fit hypothesis** `[UNVERIFIED — NEEDS DATA]`: applications engineers asked "can your part do phase-locked stimulation?" need a reference algorithm and a test bench, not a claim.
**Lead:** the reference kernel is deterministic, integer-only C11 with no heap in the kernel, bit-identical across C, Python and WebAssembly; 4,736 B of state and run-time configuration per channel (host build). Pair this with the ranking: it is a reference, not the most accurate method.
**Ask:** a recorded session from their evaluation board, or their reference firmware's trigger output, to score on the harness.
**Do not claim:** microcontroller timing, cycle counts, power or "MCU-ready". The only timing is host: 0.54 µs median per sample on a MacBook Air M2.
**Draft message:**
> [Loss sentence.] We also wrote a deterministic integer-only C11 reference kernel, bit-identical across C, Python and WebAssembly, with 4.7 kB of per-channel state and configuration. We haven't measured it on a microcontroller. [Offer.] A recording from your evaluation board would let us report how the published methods do on your front end. [Limit.]

## Brief 3 — The c-ecHT authors
**Fit hypothesis:** their method placed 2nd of 7 (27.10°, within 0.14° of the leader) on an independent, pre-registered held-out test that used their official code at a pinned commit. This is a fact from our results, not a guess; the `[UNVERIFIED]` part is only whether they want a collaboration.
**Ask:** (a) review our use of their code (pinned commit, tuning grid, the edge-of-grid settings); (b) co-design the MPI-LEMON addendum as a new, separately registered OSF question.
**Do not claim:** that our result validates or refutes their paper; ours is a different dataset, latency model and gate.
**Draft message:**
> [Loss sentence.] Your c-ecHT, run from your repository at a pinned commit, came 2nd of 7, 0.14° behind a Burg-AR reimplementation and 4.2° ahead of ours. Before we cite it, we'd like you to check how we ran your code: the tuning grid and the settings it chose are in our frozen configuration. We'd also welcome your input on a second-dataset addendum, registered separately. [Limit.]

## Brief 4 — Sleep-onset neurotechnology teams (send last)
**Fit hypothesis** `[UNVERIFIED — NEEDS DATA]`: teams that time stimulation to brain rhythms may want a neutral bench, but **our data are awake, so this result says nothing about their use case.**
**Ask:** only an offer to run the harness on a recording they supply; nothing about our accuracy transfers.
**Rule:** the word "sleep" appears only in the limitation line. Send only after Briefs 1–3, and only if the founder confirms a named target.
**Draft message:**
> [Loss sentence.] [Offer.] Our data are awake, eyes-closed resting EEG, so none of our numbers transfer to drowsiness or sleep; we have not tested that. If a recording of yours would be useful to score, we'd run it the same way. [Limit.]

---

## Open decisions for the founder
- **G5-1 What data a submitted method is scored on.** The 40-subject held-out set is spent. Options:
  - **(a) Their own recording**, scored with the same offline ground truth. Descriptive only; the data stay theirs.
  - **(b) The 20 public development subjects.** Descriptive only, and not held out: they could tune on them.
  - **(c) The MPI-LEMON addendum** as fresh held-out data under the same frozen protocol. This is the only route to a new confirmatory comparison; it needs a new OSF registration and the loader that does not exist yet.
  - Orchestrator recommendation: offer (a) and (b) now, clearly labelled descriptive, and (c) as the confirmatory route.
- **G5-2 Data-handling terms** for received recordings and code (licence, de-identification, retention, who can see the report). `[UNVERIFIED — NEEDS DATA]`. Nothing should be accepted before these exist.
- **G5-3 Named targets and contact line.** The founder supplies them; the orchestrator does not search for or contact anyone.
