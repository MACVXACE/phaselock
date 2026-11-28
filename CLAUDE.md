# CLAUDE.md — TKS Iterate BCI build

Project-level rules. The global `~/.claude/CLAUDE.md` (think first, simplicity, surgical changes, goal-driven) applies on top of these.

## What this repo is
A multi-week reference system for ONE industrial bottleneck in neural signal processing, chosen at Gate 1. It must be cloneable, compilable, benchmarked on real public data, and inspectable in a live instrumentation UI.

## Gates (locked workflow)
| Gate | Artifact | Exit condition |
|---|---|---|
| 1 | Agent org, 3 candidates, jury verdicts, `docs/EXTERNAL_AUDIT_GATE_1.md` | Founder answers questions + approves one candidate |
| 2 | `SPEC.md` (pre-registered hypotheses, splits, budgets) + `DESIGN.md` | 3 jury verdicts + founder sign-off |
| 3 | Compiled core, SDK, tests, reproducible multi-dataset benchmarks | 3 jury verdicts + founder sign-off |
| 4 | Live instrumentation UI, impeccable + playwright QA | 3 jury verdicts + founder sign-off |
| 5 | Demo choreography, 1-pager, outreach briefs | Final jury |

- Never start the next gate without the founder's explicit written approval in the conversation.
- Every gate ends with `docs/EXTERNAL_AUDIT_GATE_<N>.md` (self-contained, for an independent second-model audit) and an entry in `docs/GATE_LOG.md`.
- A jury verdict of REJECT blocks the gate. CONDITIONAL PASS requires every fix-list item to be closed or explicitly waived by the founder, recorded in GATE_LOG.

## Evidence rules
- No fabricated citations, dataset statistics, power figures, prices, or regulatory statuses. Unverified → `[UNVERIFIED — NEEDS DATA]`.
- Verify library APIs (context7 or official docs) before writing code against them.
- A benchmark result exists only if a deterministic script wrote it to `benchmarks/results/` from real held-out data with subject- and session-disjoint splits. Docs cite the log line.
- Host (MacBook) timing ≠ MCU timing. Label every timing number.
- Failed pre-registered hypotheses are reported as failures.

## Engineering rules
- TDD for every kernel: failing test → implementation → bit-exact check against float64 reference.
- One compiled implementation; Python/WASM bind to it. No separate demo implementation.
- No heap in the per-sample path. Fixed-point formats documented per state variable.
- Commit per verified milestone; experimental spikes on separate branches/worktrees.

## Agents (`.claude/agents/`)
- opus: ceo-vision, cto-systems, cso-neuro, cfo-commercial, jury-hardware-principal, jury-reviewer-two, jury-deep-tech-vc
- sonnet: cxo-design-director, sub-literature-scout, sub-dsp-kernel, sub-benchmark-qa, sub-demo-frontend
- haiku: sub-test-runner
- Jurors and auditors are read-only (Read, Grep, Glob). They never get Write, Edit or Bash.

## Prior assets (do not rebuild)
- `~/bdn04-digital-twin` — 2-state Kalman observer + wetware twin (Streamlit).
- `~/Downloads/openbdn` — OpenBDN SDK: EQS-HBC baseband channel + NLMS equaliser, TPM key agreement, DNA codec (numerical model only).
- `~/Downloads/dcd-rls-eeg` — fixed-point Q15/Q30 ridge DCD-RLS vs NLMS. Pre-registered P1 on 23 real PhysioNet motion-artifact records FAILED (−2.116 dB vs NLMS); integer filter matches float64 within 0.04 dB.
- `~/Downloads/confbci` — conformal prediction for MI-BCI; on Liu2024 (50 acute stroke patients) cross-subject decoding is near chance, predictor abstains on ~60% of trials.
- `~/Downloads/stroke_rehab_bci` — CSP/Riemannian LOSO pipeline on Liu2024.
