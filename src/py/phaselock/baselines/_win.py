"""Window-local helpers shared by the causal baselines. Everything here operates on a PAST window handed in
by the caller; no function sees samples after the window end. (No filtfilt/resample_poly: T15.)"""
import numpy as np
from scipy.linalg import solve_toeplitz
from scipy.signal import lfilter, lfiltic


def stream(x, W, step, fn):
    """Apply fn(window)->(phase, amp) to x[t-W+1:t+1] at t = W-1, W-1+step, ... ; NaN elsewhere."""
    x = np.asarray(x, float)
    ph = np.full(len(x), np.nan)
    am = np.full(len(x), np.nan)
    for t in range(W - 1, len(x), step):
        ph[t], am[t] = fn(x[t - W + 1:t + 1])
    return ph, am


def fir_zero_phase_window(x, h):
    """Forward-backward FIR on ONE window with odd-reflection padding of 3*(len(h)-1) (MATLAB filtfilt
    convention, zero initial state). Equivalent in intent to filtfilt(D, window) in phastimate.m."""
    L = len(h)
    pad = 3 * (L - 1)
    if len(x) <= pad:
        raise ValueError(f"window ({len(x)}) must exceed 3*(len(h)-1)={pad}")
    y = np.concatenate([2 * x[0] - x[pad:0:-1], x, 2 * x[-1] - x[-2:-pad - 2:-1]])
    y = np.convolve(y, h)[:len(y)]
    y = np.convolve(y[::-1], h)[:len(y)][::-1]
    return y[pad:-pad]


def aryule(x, p):
    """Yule-Walker AR(p) with biased autocorrelation (as MATLAB aryule). Returns phi: x[n] = sum phi_k x[n-k]."""
    n = len(x)
    r = np.array([np.dot(x[:n - k], x[k:]) / n for k in range(p + 1)])
    return solve_toeplitz(r[:p], r[1:p + 1])


def burg(x, p):
    """Burg AR(p). Returns phi: x[n] = sum phi_k x[n-k]. Always stable."""
    f, b = x[1:].astype(float), x[:-1].astype(float)
    a = np.array([1.0])
    for _ in range(p):
        k = -2.0 * np.dot(f, b) / (np.dot(f, f) + np.dot(b, b) + 1e-300)
        a = np.concatenate([a, [0.0]]) + k * np.concatenate([[0.0], a[::-1]])
        f, b = (f + k * b)[1:], (b + k * f)[:-1]
    return -a[1:]


def ar_forecast(y, phi, h):
    """h-step free-run AR forecast from the end of y (zero-input response of the AR recursion)."""
    p = len(phi)
    den = np.concatenate([[1.0], -phi])
    zi = lfiltic([1.0], den, y[-1:-p - 1:-1])
    return lfilter([1.0], den, np.zeros(h), zi=zi)[0]
