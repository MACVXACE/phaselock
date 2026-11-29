"""Offline, full-record, NON-causal ground truths GT1-GT4 (SPEC §8) and IAF estimation.
Phase convention everywhere: 0 = peak, pi/2 = falling zero-crossing, pi = trough, 3pi/2 = rising.
All functions here may use zero-phase filtering; nothing in this module may be imported by a causal method."""
import numpy as np
from scipy import signal


def wrap(a):
    """Wrap to (-pi, pi]."""
    return np.angle(np.exp(1j * np.asarray(a)))


# ---------- IAF (calibration data only: the caller passes ONLY the calibration segment) ----------
def iaf_estimate(x, fs, lo=7.0, hi=13.0):
    """Individual alpha frequency: peak of the 1/f-corrected Welch PSD in [lo, hi], parabolic refinement."""
    f, p = signal.welch(x, fs=fs, nperseg=int(4 * fs), noverlap=int(2 * fs), detrend="constant")
    fit_m = ((f >= 2) & (f < 6)) | ((f > 15) & (f <= 40))
    A = np.vstack([np.ones(fit_m.sum()), np.log10(f[fit_m])]).T
    coef, *_ = np.linalg.lstsq(A, np.log10(p[fit_m]), rcond=None)
    res = np.log10(p[1:]) - (coef[0] + coef[1] * np.log10(f[1:]))
    ff = f[1:]
    band = np.where((ff >= lo) & (ff <= hi))[0]
    i = band[np.argmax(res[band])]
    if 0 < i < len(res) - 1:  # parabolic interpolation
        y0, y1, y2 = res[i - 1], res[i], res[i + 1]
        d = y0 - 2 * y1 + y2
        off = 0.5 * (y0 - y2) / d if d != 0 else 0.0
        return float(ff[i] + off * (ff[1] - ff[0]))
    return float(ff[i])


# ---------- building blocks ----------
def _fir_zero_phase(x, taps):
    return signal.fftconvolve(x, taps, mode="same")  # symmetric FIR, centred -> zero phase


def _analytic(y):
    return signal.hilbert(y)


def _bandpass_variants(fs, lo, hi):
    """Five zero-phase band-pass operators (SPEC §8 GT2): windowed FIR, least-squares FIR, Butterworth,
    Chebyshev-I, elliptic. FIR are single-pass symmetric; IIR use sosfiltfilt."""
    nt = int(fs) | 1  # 1 s, odd
    h_win = signal.firwin(nt, [lo, hi], pass_zero=False, fs=fs, window="hamming")
    tw = 1.0  # transition width Hz
    h_ls = signal.firls(nt, [0, lo - tw, lo, hi, hi + tw, fs / 2], [0, 0, 1, 1, 0, 0], fs=fs)
    sos_b = signal.butter(4, [lo, hi], btype="band", fs=fs, output="sos")
    sos_c = signal.cheby1(3, 0.5, [lo, hi], btype="band", fs=fs, output="sos")
    sos_e = signal.ellip(3, 0.5, 40, [lo, hi], btype="band", fs=fs, output="sos")
    return [lambda x: _fir_zero_phase(x, h_win), lambda x: _fir_zero_phase(x, h_ls),
            lambda x: signal.sosfiltfilt(sos_b, x), lambda x: signal.sosfiltfilt(sos_c, x),
            lambda x: signal.sosfiltfilt(sos_e, x)]


# ---------- GT2 (primary) ----------
def gt2(x, fs, lo=7.0, hi=14.0):
    """Circular mean of 5 zero-phase filter ensemble at lo-hi. Returns (phase, circ_var, amp_mean)."""
    x = np.asarray(x, float) - np.mean(x)
    an = np.array([_analytic(f(x)) for f in _bandpass_variants(fs, lo, hi)])
    m = np.mean(an / np.abs(an), axis=0)
    return np.angle(m), 1.0 - np.abs(m), np.mean(np.abs(an), axis=0)


# ---------- GT1 ----------
def gt1(x, fs, iaf_full, half_bw=2.0):
    """Zero-phase FIR at IAF_full +/- half_bw, then Hilbert. Returns (phase, amp)."""
    x = np.asarray(x, float) - np.mean(x)
    h = signal.firwin(int(fs) | 1, [iaf_full - half_bw, iaf_full + half_bw], pass_zero=False, fs=fs, window="hamming")
    an = _analytic(_fir_zero_phase(x, h))
    return np.angle(an), np.abs(an)


# ---------- GT4 ----------
def morlet(f, fs, n_cycles=7):
    sigma = n_cycles / (2 * np.pi * f)
    t = np.arange(-int(4 * sigma * fs), int(4 * sigma * fs) + 1) / fs  # odd length, centred
    w = np.exp(2j * np.pi * f * t) * np.exp(-t ** 2 / (2 * sigma ** 2))
    return w / np.sum(np.abs(w))


def gt4(x, fs, iaf_full, n_cycles=7):
    """Complex Morlet, 7 cycles, centred at IAF. Returns (phase, amp)."""
    x = np.asarray(x, float) - np.mean(x)
    z = signal.fftconvolve(x, morlet(iaf_full, fs, n_cycles), mode="same")
    return np.angle(z), np.abs(z)


# ---------- GT3 (shape-aware cycle landmarks) ----------
def _extrema(y, fs, fmax=16.0):
    d = max(int(fs / fmax), 1)
    pk, _ = signal.find_peaks(y, distance=d)
    tr, _ = signal.find_peaks(-y, distance=d)
    ev = sorted([(i, 0) for i in pk] + [(i, 1) for i in tr])  # type 0 peak, 1 trough
    out = []
    for i, t in ev:  # enforce alternation: of two same-type neighbours keep the more extreme
        if out and out[-1][1] == t:
            if (t == 0 and y[i] > y[out[-1][0]]) or (t == 1 and y[i] < y[out[-1][0]]):
                out[-1] = (i, t)
        else:
            out.append((i, t))
    return out


def gt3(x, fs, lo=1.0, hi=40.0):
    """Piecewise-linear phase between cycle landmarks on a 1-40 Hz zero-phase signal.
    Peak 0, falling zero-crossing pi/2, trough pi, rising zero-crossing 3pi/2. NaN outside first..last landmark."""
    x = np.asarray(x, float) - np.mean(x)
    y = signal.sosfiltfilt(signal.butter(4, [lo, hi], btype="band", fs=fs, output="sos"), x)
    ex = _extrema(y, fs)
    if len(ex) < 3:
        return np.full(len(x), np.nan)
    base = 0.0 if ex[0][1] == 0 else np.pi  # extremes alternate, so phase of extreme k is base + k*pi
    t_l, p_l = [], []
    for k, ((i, _), (j, _)) in enumerate(zip(ex[:-1], ex[1:])):
        t_l.append(float(i)); p_l.append(base + k * np.pi)
        seg = y[i:j + 1]
        s = np.where(np.sign(seg[:-1]) != np.sign(seg[1:]))[0]
        if len(s):  # zero-crossing between the two extremes (absent if both lie on one side of zero)
            q = s[0]
            t_l.append(i + q + seg[q] / (seg[q] - seg[q + 1])); p_l.append(base + k * np.pi + np.pi / 2)
    t_l.append(float(ex[-1][0])); p_l.append(base + (len(ex) - 1) * np.pi)
    n = np.arange(len(x))
    return wrap(np.interp(n, t_l, p_l, left=np.nan, right=np.nan))


def valid_mask(n, fs, margin_s=1.0):
    """Edge samples excluded from scoring: zero-phase filters are unreliable within margin of the record ends."""
    m = np.zeros(n, bool)
    k = int(margin_s * fs)
    m[k:n - k] = True
    return m
