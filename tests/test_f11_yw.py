"""F11 offline Yule-Walker reference: estimator recovers AR(2); chain with DCD estimator == oracle.run_oracle;
swapping in an identical weight sequence gives identical chains (the only difference is the estimator)."""
import numpy as np

from phaselock import ar_yw as A, kernel as K, oracle


def test_yw_recovers_ar2():
    rng = np.random.default_rng(0)
    a1, a2 = 1.3, -0.7                       # stable, complex poles
    n = 20000
    y = np.zeros(n)
    e = rng.standard_normal(n)
    for t in range(2, n):
        y[t] = a1 * y[t - 1] + a2 * y[t - 2] + e[t]
    w = A.yule_walker(y, 2)
    assert np.allclose(w, [a1, a2], atol=0.03), w
    w8 = A.yule_walker(y, 8)                 # over-specified order: extra weights ~ 0
    assert np.allclose(w8[:2], [a1, a2], atol=0.05) and np.abs(w8[2:]).max() < 0.05


def test_yw_degenerate_window_is_zero():
    assert np.all(A.yule_walker(np.zeros(100), 4) == 0)
    assert np.all(A.yule_walker(np.ones(3), 4) == 0)


def _sig(n=6000, seed=2):
    rng = np.random.default_rng(seed)
    t = np.arange(n) / 500
    return np.round(900 * np.cos(2 * np.pi * 10.2 * t + 0.3 * np.sin(2 * np.pi * 0.2 * t)) + 300 * rng.standard_normal(n)).astype(np.int32)


def test_chain_with_dcd_equals_oracle():
    cfg = K.design_config(L=16, P=9, D=2, half_bw=2.0, D_tot_s=0.011, phi_target=32768, warmup_s=2.0)
    x = _sig()
    o = oracle.run_oracle(x, cfg)
    c = A.run_chain(x, cfg, A.DCDEstimator(cfg))
    for k in ("phase_act", "amp", "dphi_q8", "flags"):
        assert np.array_equal(o[k], c[k]), k


class _Replay:
    def __init__(self, ws):
        self.ws, self.i = ws, 0

    def update(self, y, e, hist):
        w = self.ws[self.i]; self.i += 1
        return w


class _Record:
    def __init__(self, inner):
        self.inner, self.ws = inner, []

    def update(self, y, e, hist):
        w = self.inner.update(y, e, hist).copy(); self.ws.append(w)
        return w


def test_identical_weights_give_identical_chains():
    cfg = K.design_config(L=16, P=9, D=2, half_bw=2.0, D_tot_s=0.011, phi_target=32768, warmup_s=2.0)
    x = _sig()
    rec = _Record(A.YWEstimator(cfg))
    a = A.run_chain(x, cfg, rec)
    # replaying YW's weights through a different estimator object must give the same chain; DCD's own chain must differ
    b = A.run_chain(x, cfg, _Replay(rec.ws))
    for k in ("phase_act", "amp", "dphi_q8", "flags"):
        assert np.array_equal(a[k], b[k]), k
    d = A.run_chain(x, cfg, A.DCDEstimator(cfg))
    assert not np.array_equal(a["phase_act"], d["phase_act"])
