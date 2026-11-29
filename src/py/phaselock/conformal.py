"""Own gate (SPEC 7.3-7.4): Mondrian ACI over the kernel reliability score, with DELAYED labels.
Label for a candidate trigger = circular error of a zero-phase (symmetric Morlet, 3 cycles at IAF) phase estimate at the
actuation instant t_a, using ONLY data up to t_a + D_lab (D_lab = kernel half-length). The full-record GT is never used.
Candidates = triggers of a no-gate (mode NONE) C gate on the same stream, so labelling does not depend on the own gate's
decisions (otherwise a blocked bin would never be updated). The own gate fires a candidate iff q_hat[bin(score)] <= theta_tol."""
import numpy as np

from phaselock import gt, gate as G
from phaselock.gate_c import CGate

GAMMA_Q16 = 655      # ACI step 0.01 (frozen config)
ALPHA_Q16 = 6554     # alpha = 0.1
Q_INIT = 16384       # 90 degrees before S1 adaptation
N_CYCLES = 3


def label_kernel(iaf, fs, n_cycles=N_CYCLES):
    w = gt.morlet(iaf, fs, n_cycles)
    return w, (len(w) - 1) // 2


def label_err_angle(x, t_a, w, H, phi_target_rad=np.pi):
    """Angle-unit |error| of the zero-phase phase estimate at sample t_a vs target; reads x[t_a-H : t_a+H+1] only."""
    seg = x[t_a - H:t_a + H + 1]
    z = np.dot(seg[::-1], w)               # convolution evaluated at t_a
    e = abs(np.angle(np.exp(1j * (np.angle(z) - phi_target_rad))))
    return int(round(e / (2 * np.pi) * 65536))


def score_edges(score, valid):
    """Bin edges: 25/50/75% quantiles of the kernel score over valid calibration samples (S1 only)."""
    return [int(v) for v in np.quantile(np.asarray(score)[np.asarray(valid)], [0.25, 0.5, 0.75])]


def run_own(st, x, iaf, fs, lag, edges, theta_tol, q_init, gate_kw, valid_range=None):
    """One pass over a stream. Returns dict(fires, cand_t, cand_bin, cand_v, q_final, n_labels)."""
    w, H = label_kernel(iaf, fs)
    cand = CGate(**dict(gate_kw, mode=0, score_bin_edges_q15=edges))
    own = CGate(**dict(gate_kw, mode=2, score_bin_edges_q15=edges, theta_tol=theta_tol,
                       aci_gamma_q16=GAMMA_Q16, aci_alpha_q16=ALPHA_Q16))
    own.q_hat = list(q_init)
    pend = []  # (label_time, bin, t_a), appended in increasing label_time
    fires, cand_t, cand_bin, cand_v = [], [], [], []
    ang, dq = st["ang"].tolist(), st["dq"].tolist()
    ok, sc = st["valid"].tolist(), st["score"].tolist()
    n, head, n_lab = len(ang), 0, 0
    for i in range(n):
        while head < len(pend) and pend[head][0] <= i:       # labels that have arrived by time i
            _, b, ta = pend[head]
            head += 1
            own.label(b, label_err_angle(x, ta, w, H))
            n_lab += 1
        d = dq[i] if ok[i] else 0
        fc, oc = cand.step(ang[i], d, 1, sc[i])
        fo, oo = own.step(ang[i], d, 1, sc[i])
        if fc & G.PL_FIRE:
            b = sum(sc[i] >= e for e in edges)
            ta = i + oc + lag
            cand_t.append(i + oc); cand_bin.append(b); cand_v.append(own.q_hat[b])
            if ta - H >= 0 and ta + H < n:
                pend.append((ta + H, b, ta))
        if fo & G.PL_FIRE:
            fires.append(i + oo)
    return dict(fires=np.array(fires, int), cand_t=np.array(cand_t, int), cand_bin=np.array(cand_bin, int),
                cand_v=np.array(cand_v, int), q_final=own.q_hat, n_labels=n_lab)


def match_theta(cand_v, n_target):
    """theta_tol (angle units) s.t. #(candidates with q_hat <= theta) is closest to n_target (S1 shared-gate count)."""
    v = np.sort(np.asarray(cand_v))
    if len(v) == 0:
        return 65535
    cnt = np.searchsorted(v, v, side="right")
    return int(v[np.argmin(np.abs(cnt - n_target))])
