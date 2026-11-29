import numpy as np
from phaselock import gate as G

FS = 500


def test_mask_depends_only_on_signal():
    rng = np.random.default_rng(0)
    x = rng.normal(size=20 * FS) * (1 + np.sin(np.arange(20 * FS) / 700) ** 2)
    env = G.shared_envelope(x, FS, 10.0)
    th = G.threshold_s1(env, FS)
    m1, m2 = G.shared_mask(x, FS, 10.0, th), G.shared_mask(x, FS, 10.0, th)
    assert G.mask_digest(m1) == G.mask_digest(m2)
    assert 0.3 < m1[2 * FS:].mean() < 0.7  # median threshold -> ~50% open
    assert np.array_equal(G.shared_envelope(x[:5000], FS, 10.0), env[:5000])  # causal


def test_fires_once_per_cycle_at_target():
    n = np.arange(10 * FS)
    f = 10.05  # avoids exact phase aliasing with the integer angle grid
    ph = (2 * np.pi * f * n / FS) % (2 * np.pi)
    g = G.Gate(mode=1, phi_target=32768, dphi_min_q8=int(6 / FS * 65536 * 256), dphi_max_q8=int(14 / FS * 65536 * 256))
    ang, dq = G.to_angle(ph), G.dphi_q8(np.full(len(n), f), FS)
    fires, offs, _ = G.run_gate(g, ang, dq, np.ones(len(n), bool), np.ones(len(n), np.uint8))
    assert abs(len(fires) - 10 * f) <= 3
    tphase = (2 * np.pi * f * fires / FS) % (2 * np.pi)
    assert np.abs(np.angle(np.exp(1j * (tphase - np.pi)))).max() < np.radians(8)
    assert (np.diff(fires) >= 0.8 * FS / f - 1).all()


def test_closed_mask_and_freq_collapse():
    g = G.Gate(mode=1, dphi_min_q8=1000, dphi_max_q8=10**9)
    assert g.step(65536 - 2, 20000000, 0)[0] == G.PL_ABS_GATE
    assert g.step(10, 500, 1)[0] == G.PL_ABS_FREQ and g.step(10, 0, 1)[0] == G.PL_ABS_FREQ


def test_own_gate_and_aci():
    g = G.Gate(mode=2, theta_tol=1000, score_bin_edges_q15=(100, 200, 300), aci_gamma_q16=6554, aci_alpha_q16=6554)
    g.q_hat = [500, 500, 5000, 5000]
    assert g.step(0, 10**7, 1, score=400)[0] == G.PL_ABS_GATE  # bin 3 q_hat > tol
    q0 = g.q_hat[0]
    g.label(0, 60000)  # miss -> q grows by ~gamma*(1-alpha)
    assert g.q_hat[0] > q0
    g.label(0, 0)      # cover -> q shrinks
    assert g.q_hat[0] < q0 + 6554 * (65536 - 6554) // 65536
