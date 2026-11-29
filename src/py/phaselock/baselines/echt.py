"""ecHT (meegkit 0.2.0 ECHT) and c-ecHT (official Osmers & Kolossa code, vendor/cecHT) as causal streaming
baselines: the transform is applied to a sliding PAST window and the value at the window end is read.
Non-forecasters: latency is compensated by compensate.py (phase advance 2*pi*f_hat*D_tot).
c-ecHT repo: github.com/eosmers/cecHT (the eikeosmers/ URL resolves to the same commit 75cc65b); licence BSD-style, see vendor/cecHT/LICENSE.
Note: the repo README reads sample [0] of transform(); the endpoint-corrected sample is the LAST one (verified in tests)."""
import importlib.util
from pathlib import Path

import numpy as np

from ._win import stream

CECHT_PATH = Path(__file__).resolve().parents[4] / "vendor" / "cecHT" / "phase.py"


def _load_cecht():
    spec = importlib.util.spec_from_file_location("cecht_phase", CECHT_PATH)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.ECHT


class EchtBaseline:
    """meegkit.phase.ECHT on a sliding window; l_freq/h_freq = IAF -/+ half_bw."""
    name = "ecHT"

    def __init__(self, fs, iaf, half_bw=2.0, filt_order=1, window_s=1.0):
        from meegkit.phase import ECHT
        self.fs, self.W = fs, int(round(window_s * fs))
        self.echt = ECHT(iaf - half_bw, iaf + half_bw, fs, n_fft=self.W, filt_order=filt_order)
        self.echt.fit(np.zeros((self.W, 1)))

    def window(self, w):
        z = self.echt.transform(w)[self.W - 1, 0]
        return np.angle(z), np.abs(z)

    def run(self, x, step=1):
        return stream(x, self.W, step, self.window)


class CEchtBaseline(EchtBaseline):
    """Official c-ecHT (calibrated endpoint correction at f0 = calibration IAF)."""
    name = "c-ecHT"

    def __init__(self, fs, iaf, half_bw=2.0, filt_order=1, window_s=1.0):
        self.fs, self.W = fs, int(round(window_s * fs))
        self.echt = _load_cecht()(iaf - half_bw, iaf + half_bw, fs, fft_mode="exact", filt_order=filt_order,
                                  calibrate=True, f0=iaf)
        self.echt.fit(np.zeros((self.W, 1)))
