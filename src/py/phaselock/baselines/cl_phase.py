"""Fourier and ETP baselines: Python ports of OpitzLab/CL-phase (MIT; FFT/Closed_Loop_FFT.m, ETP/*.m).
reimplementation — not numerically validated against original (no MATLAB/Octave).
Adaptations: the MATLAB scripts run on 1 kHz data with window fs/2; here 500 Hz and a grid window (SPEC §7.1).
FieldTrip ft_preproc_bandpassfilter(FIR twopass) is replaced by firwin + window-local zero-phase FIR; its default
order 3*fix(fs/8) is capped so the window exceeds 3*order [UNVERIFIED: FieldTrip's own cap rule not checked].
Fourier = non-forecaster (compensate.py advances phase). ETP = native forecaster (phase advances linearly at 2*pi/fullCycle per sample).
ETP phase convention: the detected peak of the brick-wall-filtered window is phase 0; phase(n) = 2*pi*(n-peak)/fullCycle."""
import numpy as np
from scipy.signal import firwin, hilbert

from ._win import fir_zero_phase_window, stream

BAND = (8.0, 13.0)


def _bandpass_fir(fs, W):
    order = min(3 * int(fs / BAND[0]), (W - 1) // 3 - 1)
    order -= order % 2  # even order -> odd taps, symmetric
    return firwin(order + 1, BAND, pass_zero=False, fs=fs)


class FourierBaseline:
    name = "Fourier"

    def __init__(self, fs, window_s=1.0, nfft=4096):
        self.fs, self.W, self.nfft = fs, int(round(window_s * fs)), nfft
        self.h = _bandpass_fir(fs, self.W)

    def window(self, w):
        y = fir_zero_phase_window(w - w.mean(), self.h)
        X = np.fft.rfft(y, self.nfft)
        k = int(np.argmax(np.abs(X)))
        f = k * self.fs / self.nfft
        return np.angle(X[k]) + 2 * np.pi * f * (self.W - 1) / self.fs, 2 * np.abs(X[k]) / self.W

    def run(self, x, step=1):
        return stream(x, self.W, step, self.window)


def mypeakseek(x, minpeakdist):
    """Port of mypeakseek.m (O'Connor/Shirinpour): local maxima (ties kept), greedily dropping the lower of
    any pair closer than minpeakdist. Returns 0-based indices."""
    locs = np.where((x[1:-1] >= x[:-2]) & (x[1:-1] >= x[2:]))[0] + 1
    while len(locs) > 1:
        dele = np.diff(locs) < minpeakdist
        if not dele.any():
            break
        pks = x[locs]
        left_lower = pks[:-1][dele] <= pks[1:][dele]  # MATLAB min() returns first index on ties
        idx = np.where(dele)[0]
        locs = np.delete(locs, np.concatenate([idx[left_lower], idx[~left_lower] + 1]))
    return locs


def _brickwall(w, fs, band=BAND):
    X = np.fft.rfft(w - w.mean())
    f = np.fft.rfftfreq(len(w), 1 / fs)
    X[(f < band[0]) | (f > band[1])] = 0
    return np.fft.irfft(X, len(w))


class ETPBaseline:
    name = "ETP"

    def __init__(self, fs, full_cycle, window_s=0.5):
        self.fs, self.W, self.cycle = fs, int(round(window_s * fs)), float(full_cycle)
        self.edge = int(round(fs / (np.mean(BAND) * 3)))
        self.mind = fs / (BAND[1] + 1)

    def estimate(self, w, ahead=0):
        y = _brickwall(w, self.fs)
        locs = mypeakseek(y[:-self.edge], self.mind)
        if len(locs) == 0:
            return np.nan, np.nan
        return 2 * np.pi * (self.W - 1 + ahead - locs[-1]) / self.cycle, float(np.abs(hilbert(y))[-self.edge - 1])

    def run(self, x, step=1, ahead=0):
        return stream(x, self.W, step, lambda w: self.estimate(w, ahead))


def etp_train(rest, fs, bias_max=50, train_s=90, data_s=180, hop_s=0.35, win_s=0.5):
    """ETP_AutoCorrect_edge.m on a single-channel calibration record (>= data_s seconds; CALIBRATION DATA ONLY).
    Returns the bias-corrected typical cycle length in samples."""
    rest = np.asarray(rest, float)[: int(data_s * fs)]
    edge = int(round(fs / (BAND[0] * 3)))
    h = firwin((3 * int(fs / BAND[0])) | 1, BAND, pass_zero=False, fs=fs)
    seq = np.convolve(rest, h, mode="same")  # offline zero-phase FIR on calibration record
    alpha_phase = np.angle(hilbert(seq))
    locs = mypeakseek(seq[: int(train_s * fs)], fs / (BAND[1] + 3))
    ipi = np.diff(locs).astype(float)
    ipi = ipi[ipi <= round(fs / 6.7)]
    base_cycle = int(round(np.exp(np.mean(np.log(ipi)))))
    Wn, hop = int(win_s * fs), int(hop_s * fs)

    def mean_phase(bias):
        ph = []
        for i in range(1, 256):
            s = int(train_s * fs) + i * hop
            if s + Wn > len(rest):
                break
            y = _brickwall(rest[s:s + Wn], fs)
            lo = mypeakseek(y[:-edge], fs / (BAND[1] + 1))
            if len(lo) == 0:
                continue
            tgt = s + lo[-1] + base_cycle + bias
            if tgt < len(alpha_phase):
                ph.append(alpha_phase[tgt])
        return float(np.mean(ph))

    bias, best, best_err = 0, 0, 100.0
    for _ in range(bias_max):
        m = mean_phase(bias)
        if abs(m) < best_err:
            best_err, best = abs(m), bias
        else:
            break
        bias += 1 if m < 0 else -1
    return base_cycle + best
