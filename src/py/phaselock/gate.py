"""Shared gate (SPEC §7.3): method-independent envelope + per-subject threshold + byte-identical mask, and a
pure-Python reference of pl_gate_step / pl_gate_label semantics from src/kernel/phaselock.h (to be checked
byte-identical against the C gate in T14). Header is ambiguous on check order; reference order is:
primed -> freq band -> refractory -> gate (mask / own q_hat) -> target crossing."""
import hashlib

import numpy as np
from scipy.signal import butter, lfilter, sosfilt

PL_FIRE, PL_ABS_WARMUP, PL_ABS_GATE, PL_ABS_FREQ = 1, 2, 4, 8
PL_ABS_REFRACTORY, PL_ABS_NOCROSS = 32, 64
ENV_TAU_S = 0.5      # EWMA time constant of the shared envelope (frozen config)
ENV_WARMUP_S = 2.0   # envelope samples discarded for the threshold


def shared_envelope(x, fs, iaf, half_bw=2.0, tau_s=ENV_TAU_S):
    """Fixed biquad band-pass at IAF +/- half_bw -> |.| -> EWMA. Causal; depends only on x and iaf."""
    sos = butter(1, [iaf - half_bw, iaf + half_bw], btype="band", fs=fs, output="sos")
    a = 1.0 - np.exp(-1.0 / (tau_s * fs))
    r = np.abs(sosfilt(sos, np.asarray(x, float)))
    return lfilter([a], [1.0, -(1.0 - a)], r)


def threshold_s1(env_s1, fs):
    """Per-subject threshold = median of the S1 envelope (after warm-up)."""
    return float(np.median(env_s1[int(ENV_WARMUP_S * fs):]))


def shared_mask(x, fs, iaf, theta):
    return (shared_envelope(x, fs, iaf) > theta).astype(np.uint8)


def mask_digest(mask):
    return hashlib.sha256(np.asarray(mask, np.uint8).tobytes()).hexdigest()


def to_angle(phase_rad):
    """radians -> uint16 binary angle (65536 = 2*pi)."""
    return (np.round(np.asarray(phase_rad) / (2 * np.pi) * 65536).astype(np.int64) % 65536).astype(np.uint16)


def dphi_q8(f_hat, fs):
    return np.round(np.asarray(f_hat) / fs * 65536 * 256).astype(np.int64)


class Gate:
    def __init__(self, mode=1, phi_target=32768, refractory_frac_q8=205, dphi_min_q8=0, dphi_max_q8=2**31 - 1,
                 score_bin_edges_q15=(0, 0, 0), theta_tol=65535, aci_gamma_q16=0, aci_alpha_q16=6554):
        self.mode, self.phi_target, self.rf = mode, phi_target, refractory_frac_q8
        self.dmin, self.dmax = dphi_min_q8, dphi_max_q8
        self.edges, self.theta_tol = list(score_bin_edges_q15), theta_tol
        self.gamma, self.alpha = aci_gamma_q16, aci_alpha_q16
        self.q_hat = [0] * 4
        self.reset()

    def reset(self):
        self.prev_phase, self.since_fire, self.primed = 0, 0, False

    def bin_of(self, score):
        return sum(score > e for e in self.edges)

    def step(self, phase_act, dphi, mask_open, score=0):
        """-> (flags, fire_offset). phase_act uint16 angle; dphi Q8 angle units per input sample."""
        self.since_fire = min(self.since_fire + 1, 2**32 - 1)
        if not self.primed:
            self.primed, self.prev_phase = True, int(phase_act)
            return PL_ABS_WARMUP, 0
        self.prev_phase = int(phase_act)
        if dphi < self.dmin or dphi > self.dmax or dphi <= 0:
            return PL_ABS_FREQ, 0
        period = (65536 * 256) // dphi  # input samples per cycle
        if self.since_fire < (self.rf * period) >> 8:
            return PL_ABS_REFRACTORY, 0
        if self.mode == 1 and not mask_open:
            return PL_ABS_GATE, 0
        if self.mode == 2 and self.q_hat[self.bin_of(score)] > self.theta_tol:
            return PL_ABS_GATE, 0
        delta = (self.phi_target - int(phase_act)) & 0xFFFF
        if 0 < delta <= (dphi + 255) >> 8:  # target reached within the next input sample (ceil: never skip a crossing)
            off = (delta * 256 * 2 + dphi) // (2 * dphi)  # round(delta*256/dphi)
            self.since_fire = 0
            return PL_FIRE, int(off)
        return PL_ABS_NOCROSS, 0

    def label(self, b, err_angle):
        """ACI: q <- q + gamma*(1[err>q] - alpha), integer Q16, arithmetic shift, clamped to uint16."""
        q = self.q_hat[b]
        miss = 65536 if err_angle > q else 0
        self.q_hat[b] = int(min(max(q + ((self.gamma * (miss - self.alpha)) >> 16), 0), 65535))


def run_gate(gate, phase_act_rad, f_hat, mask, fs, score=None):
    """Feed a method's actuation-phase stream through the gate. Samples with NaN phase/f_hat are skipped
    (no call). Returns fire sample indices (actuation-trigger = i + offset) and offsets."""
    ang = to_angle(np.nan_to_num(phase_act_rad))
    dq = dphi_q8(np.nan_to_num(f_hat, nan=1.0), fs)
    ok = np.isfinite(phase_act_rad) & np.isfinite(f_hat)
    gate.reset()
    fires, offs = [], []
    for i in np.where(ok)[0]:
        fl, off = gate.step(int(ang[i]), int(dq[i]), int(mask[i]), 0 if score is None else int(score[i]))
        if fl & PL_FIRE:
            fires.append(i + off)
            offs.append(off)
    return np.array(fires, int), np.array(offs, int)


def n_alpha_cycles(gt_phase, mask_valid=None):
    """Number of GT2 alpha cycles in the scored segment (unwrapped phase advance / 2*pi)."""
    p = np.asarray(gt_phase)[mask_valid] if mask_valid is not None else np.asarray(gt_phase)
    return float(np.abs(np.unwrap(p)[-1] - np.unwrap(p)[0]) / (2 * np.pi))


def yield_(n_fired, n_cycles):
    return n_fired / n_cycles
