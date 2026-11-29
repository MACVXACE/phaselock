import numpy as np
from phaselock import gt

FS = 500


def sig(f=10.0, ph=0.7, T=30, noise=0.0, seed=0):
    t = np.arange(T * FS) / FS
    return np.cos(2 * np.pi * f * t + ph) + noise * np.random.default_rng(seed).normal(size=t.size), t


def err(est, f, ph, t):
    true = 2 * np.pi * f * t + ph
    m = gt.valid_mask(len(t), FS, 2.0)
    return np.abs(gt.wrap(est - true))[m]


def test_gt2_known_phase():
    x, t = sig()
    p, v, a = gt.gt2(x, FS)
    assert np.degrees(err(p, 10, 0.7, t)).max() < 1.0
    assert v[gt.valid_mask(len(t), FS, 2.0)].max() < 0.01


def test_gt2_variance_flags_noise():
    x, t = sig(noise=3.0)
    _, v, _ = gt.gt2(x, FS)
    assert v.mean() > 0.0


def test_gt1_gt4_known_phase():
    x, t = sig(f=9.5)
    assert np.degrees(err(gt.gt1(x, FS, 9.5)[0], 9.5, 0.7, t)).max() < 1.0
    assert np.degrees(err(gt.gt4(x, FS, 9.5)[0], 9.5, 0.7, t)).max() < 1.0


def test_gt3_landmarks_sinusoid():
    x, t = sig(f=10.0, ph=0.0)  # cos: peaks at phase 0, trough at pi
    p = gt.gt3(x, FS)
    m = gt.valid_mask(len(t), FS, 2.0) & np.isfinite(p)
    assert m.sum() > 0.8 * len(t)
    assert np.degrees(np.abs(gt.wrap(p - 2 * np.pi * 10 * t))[m]).max() < 3.0  # piecewise-linear vs sinusoid
    k = np.where(np.isclose(t, 1.0))[0][0]  # t=1s is a peak
    assert abs(gt.wrap(p[k])) < 1e-6 or abs(gt.wrap(p[k])) < 0.05


def test_gt3_noisy_monotone_cycles():
    x, t = sig(noise=0.5)
    p = gt.gt3(x, FS)
    d = np.diff(np.unwrap(p[np.isfinite(p)]))
    assert (d >= -1e-9).all()


def test_iaf():
    rng = np.random.default_rng(1)
    t = np.arange(120 * FS) / FS
    x = 1.0 / 1 * np.cumsum(rng.normal(size=t.size)) * 0.01 + rng.normal(size=t.size) + 3 * np.cos(2 * np.pi * 10.4 * t)
    assert abs(gt.iaf_estimate(x, FS) - 10.4) < 0.1
