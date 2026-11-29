"""T16: each baseline recovers a known phase on a 20 dB-SNR sinusoid (10.2 Hz, 500 Hz) within a stated tolerance:
max |error| <= TOL_MAX degrees over all evaluated samples (after 3 s warm-up) and |mean error| <= TOL_BIAS."""
import numpy as np
import pytest
from phaselock.baselines.burg_ar import BurgAR
from phaselock.baselines.cl_phase import ETPBaseline, FourierBaseline, etp_train, mypeakseek
from phaselock.baselines.echt import CEchtBaseline, EchtBaseline
from phaselock.baselines.phastimate_ar import PhastimateAR

FS, F, PH0 = 500, 10.2, 0.5
TOL_MAX, TOL_BIAS = 20.0, 8.0
t = np.arange(40 * FS) / FS
x = np.cos(2 * np.pi * F * t + PH0) + 0.0707 * np.random.default_rng(0).normal(size=t.size)


def errors(ph, ahead=0):
    true = 2 * np.pi * F * (t + ahead / FS) + PH0
    m = np.isfinite(ph)
    m[:3 * FS] = False
    assert m.sum() > 100
    return np.degrees(np.angle(np.exp(1j * (ph - true)))[m])


def check(ph, ahead=0, tol_max=TOL_MAX):
    e = errors(ph, ahead)
    assert np.abs(e).max() <= tol_max and abs(e.mean()) <= TOL_BIAS


def test_echt():
    check(EchtBaseline(FS, F, 2, 1, 1.0).run(x, step=25)[0])


def test_cecht():
    check(CEchtBaseline(FS, F, 2, 1, 1.0).run(x, step=25)[0], tol_max=10.0)


def test_echt_window_end_matches_meegkit_batch():
    from meegkit.phase import ECHT
    W = 500
    ph, _ = EchtBaseline(FS, F, 2, 2, 1.0).run(x, step=1000)
    k = np.where(np.isfinite(ph))[0][3]
    batch = ECHT(F - 2, F + 2, FS, n_fft=W, filt_order=2).fit_transform(x[k - W + 1:k + 1, None])
    assert np.isclose(ph[k], np.angle(batch[-1, 0]), atol=1e-12)


@pytest.mark.parametrize("ahead", [0, 10])
def test_phastimate(ahead):
    check(PhastimateAR(FS).run(x, step=25, ahead=ahead)[0], ahead)


def test_fourier():
    check(FourierBaseline(FS, 1.0).run(x, step=25)[0])


@pytest.mark.parametrize("ahead", [0, 10])
def test_burg(ahead):
    check(BurgAR(FS, F).run(x, step=25, ahead=ahead)[0], ahead)


@pytest.mark.parametrize("ahead", [0, 10])
def test_etp(ahead):
    cyc = etp_train(x[:30 * FS * 1], FS, train_s=15, data_s=30)  # short synthetic calibration
    assert abs(cyc - FS / F) <= 2
    check(ETPBaseline(FS, cyc).run(x, step=25, ahead=ahead)[0], ahead)


def test_mypeakseek_drops_lower_close_peak():
    y = np.array([0, 1, 0, 2, 0, 0, 0, 3, 0.0])
    assert list(mypeakseek(y, 3)) == [3, 7]
