import numpy as np
from phaselock import compensate as C

FS = 500


def test_tracker_recovers_frequency():
    n = np.arange(20 * FS)
    ph = C.wrap(2 * np.pi * 10.3 * n / FS + 1.0)
    f = C.track_frequency(ph, FS)
    assert abs(f[-1] - 10.3) < 0.01 and np.isnan(f[0])


def test_tracker_gaps_and_clip():
    n = np.arange(20 * FS)
    ph = C.wrap(2 * np.pi * 10.3 * n / FS)
    ph[np.arange(len(n)) % 5 != 0] = np.nan
    assert abs(C.track_frequency(ph, FS)[-1] - 10.3) < 0.02
    assert C.track_frequency(C.wrap(2 * np.pi * 40 * n / FS), FS)[-1] == C.F_HI


def test_tracker_causal():
    rng = np.random.default_rng(0)
    ph = C.wrap(np.cumsum(rng.normal(0.12, 0.02, 3000)))
    assert np.array_equal(C.track_frequency(ph, FS)[:1500], C.track_frequency(ph[:1500], FS), equal_nan=True)


def test_compensation_rules():
    d = C.d_tot_s(FS, 0.010)
    assert np.isclose(d, 0.012)
    # non-forecaster: full advance; native with exact lead: nothing left to advance
    assert np.isclose(C.compensate("ecHT", 0.0, 10.0, FS, d), 2 * np.pi * 10 * 0.012 % (2 * np.pi))
    assert np.isclose(C.compensate("phastimate-AR", 0.0, 10.0, FS, d, ahead_samples=6), 0.0, atol=1e-12)
    # capped lead -> remainder advanced, no double count
    a = C.native_ahead(d, FS, 3)
    assert a == 3 and np.isclose(C.compensate("ETP", 0.0, 10.0, FS, d, a), 2 * np.pi * 10 * (0.012 - 0.006))


def test_native_split_beyond_horizon():
    k, res, beyond = C.native_split(0.032, 0.0, 0.008, 2)
    assert k == 2 and beyond and np.isclose(res, 0.016)
    k, res, beyond = C.native_split(0.012, 0.0, 0.008, 8)
    assert k == 2 and not beyond and np.isclose(res, -0.004)
