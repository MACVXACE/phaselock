"""phastimate-AR: Python port of bnplab/phastimate (phastimate.m, MATLAB, Zrenner et al. 2018 style).
reimplementation — not numerically validated against original (no MATLAB/Octave).
Pipeline per call (as phastimate.m): demean window -> zero-phase FIR (8-13 Hz) -> drop `edge` samples at each
end -> aryule(order) -> forward prediction of iterations = edge + ceil(hilbertwindow/2) samples -> Hilbert on the
last `hilbertwindow` samples -> phase at (original end + offset). Native forecaster: `ahead` = offset_correction.
Durations scaled from the published 1 kHz setting to 500 Hz (FIR order 128->64, edge 64->32, Hilbert window 128->64);
the SPEC grid is window {250,500} x AR order {15,30}. Source MATLAB fetched from raw.githubusercontent.com (no licence file in repo)."""
import math

import numpy as np
from scipy.signal import firwin, hilbert

from ._win import aryule, ar_forecast, fir_zero_phase_window, stream


class PhastimateAR:
    name = "phastimate-AR"

    def __init__(self, fs, window=250, ar_order=30, fir_order=64, edge=32, hilbert_window=64, band=(8, 13)):
        self.W, self.ord, self.edge, self.hw = window, ar_order, edge, hilbert_window
        self.h = firwin(fir_order + 1, band, pass_zero=False, fs=fs, window="hamming")
        self.iterations = edge + math.ceil(hilbert_window / 2)

    def estimate(self, w, offset=0):
        if not 0 <= offset <= math.ceil(self.hw / 2):
            raise ValueError("offset (samples ahead) must be within the Hilbert half-window")
        x = w - w.mean()
        y = fir_zero_phase_window(x, self.h)[self.edge:len(w) - self.edge]
        full = np.concatenate([y, ar_forecast(y, aryule(y, self.ord), self.iterations)])
        an = hilbert(full[-self.hw:])
        i0 = self.hw - self.iterations + self.edge + offset - 1  # MATLAB 1-based index minus 1
        return np.angle(an[i0]), np.mean(np.abs(an))

    def run(self, x, step=1, ahead=0):
        return stream(x, self.W, step, lambda w: self.estimate(w, ahead))
