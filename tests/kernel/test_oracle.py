"""Oracle-side unit tests. The oracle must use the same in-band frequency the kernel's LUTs index (clamped to 6..14 Hz)."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src", "py"))
from phaselock import kernel as K, oracle  # noqa: E402

FS = 500


def test_oracle_lut_frequency_is_clamped():
    """Kernel: idx = clamp(round((dphi - dphi_min) * 255 / (dphi_max - dphi_min)), 0, 255) -> cos/csc LUTs span 6..14 Hz.
    The oracle used the unclamped tracked f_hat (0.67 Hz median on sub-01) in sin/cos; it must clamp like the LUT range."""
    to_dphi = lambda f: f / FS * 65536.0           # Hz -> angle units per input sample
    assert oracle.lut_frequency(to_dphi(0.67), FS) == K.F_LO
    assert oracle.lut_frequency(to_dphi(40.0), FS) == K.F_HI
    assert oracle.lut_frequency(to_dphi(10.0), FS) == 10.0


def test_oracle_matches_kernel_when_tracker_out_of_band():
    """3 Hz sinusoid: the tracker settles below 6 Hz; amplitude from the oracle must agree with the kernel (both use 6 Hz LUT row)."""
    t = np.arange(40 * FS) / FS
    x = np.round(900 * np.cos(2 * np.pi * 3.0 * t) + 5 * np.random.default_rng(3).standard_normal(len(t))).astype(np.int32)
    cfg = K.design_config(half_bw=5.0, phi_target=0)
    fx = K.Kernel(cfg).process_block(x)
    o = oracle.run_oracle(x, cfg)
    s = 10 * FS
    ok = (fx["flags"][s:] & K.ABS_FCAST) == 0
    assert ok.mean() > 0.5
    a, b = fx["amp_q15"][s:][ok].astype(float), o["amp"][s:][ok]
    snr = 10 * np.log10(np.sum(b**2) / max(np.sum((a - b) ** 2), 1e-12))
    assert snr > 30.0, snr


def _kernel_idx(cfg, dphi_q8):
    """pl_lut_index: idx = clamp(asr_round((dphi_q8 - dphi_min_q8) * idx_mul, 24), 0, 255), idx_mul = (255<<24)/(max-min)."""
    idx_mul = (255 << 24) // (cfg.dphi_max_q8 - cfg.dphi_min_q8)
    return min(max(((dphi_q8 - cfg.dphi_min_q8) * idx_mul + (1 << 23)) >> 24, 0), 255)


def test_oracle_uses_the_kernel_lut_row_not_the_continuous_frequency():
    """The kernel selects ONE LUT row (nearest of 256 bins over 6..14 Hz) for cos, 1/sin and the band-pass phase. The oracle must use
    the same row (bin-centre frequency), not the continuous f_hat with interpolated phase."""
    cfg = K.design_config(iaf=10.0, half_bw=2.0)
    rng = np.random.default_rng(2)
    for f in list(rng.uniform(4.0, 16.0, 200)) + [6.0, 14.0, 10.0]:
        dphi_q8 = int(round(f / FS * 65536 * 256))
        want = _kernel_idx(cfg, dphi_q8)
        fi = (min(max(f, K.F_LO), K.F_HI) - K.F_LO) / (K.F_HI - K.F_LO) * (K.LUT_N - 1)
        if abs((fi % 1.0) - 0.5) < 0.02:      # idx_mul is truncated to Q24 (6e-5 relative): ties may fall either way
            continue
        got = oracle.lut_index(dphi_q8 / 256.0, FS)
        assert abs(got - want) <= 0, (f, got, want)
        assert oracle.lut_bin_frequency(got) == K.F_LO + got * (K.F_HI - K.F_LO) / (K.LUT_N - 1)


def test_oracle_y_noise_hook():
    """F-4: y_noise=None or all-zero leaves the oracle unchanged; a nonzero perturbation of the AR-stage input changes its output."""
    t = np.arange(12 * FS) / FS
    x = np.round(900 * np.cos(2 * np.pi * 10.0 * t) + 100 * np.random.default_rng(5).standard_normal(len(t))).astype(np.int32)
    cfg = K.design_config(phi_target=0)
    a = oracle.run_oracle(x, cfg)
    z = oracle.run_oracle(x, cfg, y_noise=np.zeros(len(x)))
    n = oracle.run_oracle(x, cfg, y_noise=np.random.default_rng(1).uniform(-0.5, 0.5, len(x)))
    assert np.array_equal(a["phase_act"], z["phase_act"]) and np.array_equal(a["amp"], z["amp"])
    assert not np.array_equal(a["phase_act"], n["phase_act"])
