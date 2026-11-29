"""SPEC §4 per-class latency compensation and the ONE shared S9-style frequency tracker.
Every method's phase stream goes through the same tracker code with the same parameters."""
import math

import numpy as np

TWO_PI = 2 * np.pi
F_LO, F_HI = 6.0, 14.0   # in-band limits (SPEC §3.1 S11, header dphi_min/max)
P_F = 7                  # shared tracker EWMA exponent (frozen config; same for all methods)
NATIVE = {"PHASELOCK", "phastimate-AR", "ETP", "Burg-AR"}
NON_FORECASTERS = {"ecHT", "c-ecHT", "Fourier"}


def wrap(a):
    return np.angle(np.exp(1j * np.asarray(a)))


def track_frequency(phase, fs, p_f=P_F):
    """S9: dphi <- dphi + (wrap(phi_m - phi_{m-1}) - dphi) * 2^-p_f, causal, per sample.
    phase: radians, NaN where the method produced no estimate (held); gaps are divided by the gap length.
    Returns f_hat (Hz) per sample, clipped to [F_LO, F_HI]; NaN before the first two valid samples."""
    phase = np.asarray(phase, float)
    f = np.full(len(phase), np.nan)
    d, last_i, a = None, None, 2.0 ** -p_f
    for i in range(len(phase)):
        if np.isfinite(phase[i]):
            if last_i is not None:
                inc = wrap(phase[i] - phase[last_i]) / (i - last_i)
                d = inc if d is None else d + (inc - d) * a
            last_i = i
        if d is not None:
            f[i] = min(max(d * fs / TWO_PI, F_LO), F_HI)
    return f


def d_tot_s(fs, d_act_s, d_cmp_samples=1):
    """One fixed D_cmp (1 input sample) + actuation latency. D_adc = 0 (unknown, stated limitation)."""
    return d_cmp_samples / fs + d_act_s


def native_split(d_tot, tau_comp, t_ar, k_max):
    """PHASELOCK rule: k = min(ceil((D_tot - tau_comp)/T_ar), k_max); residual = D_tot - k*T_ar - tau_comp
    (advanced by 2*pi*f_hat*residual). Returns (k, residual_s, beyond_horizon)."""
    k = min(max(math.ceil((d_tot - tau_comp) / t_ar - 1e-12), 0), k_max)
    return k, d_tot - k * t_ar - tau_comp, (d_tot - tau_comp) > k_max * t_ar + 1e-12


def compensate(method, phase, fhat, fs, d_tot, ahead_samples=0):
    """Phase at the actuation instant.
    Non-forecasters: phase_now + 2*pi*f_hat*D_tot.
    Native forecasters: `phase` already forecast `ahead_samples` ahead; only the remainder D_tot - ahead/fs is advanced."""
    if method in NON_FORECASTERS:
        if ahead_samples:
            raise ValueError("non-forecasters take no native lead")
        rem = d_tot
    elif method in NATIVE:
        rem = d_tot - ahead_samples / fs
    else:
        raise ValueError(f"unknown method class: {method}")
    return wrap(np.asarray(phase) + TWO_PI * np.asarray(fhat) * rem)


def native_ahead(d_tot, fs, max_ahead):
    """Integer sample lead a native forecaster is asked for; capped at its horizon (rest goes to the advance)."""
    return int(min(round(d_tot * fs), max_ahead))
