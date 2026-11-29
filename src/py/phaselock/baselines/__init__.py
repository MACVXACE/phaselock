"""Causal streaming baselines (SPEC §7.1). Each class exposes run(x, step=1[, ahead]) -> (phase, amp):
phase[n] (radians, 0 = peak) is computed from x[:n+1] ONLY (tested by prefix-invariance in tests/test_leakage.py).
Entries are NaN until the first full window and at samples skipped by `step`."""
