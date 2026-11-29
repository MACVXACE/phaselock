import numpy as np
from phaselock.baselines import _win


def test_ar_forecast_matches_loop():
    rng = np.random.default_rng(0)
    y = rng.normal(size=100)
    phi = np.array([0.5, -0.3, 0.1])
    out = list(y)
    for _ in range(20):
        out.append(sum(phi[k] * out[-1 - k] for k in range(3)))
    assert np.allclose(_win.ar_forecast(y, phi, 20), out[100:])


def test_aryule_burg_recover_ar2():
    rng = np.random.default_rng(1)
    e = rng.normal(size=20000)
    x = np.zeros_like(e)
    for n in range(2, len(e)):
        x[n] = 1.2 * x[n - 1] - 0.6 * x[n - 2] + e[n]
    assert np.allclose(_win.aryule(x, 2), [1.2, -0.6], atol=0.03)
    assert np.allclose(_win.burg(x, 2), [1.2, -0.6], atol=0.03)


def test_fir_zero_phase_window_no_shift():
    from scipy.signal import firwin
    fs = 500
    t = np.arange(400) / fs
    x = np.cos(2 * np.pi * 10 * t + 0.4)
    y = _win.fir_zero_phase_window(x, firwin(65, [8, 13], pass_zero=False, fs=fs))
    assert np.abs(y[100:300] - x[100:300]).max() < 0.1
