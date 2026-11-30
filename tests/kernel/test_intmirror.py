"""F-4(a): the pure-Python integer mirror (src/py/phaselock/intmirror.py) reproduces the C kernel's output stream, probe counters and
final AR weights BIT-EXACTLY, on real dev EEG (the committed T1 golden clip, frozen config), on synthetic signals incl. rail-to-rail
saturation, and on D = 1 / 2 / 4 configs. This is the test-time form of the "integer mirror is bit-exact" claim cited in SPEC 3.4 / A3."""
import os

import numpy as np
import pytest

from phaselock import kernel as K
from phaselock.intmirror import IntMirror

GOLD = os.path.join(K.ROOT, "tests", "golden")


def _compare(cfg, x):
    k = K.Kernel(cfg)
    a = k.process_block(x)
    m = IntMirror(cfg)
    b = m.process(x)
    for f in ("flags", "phase_act", "amp_q15", "dphi_q8", "score_q15"):
        bad = np.flatnonzero(a[f] != b[f])
        assert len(bad) == 0, f"{f} differs first at sample {bad[:3]}: C {a[f][bad[:3]]} mirror {b[f][bad[:3]]}"
    p = k.probe()
    assert m.probe_counts() == dict(n_u_sat=p.n_u_sat, n_e_sat=p.n_e_sat, n_w_clamp=p.n_w_clamp, n_updates=p.n_updates)
    assert list(p.w_q15)[:cfg.L] == m.w
    return a


def test_mirror_real_eeg_frozen_config():
    xin = np.frombuffer(open(os.path.join(GOLD, "real_eeg_sub01_s1_60s.in.i32"), "rb").read(), dtype="<i4")[:20 * 500]
    cfg = K.Config.from_buffer_copy(open(os.path.join(GOLD, "real_eeg_frozen_sub01.cfg.bin"), "rb").read())
    out = _compare(cfg, xin)
    assert (out["amp_q15"] > 0).any()


@pytest.mark.parametrize("D,L,P", [(1, 4, 8), (2, 8, 11), (4, 8, 7)])
def test_mirror_synthetic_with_saturation(D, L, P):
    rng = np.random.default_rng(3)
    n = 6000
    t = np.arange(n) / 500.0
    x = np.round(900 * np.cos(2 * np.pi * 10.3 * t) + 300 * rng.standard_normal(n)).astype(np.int64)
    x[2500:2600] = np.where(rng.integers(0, 2, 100) == 1, 8388607, -8388608)        # rail burst: u / biquad saturation paths
    x[4000:4100] = np.where(rng.integers(0, 2, 100) == 1, 2147483647, -2147483648)  # int32 extremes (input saturation)
    cfg = K.design_config(D=D, L=L, P=P, iaf=10.0, half_bw=2.0, k=2, warmup_s=1.0)
    out = _compare(cfg, x.astype(np.int32))
    assert (out["flags"] & K.SAT).any()
