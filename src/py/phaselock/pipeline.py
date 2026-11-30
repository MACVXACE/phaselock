"""Evaluation pipeline shared by run_eval.py / run_tune.py / run_extras.py (harness code: may use non-causal GT).
One context per (subject, channel): calibration on S1 only, scoring on S3. Every method's stream (PHASELOCK via the C kernel,
baselines via their causal wrappers + shared tracker + SPEC §4 compensation) goes through the C pl_gate_step."""
import numpy as np

from phaselock import compensate as C, data as D, gate as G, gt, kernel as K, stats as S
from phaselock.baselines.burg_ar import BurgAR
from phaselock.baselines.cl_phase import ETPBaseline, FourierBaseline, etp_train
from phaselock.baselines.echt import CEchtBaseline, EchtBaseline
from phaselock.baselines.phastimate_ar import PhastimateAR
from phaselock.gate_c import CGate

FS = 500
START_S = 6.0      # all methods are scored from the kernel warm-up end (equal treatment)
MARGIN_S = 1.0     # GT edge margin
PHI = np.pi


def load_ctx(sub, split, channel="primary", max_s=None, cal_session="session1", score_session="session3",
             test_unlocked=False, action="load_reduced"):
    xc, mc = D.load_reduced(sub, cal_session, split, test_unlocked=test_unlocked, action=action)
    xs, ms = D.load_reduced(sub, score_session, split, test_unlocked=test_unlocked, action=action)
    cal = D.montage(xc, mc["channels"], channel)
    sc = D.montage(xs, ms["channels"], channel)
    iaf = gt.iaf_estimate(cal, FS)                                    # calibration data only
    env_cal = G.shared_envelope(cal, FS, iaf)
    theta = G.threshold_s1(env_cal, FS)                               # calibration data only
    g2, g2var, _ = gt.gt2(sc, FS)                                     # offline GT on full S3 record
    gt1p, gt1a = gt.gt1(sc, FS, gt.iaf_estimate(sc, FS))              # for the oracle gate bracket only
    n = len(sc) if max_s is None else min(len(sc), int(max_s * FS))
    valid = np.zeros(n, bool)
    valid[int(START_S * FS):n - int(MARGIN_S * FS)] = True
    x = sc[:n]
    mask = G.shared_mask(x, FS, iaf, theta)
    return dict(sub=sub, channel=channel, cal=cal, x=x, n=n, iaf=iaf, theta=theta, mask=mask,
                mask_sha256=G.mask_digest(mask), g2=g2[:n], g2unw=np.unwrap(g2)[:n], g2var=g2var[:n], gt1amp=gt1a[:n],
                valid=valid, n_cycles=G.n_alpha_cycles(g2[:n], valid),
                mask_open_min=float(mask[valid].sum() / FS / 60))


def build_method(name, p, iaf, cal):
    if name == "ecHT":
        return EchtBaseline(FS, iaf, p["half_bw"], p["filt_order"], p["window_s"]), 0
    if name == "c-ecHT":
        return CEchtBaseline(FS, iaf, p["half_bw"], p["filt_order"], p["window_s"]), 0
    if name == "phastimate-AR":
        return PhastimateAR(FS, window=p["window"], ar_order=p["ar_order"]), 32
    if name == "Fourier":
        return FourierBaseline(FS, p["window_s"]), 0
    if name == "ETP":
        return ETPBaseline(FS, etp_train(cal[:int(180 * FS)], FS), p.get("window_s", 0.5)), 50
    if name == "Burg-AR":
        return BurgAR(FS, iaf, p["half_bw"], p["order"], p["context_s"]), 50
    raise ValueError(name)


def phaselock_cfg(ctx, p, d_tot_s):
    return K.design_config(fs=FS, iaf=ctx["iaf"], half_bw=p["half_bw"], n_sections=1, D=p["D"], L=p["L"], P=p["P"],
                           D_tot_s=d_tot_s, x_cal=ctx["cal"] * 64.0, warmup_s=START_S, phi_target=32768)


def make_stream(name, p, ctx, d_tot_s, which="score"):
    """-> dict(ang uint16, dq int64 (dphi_q8), valid bool, score int64 | None) for the S3 ('score') or S1 ('cal') signal."""
    x = ctx["x"] if which == "score" else ctx["cal"]
    if name == "PHASELOCK":
        out = K.Kernel(phaselock_cfg(ctx, p, d_tot_s)).process_block(np.clip(np.round(x * 64), -8388607, 8388607))
        valid = (out["flags"] & (K.ABS_WARMUP | K.ABS_FCAST)) == 0
        return dict(ang=out["phase_act"].astype(np.uint16), dq=out["dphi_q8"].astype(np.int64), valid=valid,
                    score=out["score_q15"].astype(np.int64))
    m, cap = build_method(name, p, ctx["iaf"], ctx["cal"])
    ahead = C.native_ahead(d_tot_s, FS, cap) if name in C.NATIVE else 0
    ph, _ = m.run(x, step=1, **({"ahead": ahead} if name in C.NATIVE else {}))
    fh = C.track_frequency(ph, FS)
    pa = C.compensate(name, ph, fh, FS, d_tot_s, ahead)
    return dict(ang=G.to_angle(np.nan_to_num(pa)), dq=G.dphi_q8(np.nan_to_num(fh, nan=1.0), FS),
                valid=np.isfinite(ph) & np.isfinite(fh), score=None)


def gate_kwargs(**over):
    kw = dict(mode=1, phi_target=32768, refractory_frac_q8=205, dphi_min_q8=int(round(C.F_LO / FS * 65536 * 256)),
              dphi_max_q8=int(round(C.F_HI / FS * 65536 * 256)))
    kw.update(over)
    return kw


def gt2_at(ctx, t):
    """GT2 phase at (fractional) sample times t, by linear interpolation of the unwrapped phase."""
    return C.wrap(np.interp(t, np.arange(len(ctx["g2unw"])), ctx["g2unw"]))


def score_fires(ctx, fires, d_tot_s, sigma_s=0.0, rng=None):
    """Circular error (rad) of GT2 at the actuation instants, fires + D_tot (+ Gaussian jitter sigma_s)."""
    t = fires.astype(float) + d_tot_s * FS
    if sigma_s > 0:
        t = t + rng.normal(0, sigma_s * FS, len(t))
    ok = (t >= 0) & (t < ctx["n"] - 1)
    t = t[ok]
    ok2 = ctx["valid"][np.round(t).astype(int)]
    t = t[ok2]
    return C.wrap(gt2_at(ctx, t) - PHI)


def metrics_row(ctx, err, n_fired):
    met = S.circ_metrics(err) if len(err) else {k: float("nan") for k in
          ("n", "mean_abs_deg", "rmse_deg", "bias_deg", "sd_deg", "wrong_half_rate")}
    return dict(met, n_fired=int(n_fired), gt2_cycles=ctx["n_cycles"], **{"yield": n_fired / ctx["n_cycles"]})


def evaluate_stream(ctx, st, d_tot_s, mask=None, sigma_s=0.0, rng=None, gate_impl=CGate, **gate_over):
    """Run one stream through the (C) gate and score it. mask: shared mask (default ctx mask); all-open = ones."""
    mask = ctx["mask"] if mask is None else mask
    gate = gate_impl(**gate_kwargs(**gate_over))
    fires, _, flags = G.run_gate(gate, st["ang"], st["dq"], st["valid"], mask, st["score"])
    t = fires + int(round(d_tot_s * FS))
    keep = (t < ctx["n"]) & ctx["valid"][np.minimum(t, ctx["n"] - 1)]
    err = score_fires(ctx, fires, d_tot_s, sigma_s, rng)
    return metrics_row(ctx, err, int(keep.sum())), fires, flags
