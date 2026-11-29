import numpy as np
from phaselock import conformal as CF, gate as G

FS = 500


def test_label_uses_only_window_up_to_t_plus_dlab():
    rng = np.random.default_rng(0)
    x = rng.normal(size=5000)
    w, H = CF.label_kernel(10.0, FS)
    ta = 2000
    a = CF.label_err_angle(x, ta, w, H)
    y = x.copy()
    y[ta + H + 1:] = 1e6          # corrupt everything after t_a + D_lab
    assert CF.label_err_angle(y, ta, w, H) == a
    y[ta + H] += 5.0              # but a sample inside the window matters
    assert CF.label_err_angle(y, ta, w, H) != a


def test_label_known_phase():
    t = np.arange(5000) / FS
    x = np.cos(2 * np.pi * 10 * t + 0.0)
    w, H = CF.label_kernel(10.0, FS)
    ta = int(np.where(np.isclose(t % 0.1, 0.05, atol=1e-9))[0][50])  # a trough (phase pi)
    assert CF.label_err_angle(x, ta, w, H) < 200  # < 1.1 degrees


def test_match_theta():
    v = np.array([100, 200, 300, 400, 500])
    assert CF.match_theta(v, 3) == 300 and CF.match_theta(v, 0) == 100


def test_own_gate_blocks_high_qhat_and_labels_are_delayed():
    n = 20 * FS
    f = 10.05
    ph = (2 * np.pi * f * np.arange(n) / FS) % (2 * np.pi)
    st = dict(ang=G.to_angle(ph), dq=G.dphi_q8(np.full(n, f), FS), valid=np.ones(n, bool), score=np.full(n, 100))
    x = np.cos(2 * np.pi * f * np.arange(n) / FS + np.pi / 2 * 0)  # label sees phase 0 when target pi expected -> large errors
    gk = dict(phi_target=32768, refractory_frac_q8=205, dphi_min_q8=int(6 / FS * 65536 * 256),
              dphi_max_q8=int(14 / FS * 65536 * 256))
    r = CF.run_own(st, x, f, FS, 6, [200, 300, 400], 65535, [16384] * 4, gk)
    assert len(r["cand_t"]) > 150 and len(r["fires"]) == len(r["cand_t"])
    first_label_at = r["n_labels"]
    assert first_label_at > 100
    r2 = CF.run_own(st, x, f, FS, 6, [200, 300, 400], 1000, [16384] * 4, gk)  # q_hat starts above theta -> blocked until labels shrink it
    assert len(r2["fires"]) < len(r["fires"])
