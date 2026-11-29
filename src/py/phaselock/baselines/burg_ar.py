"""Burg-AR: reimplementation of arXiv:2611.05374 (Martinez-Kay et al., 'BOB', Nov 2026) from the paper text (no code released).
reimplementation — not numerically validated against original; Bayesian optimisation replaced by the pre-registered dev grid.
Per call: causal biquad band-pass (2nd-order Butterworth band-pass, IAF +/- half_bw) run forward over the stream
-> last N = C*fs filtered samples -> Burg AR(p) -> extrapolate P samples (eq. 10) -> z = 1 mode: backward pass of the same
biquad over the (already forward-filtered) padded window -> Hilbert -> phase at index N-1+ahead (eq. 13).
Choices not fixed by the text, set here and logged: biquad = Butterworth (paper tunes fc and tau of its own biquad);
P = ahead + 0.15 s (backward-filter settling pad). Native forecaster: `ahead` in samples."""
import numpy as np
from scipy.signal import butter, hilbert, sosfilt

from ._win import ar_forecast, burg


class BurgAR:
    name = "Burg-AR"

    def __init__(self, fs, iaf, half_bw=2.0, order=20, context_s=1.0, pad_margin_s=0.15):
        self.fs, self.p, self.N = fs, order, int(round(context_s * fs))
        self.margin = int(round(pad_margin_s * fs))
        self.sos = butter(1, [iaf - half_bw, iaf + half_bw], btype="band", fs=fs, output="sos")  # 1 biquad

    def run(self, x, step=1, ahead=0):
        x = np.asarray(x, float)
        xf = sosfilt(self.sos, x)  # causal forward filter over the stream; xf[n] depends on x[:n+1]
        n = len(x)
        ph = np.full(n, np.nan)
        am = np.full(n, np.nan)
        P = ahead + self.margin
        for t in range(self.N - 1, n, step):
            ctx = xf[t - self.N + 1:t + 1]
            ctx = ctx - ctx.mean()
            ext = ar_forecast(ctx, burg(ctx, self.p), P)
            xt = np.concatenate([ctx, ext])
            xzp = sosfilt(self.sos, xt[::-1])[::-1]  # backward pass -> zero-phase reconstruction (z = 1)
            an = hilbert(xzp)
            ph[t] = np.angle(an[self.N - 1 + ahead])
            am[t] = abs(an[self.N - 1 + ahead])
        return ph, am
