"""F11 (SPEC 9.4) offline reference: PHASELOCK signal chain in float64 with a PLUGGABLE AR-weight estimator.
OFFLINE ONLY (never in src/kernel). `run_chain` is a copy of oracle.run_oracle (same AGC/DC/biquad/forecast/quadrature/
LUT-row/tracker code); the DCD-RLS block is moved into `DCDEstimator` verbatim, and `YWEstimator` is the batch Yule-Walker
alternative. With DCDEstimator the chain equals oracle.run_oracle exactly (tests/test_f11_yw.py)."""
import numpy as np

from phaselock import kernel as K
from phaselock.oracle import SIG, _sat, lut_bin_frequency, lut_index


def yule_walker(y, L):
    """AR(L) weights w (y_t ~ sum_j w[j-1] y_{t-j}) from the biased autocovariance (Levinson-Durbin, no demeaning:
    the chain is band-passed, and the DCD-RLS regressor is not demeaned either). Zero weights for a degenerate window."""
    y = np.asarray(y, float)
    n = len(y)
    if n <= L:
        return np.zeros(L)
    r = np.array([np.dot(y[:n - m], y[m:]) for m in range(L + 1)]) / n
    w = np.zeros(L)
    err = r[0]
    if err <= 0:
        return w
    for m in range(L):
        kref = (r[m + 1] - np.dot(w[:m], r[m:0:-1])) / err
        w_new = w.copy()
        w_new[m] = kref
        w_new[:m] = w[:m] - kref * w[:m][::-1]
        w, err = w_new, err * (1.0 - kref * kref)
        if err <= 0:
            break
    return w


class YWEstimator:
    """Refit at every AR step on the last 2^P AR-rate samples (the RLS effective memory)."""
    def __init__(self, cfg):
        self.L, self.N, self.buf = cfg.L, 2 ** cfg.P, []
        self.w = np.zeros(cfg.L)

    def update(self, y, e, hist):
        self.buf.append(float(y))
        if len(self.buf) > self.N:
            del self.buf[0]
        self.w = yule_walker(self.buf, self.L)
        return self.w


class DCDEstimator:
    """DCD-RLS exactly as in oracle.run_oracle (float64 mirror of the kernel)."""
    def __init__(self, cfg):
        self.c, L = cfg, cfg.L
        self.R, self.r, self.w = np.zeros((L, L)), np.zeros(L), np.zeros(L)

    def update(self, y, e, hist):
        c, R, w, P, L = self.c, self.R, self.w, self.c.P, self.c.L
        H = 2.0 ** c.H_log2
        if L > 1:
            R[1:, 1:] = R[:-1, :-1]
        R[0, :] = R[0, :] * (1 - 2.0**-P) + hist[0] * hist
        R[:, 0] = R[0, :]
        r = self.r * (1 - 2.0**-P) + e * hist - (c.delta_q30 * 2.0**-P) * w
        upd, dl = 0, c.delta_q30
        for b in range(1, c.Mb + 1):
            d = H / 2.0**b
            while upd < c.Nu:
                pidx = int(np.argmax(np.abs(r)))
                rpp = R[pidx, pidx] + dl
                if abs(r[pidx]) <= (d / 2) * rpp:
                    break
                nw = w[pidx] + np.sign(r[pidx]) * d
                if abs(nw) > H:
                    break
                w[pidx] = nw
                col = R[:, pidx].copy(); col[pidx] += dl
                r = r - np.sign(r[pidx]) * d * col
                upd += 1
        self.r = r
        return w


def run_chain(x, cfg, estimator):
    """Copy of oracle.run_oracle (discrete-LUT path) with `estimator.update(y, e, hist_before_push) -> w` as the only AR-weight source."""
    c = cfg
    D, L, k = c.D, c.L, c.k
    fs = c.fs_in
    n = len(x)
    out_phase = np.zeros(n); out_amp = np.zeros(n); out_dphi = np.zeros(n); out_flag = np.zeros(n, dtype=np.int64)
    sos = [[c.sos_q30[i][j] / 2.0**30 for j in range(5)] for i in range(c.n_sos)]
    bq = np.zeros((max(c.n_sos, 1), 4))
    lam_hp = 1.0 - 2.0**-c.P_hp
    dc_x1 = dc_y1 = 0.0
    g = c.agc_seed_q15 / 2.0**15
    p = 2.0**52 / c.agc_seed_q15**2
    agc_cnt = 0
    w = np.zeros(L); hist = np.zeros(L)
    absew = 0.0
    pw = max(c.P_g - 4, 1)
    dphi = (c.dphi_min_q8 + c.dphi_max_q8) / 2 / 256.0
    phi = 0.0; have_phase = False; have_ar = False; dec = 0; age = 0; phase_act = 0.0; amp = 0.0; flags_ar = 0
    resid = c.residual_advance_samples_q8 / 256.0
    ds = {1: 0, 2: 1, 4: 2}[D]
    for i in range(n):
        xs = _sat(float(x[i]), 8388607.0)
        p += (min(xs * xs, 16 * p) - p) / 2.0**c.P_g
        agc_cnt += 1
        if agc_cnt >= 32:
            agc_cnt = 0
            tgt = 2.0**11 / np.sqrt(max(p, 1.0))
            step = max(g / 16, 2.0**-20)
            g = min(max(tgt, g - step), g + step)
        u = _sat(xs * g, SIG)
        yd = (u - dc_x1) + lam_hp * dc_y1; dc_x1 = u
        yd = _sat(yd, SIG); dc_y1 = yd
        v = yd
        for s in range(c.n_sos):
            b0, b1, b2, a1, a2 = sos[s]
            x1, x2, y1, y2 = bq[s]
            o = _sat(b0 * v + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2, SIG)
            bq[s] = [v, x1, o, y1]
            v = o
        dec += 1
        if dec >= D:
            dec = 0; age = 0; have_ar = True; flags_ar = 0
            y = v
            pred = float(w @ hist)
            e = _sat(y - pred, 2.0**24)
            w = estimator.update(y, e, hist)
            absew += (abs(y) - absew) / 2.0**pw
            hist = np.concatenate(([y], hist[:-1]))
            z = list(hist[::-1])
            mx = 0.0; uns = False
            for j in range(1, k + 1):
                a = sum(w[ii - 1] * z[len(z) - ii] for ii in range(1, L + 1))
                if abs(a) > 2.0**20:
                    a = _sat(a, 2.0**20); uns = True
                z.append(a); mx = max(mx, abs(a))
            if uns or mx > 4 * absew:
                flags_ar = K.ABS_FCAST
            else:
                yk, ykm1 = z[-1], z[-2]
                idx = lut_index(dphi, fs)
                f_q = lut_bin_frequency(idx)
                om = 2 * np.pi * f_q / (fs / D)
                sn = np.sin(om)
                Q = (yk * np.cos(om) - ykm1) / sn if abs(sn) > 1e-6 else 0.0
                amp = float(np.hypot(yk, Q))
                if yk != 0 or Q != 0:
                    phi_new = np.arctan2(-Q, yk) / (2 * np.pi) * 65536.0
                    if have_phase:
                        diff = (phi_new - phi + 32768.0) % 65536.0 - 32768.0
                        dphi += (diff / 2**ds - dphi) / 2.0**c.P_f
                    have_phase = True; phi = phi_new
                phase_act = phi + float(c.lut_bp_phase[idx]) + dphi * resid
        elif have_ar:
            age += 1
        out_phase[i] = (phase_act + dphi * age) % 65536.0
        out_amp[i] = amp; out_dphi[i] = dphi * 256.0; out_flag[i] = flags_ar
    return dict(phase_act=out_phase, amp=out_amp, dphi_q8=out_dphi, flags=out_flag)
