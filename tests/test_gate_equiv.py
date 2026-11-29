"""T14 (unit level): the C pl_gate_step/pl_gate_label and the Python reference agree on every output."""
import numpy as np
import pytest
from phaselock import gate as G

K = pytest.importorskip("phaselock.kernel")
from phaselock.gate_c import CGate  # noqa: E402

FS = 500
KW = dict(phi_target=32768, refractory_frac_q8=205, dphi_min_q8=int(6 / FS * 65536 * 256),
          dphi_max_q8=int(14 / FS * 65536 * 256))


def stream(seed, n=30000):
    rng = np.random.default_rng(seed)
    f = np.clip(10 + np.cumsum(rng.normal(0, 0.02, n)), 4, 16)  # wanders outside the 6-14 band at times
    ph = np.cumsum(f / FS * 65536) + rng.normal(0, 300, n)
    return (np.round(ph).astype(np.int64) % 65536).astype(np.uint16), np.round(f / FS * 65536 * 256).astype(np.int64)


@pytest.mark.parametrize("mode", [0, 1, 2])
def test_c_equals_python(mode):
    ang, dq = stream(mode)
    rng = np.random.default_rng(9)
    mask = (rng.random(len(ang)) < 0.5).astype(np.uint8)
    score = rng.integers(0, 40000, len(ang))
    valid = rng.random(len(ang)) < 0.97
    kw = dict(KW, mode=mode, score_bin_edges_q15=(10000, 20000, 30000), theta_tol=9000, aci_gamma_q16=655)
    py, c = G.Gate(**kw), CGate(**kw)
    q0 = [3000, 8000, 12000, 20000]
    py.q_hat, c.q_hat = list(q0), list(q0)
    rp = G.run_gate(py, ang, dq, valid, mask, score)
    rc = G.run_gate(c, ang, dq, valid, mask, score)
    assert np.array_equal(rp[2], rc[2]) and np.array_equal(rp[1], rc[1]) and np.array_equal(rp[0], rc[0])
    assert len(rp[0]) > 100
    for b, e in [(0, 60000), (1, 0), (2, 5), (3, 65535), (0, 100)] * 50:  # ACI labels incl. saturation
        py.label(b, e); c.label(b, e)
    assert py.q_hat == c.q_hat
