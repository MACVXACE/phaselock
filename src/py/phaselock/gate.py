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


SSF_MAX = 0x7FFFFFFF


class Gate:
    """Bit-exact Python mirror of pl_gate_step / pl_gate_label in src/kernel/pl_gate.c (T14).
    Crossing rule (SPEC 3.1 S11): fire iff 0 < delta <= dphi, delta = (phi* - phase_act) mod 2^16 in angle units,
    compared in Q8 as delta*256 <= dphi_q8 (no ceiling). offset = round(delta*256 / dphi_q8)."""

    def __init__(self, mode=1, phi_target=32768, refractory_frac_q8=205, dphi_min_q8=1, dphi_max_q8=2**31 - 1,
                 score_bin_edges_q15=(0, 0, 0), theta_tol=65535, aci_gamma_q16=0, aci_alpha_q16=6554):
        self.mode, self.phi_target, self.rf = mode, phi_target, refractory_frac_q8
        self.dmin, self.dmax = dphi_min_q8, dphi_max_q8
        self.edges, self.theta_tol = list(score_bin_edges_q15), theta_tol
        self.gamma, self.alpha = aci_gamma_q16, aci_alpha_q16
        self.q_hat = [0] * 4
        self.reset()

    def reset(self):
        self.since_fire = SSF_MAX

    def bin_of(self, score):
        b = 0
        for i, e in enumerate(self.edges):
            if score >= e:
                b = i + 1
        return b

    def step(self, phase_act, dphi, mask_open, score=0):
        """-> (flags, fire_offset). phase_act uint16 angle; dphi Q8 angle units per input sample."""
        if self.since_fire < SSF_MAX:
            self.since_fire += 1
        if dphi < self.dmin or dphi > self.dmax or dphi <= 0:
            return PL_ABS_FREQ, 0
        if self.since_fire * dphi < self.rf * 65536:
            return PL_ABS_REFRACTORY, 0
        if self.mode == 1:
            if not mask_open:
                return PL_ABS_GATE, 0
        elif self.mode == 2 and self.q_hat[self.bin_of(score)] > self.theta_tol:
            return PL_ABS_GATE, 0
        delta_q8 = ((self.phi_target - int(phase_act)) & 0xFFFF) * 256
        if delta_q8 <= 0 or delta_q8 > dphi:
            return PL_ABS_NOCROSS, 0
        self.since_fire = 0
        return PL_FIRE, (2 * delta_q8 + dphi) // (2 * dphi)

    def label(self, b, err_angle):
        """ACI q <- q + gamma*(1[err>q] - alpha); Q16, round-half-up shift, clamped to [0, 65535]."""
        if not 0 <= b < 4:
            return
        q = self.q_hat[b]
        up = self.gamma * (65536 - self.alpha)
        dn = self.gamma * self.alpha
        q += ((up + 32768) >> 16) if err_angle > q else -((dn + 32768) >> 16)
        self.q_hat[b] = min(max(q, 0), 65535)


def run_gate(gate, ang, dq, valid, mask, score=None):
    """Feed one method's stream through a gate object (Python Gate or gate_c.CGate), every sample.
    ang: uint16 angle, dq: dphi_q8 (int), valid: bool (invalid -> dphi=0, which abstains with FREQ but still advances
    the refractory counter). Returns (fire sample index array, offsets, per-sample flags uint16)."""
    n = len(ang)
    flags = np.zeros(n, np.uint16)
    offs = np.zeros(n, np.int16)
    gate.reset()
    ang, dq, mask = ang.tolist(), dq.tolist(), np.asarray(mask).tolist()
    sc = [0] * n if score is None else np.asarray(score).tolist()
    ok = np.asarray(valid).tolist()
    for i in range(n):
        f, o = gate.step(ang[i], dq[i] if ok[i] else 0, mask[i], sc[i])
        flags[i], offs[i] = f, o
    idx = np.where(flags & PL_FIRE)[0]
    return idx + offs[idx], offs[idx], flags


def n_alpha_cycles(gt_phase, mask_valid=None):
    """Number of GT2 alpha cycles in the scored segment (unwrapped phase advance / 2*pi)."""
    p = np.asarray(gt_phase)[mask_valid] if mask_valid is not None else np.asarray(gt_phase)
    return float(np.abs(np.unwrap(p)[-1] - np.unwrap(p)[0]) / (2 * np.pi))


def yield_(n_fired, n_cycles):
    return n_fired / n_cycles
