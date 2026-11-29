# Gate Log

| Gate | Date | Artifact | Jury (HW / R2 / VC) | Founder sign-off | Notes |
|---|---|---|---|---|---|
| 1 | 2026-11-29 | `docs/EXTERNAL_AUDIT_GATE_1.md`, `docs/gate1/CANDIDATES.md`, `.claude/agents/`, `CLAUDE.md` | A: COND ×3 · B: REJECT ×3 · C: REJECT ×3 | **APPROVED** 2026-11-29 (commit ad46726) | PHASELOCK, alpha, sleep onset. No MCU board. v1.0 by 2026-12-10. Losing outcome pre-registered. |
| 2 | 2026-11-29 | `SPEC.md` v0.3, `DESIGN.md` v0.2, `docs/EXTERNAL_AUDIT_GATE_2.md`, `docs/gate2/analysis/`, `docs/OSF_PREREGISTRATION.md` | Jury reviewed v0.1: COND / COND / COND (32 / 29 / 30) | **APPROVED** 2026-11-29 | H1a/H1b at α = 0.025 each. Burg-AR promoted to v1.0. ANPHY excluded (awake-only limitation). Founder waived the jury re-review of v0.2. OSF filing pending (founder). |

## Deviations / errata
- 2026-11-29: CANDIDATES.md §2A confused P (forgetting exponent) with L (taps) in the compute sketch. Erratum added after jury review. Scores left as the jury gave them.
- 2026-11-29: `jury-reviewer-two.md` description was truncated by an unquoted `#`. Now quoted.
- 2026-11-29: The jurors ran as read-only Explore agents (opus) that each loaded their persona file, because the new agent types do not load until a session starts. From Gate 2 they run as the named agent types.
- 2026-11-29 (G2): The orchestrator's SPEC v0.1 set the signal headroom to ±2²³ without re-deriving the overflow bounds. The hardware juror showed r ≈ 2⁶⁷ (int64 overflow). Fixed in v0.2 (|u| < 2¹⁵, bound table, T13).
- 2026-11-29 (G2): v0.1 claimed GT2 was "independent of every causal band". That was false (8–13 Hz equals the baseline FIRs). Corrected in v0.2.
- 2026-11-29 (G2): The quadrature stage changed from a Hilbert FIR to a two-sample quadrature, after measuring |H| = 0.74 at 10 Hz for 21 taps at 250 Hz (`docs/gate2/analysis/hilbert_fir_gain.out.txt`).
- 2026-11-29 (G3): T9 dev fidelity failed at 259ff91. Root causes fixed test-first: oracle did not clamp f̂ / select the kernel's LUT row; kernel biquad state rounded to integer LSB (now +8 fractional bits, int32); LUT index multiplier truncated (now Q24 int64); forecast rounded before quadrature (now +8 fractional bits). 7 golden hashes regenerated (kernel output legitimately changed). T9 still FAILS p99 ≤ 1° and amp SNR ≥ 40 dB on most subjects (DCD-RLS decision flips; integer mirror reproduces kernel bit-exactly). SPEC §3.3 format table needs an erratum (biquad/forecast carry 8 extra fraction bits). All tuning/extras/dev-eval results from 259ff91 and the frozen.json candidate are STALE (pre-fix kernel) and must be re-run.
- 2026-11-29 (G3): Founder approved four pre-filing decisions: extend all grids (matched sizes); keep H1a as superiority; T9 limits p99 ≤ 1.5° and amp SNR ≥ 30 dB (float-vs-float floor); write SPEC v0.4. SPEC v0.4 (SHA-256 1c6a184b…) adds §9.7 operational definitions and the §14 amendment log; `docs/OSF_PREREGISTRATION.md` regenerated from it. Dev re-tune on the extended grids started on the fixed kernel.
