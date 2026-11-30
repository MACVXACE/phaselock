"""Float64 oracle of the PHASELOCK algorithm (test-only, never benchmarked). Mirrors the C kernel stage by stage
without integer rounding: same AGC/DC/biquad/DCD-RLS/forecast/quadrature/tracker. The LUT row is selected exactly as in the
kernel (frequency clamped to 6..14 Hz, nearest of 256 bins); cos/sin are exact at the bin-centre frequency and the band-pass
phase is the config's LUT entry. `continuous_lut=True` (diagnostic) uses the ideal frequency and an interpolated phase instead. `fidelity()` implements the SPEC 3.4 rule-2 metrics."""
import numpy as np
from phaselock import kernel as K

SIG = 32767.0


def _sat(v, lim):
    return min(max(v, -lim), lim)


def lut_frequency(dphi_units, fs):
    """Frequency (Hz) used for cos/sin/1-over-sin and the band-pass phase compensation. The kernel indexes LUTs that span
    [F_LO, F_HI]; an out-of-band tracked frequency uses the end row, so the oracle clamps the same way."""
    return min(max(dphi_units * fs / 65536.0, K.F_LO), K.F_HI)


def lut_index(dphi_units, fs):
    """LUT row the kernel selects: nearest of LUT_N bins over [F_LO, F_HI] (pl_ar_step rounds, it does not interpolate)."""
    fi = (lut_frequency(dphi_units, fs) - K.F_LO) / (K.F_HI - K.F_LO) * (K.LUT_N - 1)
    return int(np.floor(fi + 0.5))


def lut_bin_frequency(idx):
    return K.F_LO + idx * (K.F_HI - K.F_LO) / (K.LUT_N - 1)


def run_oracle(x, cfg, continuous_lut=False, y_noise=None):
    c = cfg
    D, L, P, k = c.D, c.L, c.P, c.k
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
    R = np.zeros((L, L)); r = np.zeros(L); w = np.zeros(L); hist = np.zeros(L)
    absew = ee = yy = 0.0
    pw = max(c.P_g - 4, 1)
    H = 2.0 ** c.H_log2
    dphi = (c.dphi_min_q8 + c.dphi_max_q8) / 2 / 256.0   # angle units per input sample
    phi = 0.0; have_phase = False; have_ar = False; dec = 0; age = 0; phase_act = 0.0; amp = 0.0; flags_ar = 0
    resid = c.residual_advance_samples_q8 / 256.0
    dmin, dmax = c.dphi_min_q8 / 256.0, c.dphi_max_q8 / 256.0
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
            y = v if y_noise is None else v + y_noise[i]    # y_noise: test-only perturbation of the AR-stage input (T9 floor, F-4)
            pred = float(w @ hist)
            e = _sat(y - pred, 2.0**24)
            if L > 1:
                R[1:, 1:] = R[:-1, :-1]
            R[0, :] = R[0, :] * (1 - 2.0**-P) + hist[0] * hist
            R[:, 0] = R[0, :]
            # R, r in integer^2 units (= C's Q30 integers); w in real units (C's Q15 / 2^15); ridge delta in the same units as R
            r = r * (1 - 2.0**-P) + e * hist - (c.delta_q30 * 2.0**-P) * w
            upd = 0
            d = H
            dl = c.delta_q30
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
            absew += (abs(y) - absew) / 2.0**pw
            ee += (e * e - ee) / 2.0**pw
            yy += (y * y - yy) / 2.0**pw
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
                idx = lut_index(dphi, fs)      # same LUT row as the kernel; cos/sin and the phase at the bin-centre frequency
                f_q = lut_bin_frequency(idx) if not continuous_lut else lut_frequency(dphi, fs)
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
                if continuous_lut:    # diagnostic only: ideal cos/sin at f_hat and linearly interpolated band-pass phase
                    fi = (f_q - K.F_LO) / (K.F_HI - K.F_LO) * (K.LUT_N - 1)
                    i0 = int(np.floor(fi)); i1 = min(i0 + 1, K.LUT_N - 1); fr = fi - i0
                    ci = np.exp(1j * np.asarray(c.lut_bp_phase[:], dtype=np.float64) / 65536.0 * 2 * np.pi)
                    cph = np.angle((1 - fr) * ci[i0] + fr * ci[i1]) / (2 * np.pi) * 65536.0
                else:
                    cph = float(c.lut_bp_phase[idx])
                phase_act = phi + cph + dphi * resid
        elif have_ar:
            age += 1
        out_phase[i] = (phase_act + dphi * age) % 65536.0
        out_amp[i] = amp; out_dphi[i] = dphi * 256.0; out_flag[i] = flags_ar
    return dict(phase_act=out_phase, amp=out_amp, dphi_q8=out_dphi, flags=out_flag)


def gate_py(phase, dphi_q8, cfg, mask=None):
    """Float-input mirror of pl_gate_step (shared mode) for fire decisions."""
    n = len(phase); fire = np.zeros(n, dtype=bool)
    ss = 1 << 30
    for i in range(n):
        ss += 1
        d = dphi_q8[i]
        if d <= 0 or d < cfg.dphi_min_q8 or d > cfg.dphi_max_q8:
            continue
        if ss * d < cfg.refractory_frac_q8 * 65536:
            continue
        if mask is not None and not mask[i]:
            continue
        delta = (int(cfg.phi_target) - int(np.floor(phase[i]))) % 65536
        if 0 < delta * 256 <= d:
            fire[i] = True; ss = 0
    return fire


def circ_deg(a_units, b_units):
    return np.degrees(((a_units - b_units + 32768.0) % 65536.0 - 32768.0) / 65536.0 * 2 * np.pi)


def fidelity(x, cfg, mask=None, skip_s=6.0, continuous_lut=False, arrays=False):
    """SPEC 3.4 rule-2 metrics of fixed-point kernel vs float64 oracle on signal x (int32). Returns a dict."""
    kern = K.Kernel(cfg)
    fx = kern.process_block(x)
    o = run_oracle(x, cfg, continuous_lut)
    s = int(skip_s * cfg.fs_in)
    err = np.abs(circ_deg(fx["phase_act"].astype(np.float64)[s:], o["phase_act"][s:]))
    ok = (fx["flags"][s:] & (K.ABS_FCAST | K.ABS_WARMUP)) == 0
    gate = K.Gate(); gate.mode = K.GATE_SHARED if mask is not None else K.GATE_NONE
    gate.phi_target = cfg.phi_target; gate.refractory_frac_q8 = cfg.refractory_frac_q8
    gate.dphi_min_q8 = cfg.dphi_min_q8; gate.dphi_max_q8 = cfg.dphi_max_q8
    lib = kern.lib; lib.pl_gate_init(K.C.byref(gate))
    off = K.C.c_int16(0)
    fire_c = np.zeros(len(x), dtype=bool)
    for i in range(len(x)):
        f = lib.pl_gate_step(K.C.byref(gate), int(fx["phase_act"][i]), int(fx["dphi_q8"][i]),
                             1 if mask is None else int(mask[i]), 0, K.C.byref(off))
        fire_c[i] = bool(f & K.FIRE)
    fire_o = gate_py(o["phase_act"], o["dphi_q8"], cfg, mask)
    # decision agreement per sample over the scored region
    agree = float(np.mean(fire_c[s:] == fire_o[s:]))
    ic, io = np.flatnonzero(fire_c[s:]), np.flatnonzero(fire_o[s:])
    # trigger pairing: a C trigger is "matched" if an oracle trigger lies within +-25 input samples (same cycle);
    # trigger_match_frac = fraction of matched pairs whose time difference is <= 1 input sample (SPEC 3.4)
    d = [int(np.min(np.abs(io - t))) for t in ic if len(io) and np.min(np.abs(io - t)) <= 25]
    n_matched = len(d)
    trig_ok = (sum(1 for v in d if v <= 1) / n_matched) if n_matched else float("nan")
    amp_snr = 10 * np.log10(np.sum(o["amp"][s:] ** 2) / max(np.sum((fx["amp_q15"][s:] - o["amp"][s:]) ** 2), 1e-12))
    return dict(median_deg=float(np.median(err)), p99_deg=float(np.percentile(err, 99)),
                gate_agreement=agree, n_fire_c=int(len(ic)), n_fire_oracle=int(len(io)),
                trigger_match_frac=trig_ok, n_matched=n_matched,
                amp_snr_db=float(amp_snr), frac_unstable=float(1 - ok.mean()),
                **(dict(_err_deg=err, _amp_oracle=o["amp"][s:], _flags=fx["flags"][s:]) if arrays else {}))
