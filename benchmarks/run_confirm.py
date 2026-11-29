"""PHASELOCK confirmatory analysis (SPEC v0.4 §9). One deterministic script.

  python benchmarks/run_confirm.py                              -> DEV-DRYRUN on the 20 dev subjects (no test data touched)
  python benchmarks/run_confirm.py --unlock-test --osf-id 4r79m -> the single held-out test run (gated by run_eval.check_unlock)

Method parameters come from benchmarks/configs/frozen.json; the frozen fields that the code also hard-wires are asserted equal
before anything is loaded (check_frozen_consistency). Per subject: calibrate on S1, score on S3. Nothing here changes a frozen
parameter. Implementation choices where SPEC §9 is silent are listed in DEVIATIONS and written to meta.json."""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse
import csv
import json
import platform
import sys
import time
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "py"))
sys.path.insert(0, str(ROOT / "benchmarks"))
import run_eval as RE  # noqa: E402
import run_extras as RX  # noqa: E402
from phaselock import compensate as C, conformal as CF, data as D, gt, pipeline as P, stats as S  # noqa: E402

FS = P.FS
SEED = 20261129
PHI = np.pi
ALPHA = S.ALPHA
SESOI_DEG, SESOI_PP = 5.0, 5.0
METHODS = ["PHASELOCK", "c-ecHT", "ecHT", "phastimate-AR", "Fourier", "ETP", "Burg-AR"]
D_ACTS = (0.0, 0.010, 0.020)
SIGMAS = (0.0, 0.003)
# code constants that frozen.json must agree with (the values actually used below / in the pipeline)
D_ACT_S, D_CMP_SAMPLES, SIGMA_ACT_S = 0.010, 1, 0.0
CAL_SESSION, SCORE_SESSION, CHANNEL = "session1", "session3", "primary"
TUNE_RUN = "20261129T111803Z_b4c0e2e_tune_dev"
EXTRAS_REF = "20261129T143055Z_afd0298_extras_dev"
NOT_TESTED = "not tested (gatekeeping)"
H3_TEXT = "not run — pre-declared addendum (GATE_LOG)"

DEVIATIONS = [
    "D1: SPEC §9 is silent on a subject with zero fired triggers. mean-abs-error contrasts (H1a, H2, H4, H5, H6, pairwise): "
    "that subject's error is set to 90 deg (run_tune.py rule, SPEC §14 A2). Wrong-half-rate contrast (H1b): the subject's rate is set to "
    "0.5 (the rate of a uniformly random phase, the analogue of 90 deg). The 0.5 rule is NEW and is disclosed as a deviation. "
    "Counts of filled subjects are reported per contrast (n_filled_*).",
    "D2: H2-H4 Holm family. H3 (LEMON) is not run, so Holm is applied over the tested members {H2, H4} (m=2); the conservative "
    "m=3 variant (H3 counted as p=1) is also reported as holm_m3_adj_p. Decisions use m=2.",
    "D3: secondary-hypothesis pass rule = Holm-adjusted p < 0.025 AND unadjusted one-sided 97.5% HL LCB > 0 (SPEC gives no LCB adjustment). "
    "Flags for secondary hypotheses are result_flag() evaluated at the Holm-adjusted p.",
    "D4: H6 is gated by H1a only (SPEC §9.3); Holm over the 3 GTs at 0.025.",
    "D5: GT1/GT4 use IAF estimated on the FULL S3 record (SPEC 'IAF_full'; same value pipeline.load_ctx uses for the oracle bracket). "
    "GT3 is undefined outside its first/last landmark: such actuation instants are dropped from the GT3 cell (counted in n).",
    "D6: strata edges are per subject over the valid scoring window: amplitude = GT1 envelope at the actuation instant (deciles; also terciles "
    "for the 'better gating' check), GT2 circular variance at the actuation instant (terciles). Across-subject strata statistics use only "
    "subjects with at least one fire in the stratum (n reported); no filling.",
    "D7: pairwise baseline comparisons are over all 21 pairs of the 7 methods (SPEC says 'five baselines'; the registered set has six), "
    "mean circular absolute error, primary cell, descriptive one-sided HL summary of err(a) - err(b).",
    "D8: ACI coverage pass rule uses long-run miscoverage over all S3 delayed-labelled candidates (miscoverage_all); a subject with no "
    "labelled candidates counts as NOT within 0.10 +- 0.05. Headline channel = forehead (the H1b object); primary channel also reported.",
    "D9: the sigma=3 ms jitter and the random/oracle brackets use the same RNG seeding as run_extras.py (SEED + int(subject[-2:])). "
    "Brackets for the 6 baselines are computed with the same random mask and oracle mask as PHASELOCK's.",
    "D10: MDE reported as pre-registered = DEV paired SD (tuning run) with SPEC §9.7.9 approximation at n=40; the TEST paired SD "
    "is descriptive only.",
]


# ---------------- frozen-config consistency ----------------
def code_constants():
    return {"d_act_s": D_ACT_S, "d_cmp_samples": D_CMP_SAMPLES, "sigma_act_s": SIGMA_ACT_S, "fs": FS,
            "cal_session": CAL_SESSION, "score_session": SCORE_SESSION, "channel": CHANNEL,
            "gt_margin_s": P.MARGIN_S, "tracker_P_f": C.P_F, "gate.refractory_frac_q8": P.gate_kwargs()["refractory_frac_q8"],
            "start_s": P.START_S, "margin_s": P.MARGIN_S, "phi_target_rad": PHI,
            "own_gate.aci_gamma_q16": CF.GAMMA_Q16, "own_gate.aci_alpha_q16": CF.ALPHA_Q16, "own_gate.q_init": CF.Q_INIT}


def check_frozen_consistency(cfg, consts=None):
    """Raise AssertionError if any frozen.json field differs from the code constant actually used. Returns the checked table."""
    consts = code_constants() if consts is None else consts
    table, bad = {}, []
    for k, code_v in consts.items():
        node = cfg
        for part in k.split("."):
            node = node[part]
        table[k] = {"frozen": node, "code": code_v}
        if node != code_v:
            bad.append(f"{k}: frozen.json={node!r} code={code_v!r}")
    if bad:
        raise AssertionError("frozen.json != code constants: " + "; ".join(bad))
    assert set(cfg["methods"]) == set(METHODS), f"frozen methods {sorted(cfg['methods'])} != {sorted(METHODS)}"
    return table


# ---------------- scoring helpers ----------------
def rng_for(sub):
    return np.random.default_rng(SEED + int(sub[-2:]))


def fire_times(ctx, fires, d_tot):
    """Actuation instants kept by the scorer (identical filtering to pipeline.score_fires with sigma = 0)."""
    t = fires.astype(float) + d_tot * FS
    t = t[(t >= 0) & (t < ctx["n"] - 1)]
    return t[ctx["valid"][np.round(t).astype(int)]]


def metrics_from_err(ctx, err, n_fired):
    err = np.asarray(err, float)
    return P.metrics_row(ctx, err[np.isfinite(err)], n_fired)


def gt_phase_fns(ctx):
    """GT1/GT3/GT4 phase lookups at (integer-valued) actuation instants. Offline, non-causal, harness only."""
    x = ctx["x"]
    iaf_full = gt.iaf_estimate(x, FS)
    p1, _ = gt.gt1(x, FS, iaf_full)
    p4, _ = gt.gt4(x, FS, iaf_full)
    p3 = gt.gt3(x, FS)
    ar = np.arange(len(x))

    def interp(ph):
        u = np.unwrap(ph)
        return lambda t: C.wrap(np.interp(t, ar, u))
    return {"GT1": interp(p1), "GT4": interp(p4), "GT3": lambda t: p3[np.round(t).astype(int)]}


def strata_rows(ctx, t, err):
    """(stratum label, mask over scored instants) pairs. Edges per subject over the valid window."""
    v = ctx["valid"]
    i = np.round(t).astype(int)
    out = []
    for nm, arr, k in (("amp_decile", ctx["gt1amp"], 10), ("amp_tercile", ctx["gt1amp"], 3), ("g2var_tercile", ctx["g2var"], 3)):
        edges = np.quantile(arr[v], np.linspace(0, 1, k + 1)[1:-1])
        b = np.digitize(arr[i], edges)
        out += [(f"{nm}_{j + 1}", b == j) for j in range(k)]
    return out


def base(sub, channel, ctx, cell, method, **kw):
    return dict(subject=sub, channel=channel, cell=cell, method=method, gt="GT2", mask="shared", d_act_ms=10.0, sigma_ms=0.0,
                stratum="", iaf_hz=round(ctx["iaf"], 3), theta=ctx["theta"], mask_sha256=ctx["mask_sha256"], **kw)


# ---------------- per-subject worker ----------------
def analyse_subject(task):
    sub, cfg, unlocked, split = task
    t0 = time.time()
    rows = []
    d10 = C.d_tot_s(FS, D_ACT_S, D_CMP_SAMPLES)
    for channel in ("primary", "forehead"):
        ctx = P.load_ctx(sub, split, channel, None, cfg["cal_session"], cfg["score_session"], unlocked)
        streams, prim = {}, {}
        for m in METHODS:
            p = cfg["methods"][m]
            for da in (D_ACTS if channel == "primary" else (D_ACT_S,)):   # sweep is primary-channel only
                dt = C.d_tot_s(FS, da, D_CMP_SAMPLES)
                streams[(m, da)] = P.make_stream(m, p, ctx, dt)
            st = streams[(m, D_ACT_S)]
            row, fires, _ = P.evaluate_stream(ctx, st, d10)
            prim[m] = (row, fires)
            rows.append(base(sub, channel, ctx, "primary", m, **row))
        assert len({r["mask_sha256"] for r in rows if r["channel"] == channel and r["cell"] == "primary"}) == 1
        # all-open operating point (H2)
        ones = np.ones(ctx["n"], np.uint8)
        for m in METHODS:
            rows.append(base(sub, channel, ctx, "open", m, **P.evaluate_stream(ctx, streams[(m, D_ACT_S)], d10, mask=ones)[0]) | {"mask": "all-open"})
        if channel == "primary":
            # random / oracle brackets (same masks for every method; seeding as run_extras)
            rng = rng_for(sub)
            pr = float(ctx["mask"][ctx["valid"]].mean())
            rnd = (rng.random(ctx["n"]) < pr).astype(np.uint8)
            lag = int(round(d10 * FS))
            amp = ctx["gt1amp"]
            orc = (amp[np.minimum(np.arange(ctx["n"]) + lag, ctx["n"] - 1)] > np.median(amp[ctx["valid"]])).astype(np.uint8)
            for nm, mk in (("random", rnd), ("oracle", orc)):
                for m in METHODS:
                    rows.append(base(sub, channel, ctx, f"bracket_{nm}", m, **P.evaluate_stream(ctx, streams[(m, D_ACT_S)], d10, mask=mk)[0]) | {"mask": nm})
            # D_act x jitter sweep, all 7 methods
            for m in METHODS:
                for da in D_ACTS:
                    dt = C.d_tot_s(FS, da, D_CMP_SAMPLES)
                    for sg in SIGMAS:
                        if da == D_ACT_S and sg == 0.0:
                            row = prim[m][0]
                        else:
                            row = P.evaluate_stream(ctx, streams[(m, da)], dt, sigma_s=sg, rng=rng_for(sub))[0]
                        rows.append(base(sub, channel, ctx, "sweep", m, **row) | {"d_act_ms": round(da * 1000, 6), "sigma_ms": round(sg * 1000, 6)})
            # alternative ground truths (H6)
            fns = gt_phase_fns(ctx)
            for m in METHODS:
                row, fires = prim[m]
                t = fire_times(ctx, fires, d10)
                for g, fn in fns.items():
                    r = metrics_from_err(ctx, C.wrap(fn(t) - PHI), row["n_fired"])
                    rows.append(base(sub, channel, ctx, "gt_alt", m, **r) | {"gt": g})
            # strata (PHASELOCK, c-ecHT), GT2 errors at the actuation instants
            for m in ("PHASELOCK", "c-ecHT"):
                t = fire_times(ctx, prim[m][1], d10)
                err = C.wrap(P.gt2_at(ctx, t) - PHI)
                for lab, sel in strata_rows(ctx, t, err):
                    rows.append(base(sub, channel, ctx, "stratum", m, **metrics_from_err(ctx, err[sel], int(sel.sum()))) | {"stratum": lab})
        # PHASELOCK own conformal gate vs shared gate at matched S1 trigger count (H1b / H5); reused from run_extras
        og = RX.own_gate_rows(ctx, cfg["methods"]["PHASELOCK"], d10, channel)
        shared_ref = [r for r in og if r[0] == "PHASELOCK|shared"][0][1]
        mine = prim["PHASELOCK"][0]
        for k in ("mean_abs_deg", "wrong_half_rate", "n_fired"):
            assert (np.isnan(shared_ref[k]) and np.isnan(mine[k])) or shared_ref[k] == mine[k], (sub, channel, k, shared_ref[k], mine[k])
        own = [r for r in og if r[0] == "PHASELOCK|own"][0]
        rows.append(base(sub, channel, ctx, "own", "PHASELOCK", **own[1]) | {"mask": "own-conformal"} |
                    {k: (json_str(v) if k == "edges" else v) for k, v in own[2].items()})
    return sub, rows, time.time() - t0


def json_str(v):
    return json.dumps(v)


# ---------------- statistics ----------------
def fill(v, val):
    v = np.asarray(v, float)
    return np.where(np.isnan(v), val, v), int(np.isnan(v).sum())


def summarize(d, sesoi=None):
    """Paired summary of d (positive = ours better) with descriptive extras. All-zero d -> p=1 (the Wilcoxon test is undefined)."""
    d = np.asarray(d, float)
    try:
        s = S.paired_summary(d)
    except ValueError:
        s = {"n": len(d), "W": float("nan"), "p": 1.0, "hl": S.hodges_lehmann(d), "lcb": S.hl_lower_bound(d), "ucb": S.hl_upper_bound(d)}
    s.update(mean_diff=float(d.mean()), median_diff=float(np.median(d)), sd_diff=float(d.std(ddof=1)) if len(d) > 1 else float("nan"),
             n_positive=int((d > 0).sum()))
    if sesoi is not None:
        s["flag"] = S.result_flag(s["p"], s["lcb"], s["ucb"], sesoi)
    return s


def passes(s, p=None):
    return bool((s["p"] if p is None else p) < ALPHA and s["lcb"] > 0)


def apply_gatekeeping(h1a, h1b, sec):
    """SPEC §9.3. h1a/h1b/sec[*] are summarize() dicts. sec keys: H2, H4, H5, H6_GT1, H6_GT3, H6_GT4.
    H2/H4/H6 are tested only if H1a passes; H5 only if H1b passes; Holm within family at 0.025 (D2-D4).
    Returns {id: record}; untested records keep their numbers but status = NOT_TESTED and flag = None."""
    pa, pb = passes(h1a), passes(h1b)
    out = {}
    families = (("H2_H4", ["H2", "H4"], pa, "H1a"), ("H6", ["H6_GT1", "H6_GT3", "H6_GT4"], pa, "H1a"), ("H5", ["H5"], pb, "H1b"))
    for fam, ids, parent_ok, parent in families:
        adj, _ = S.holm([sec[k]["p"] for k in ids])
        adj3 = S.holm([sec[k]["p"] for k in ids] + [1.0])[0][:len(ids)] if fam == "H2_H4" else adj
        for k, a, a3 in zip(ids, adj, adj3):
            s = dict(sec[k], family=fam, parent=parent, parent_passed=parent_ok, holm_adj_p=float(a), holm_m3_adj_p=float(a3))
            s["passes_if_tested"] = passes(s, a)
            sesoi = s.get("sesoi", SESOI_DEG)
            flag = S.result_flag(a, s["lcb"], s["ucb"], sesoi)
            if parent_ok:
                s.update(tested=True, status="tested", passed=s["passes_if_tested"], flag=flag)
            else:
                s.update(tested=False, status=NOT_TESTED, passed=None, flag=None, descriptive_flag=flag)
            out[k] = s
    return out


# ---------------- aggregation ----------------
def vec(R, subjects, channel, cell, method, field, **kw):
    idx = {r["subject"]: r for r in R if r["channel"] == channel and r["cell"] == cell and r["method"] == method
           and all(r.get(k) == v for k, v in kw.items())}
    return np.array([idx[s][field] if s in idx else np.nan for s in subjects], float)


def contrast_mae(R, subjects, channel, cell, **kw):
    """d = err(c-ecHT) - err(PHASELOCK) in degrees (positive = PHASELOCK better), NaN -> 90 (D1)."""
    a, na = fill(vec(R, subjects, channel, cell, "c-ecHT", "mean_abs_deg", **kw), 90.0)
    b, nb = fill(vec(R, subjects, channel, cell, "PHASELOCK", "mean_abs_deg", **kw), 90.0)
    return a - b, {"n_filled_c-ecHT": na, "n_filled_PHASELOCK": nb}


def hyp(d, filled, desc, contrast, sesoi, unit):
    return dict(summarize(d, sesoi), description=desc, contrast=contrast, sesoi=sesoi, unit=unit, **filled)


def confirmatory(R, subjects, dev_mde):
    H = {}
    d, f = contrast_mae(R, subjects, "primary", "primary")
    H["H1a"] = hyp(d, f, "PHASELOCK lower mean circ abs error than c-ecHT (S3, Oz-mean(TP9,TP10), GT2, D_act 10 ms, sigma 0, shared mask)",
                   "err(c-ecHT) - err(PHASELOCK)", SESOI_DEG, "deg")
    sh, nsh = fill(vec(R, subjects, "forehead", "primary", "PHASELOCK", "wrong_half_rate"), 0.5)
    ow, now = fill(vec(R, subjects, "forehead", "own", "PHASELOCK", "wrong_half_rate"), 0.5)
    H["H1b"] = hyp((sh - ow) * 100, {"n_filled_shared": nsh, "n_filled_own": now},
                   "PHASELOCK own conformal gate has lower wrong-half-cycle rate than the shared gate (forehead proxy, matched S1 trigger count)",
                   "wrong_half(shared) - wrong_half(own), percentage points", SESOI_PP, "pp")
    sec = {}
    d, f = contrast_mae(R, subjects, "primary", "open")
    sec["H2"] = hyp(d, f, "H1a contrast at 100% yield (all-open mask)", "err(c-ecHT) - err(PHASELOCK)", SESOI_DEG, "deg")
    d, f = contrast_mae(R, subjects, "forehead", "primary")
    sec["H4"] = hyp(d, f, "H1a contrast on the forehead proxy channel", "err(c-ecHT) - err(PHASELOCK)", SESOI_DEG, "deg")
    a, na = fill(vec(R, subjects, "forehead", "primary", "PHASELOCK", "mean_abs_deg"), 90.0)
    b, nb = fill(vec(R, subjects, "forehead", "own", "PHASELOCK", "mean_abs_deg"), 90.0)
    sec["H5"] = hyp(a - b, {"n_filled_shared": na, "n_filled_own": nb},
                    "own-gate advantage in mean circ abs error (forehead; the selection-bias contrast)", "err(shared) - err(own)", SESOI_DEG, "deg")
    for g in ("GT1", "GT3", "GT4"):
        d, f = contrast_mae(R, subjects, "primary", "gt_alt", gt=g)
        sec[f"H6_{g}"] = hyp(d, f, f"H1a contrast under {g}", "err(c-ecHT) - err(PHASELOCK)", SESOI_DEG, "deg")
    H.update(apply_gatekeeping(H["H1a"], H["H1b"], sec))
    for k in ("H1a", "H1b"):
        H[k].update(tested=True, status="tested", passed=passes(H[k]), alpha=ALPHA)
    H["H3"] = dict(description="H1a replicates on LEMON (60 subjects)", status=H3_TEXT, tested=False, flag=None)
    n = H["H1a"]["n"]
    H["power"] = dict(
        dev_mde_deg_preregistered=dev_mde, dev_mde_source=f"benchmarks/results/{TUNE_RUN}/summary.json", sesoi_deg=SESOI_DEG,
        underpowered_for_sesoi_per_dev_mde=bool(dev_mde["mde_deg"] > SESOI_DEG),
        test_sd_diff_deg_descriptive=H["H1a"]["sd_diff"],
        test_mde_deg_descriptive_NOT_PREREGISTERED=S.mde(H["H1a"]["sd_diff"], n=n),
        note="MDE = (z_.975 + z_.8) * SD / sqrt(n * 3/pi) (SPEC §9.7.9, approximation). Only the dev MDE is pre-registered.")
    return H


def dev_mde_from_tuning():
    s = json.loads((ROOT / "benchmarks/results" / TUNE_RUN / "summary.json").read_text())
    ps, ce = s["PHASELOCK"]["best"]["per_subject"], s["c-ecHT"]["best"]["per_subject"]
    subs = sorted(ps)
    d = np.array([ce[k] - ps[k] for k in subs])
    sd = float(d.std(ddof=1))
    return dict(n_dev=len(d), mean_diff_deg=float(d.mean()), sd_diff_deg=sd, mde_deg=S.mde(sd, n=40))


def always_reported(R, subjects, H):
    A = {}
    # pairwise, all 21 pairs of 7 methods, mean abs error, primary cell (descriptive)
    pw = {}
    for i, a in enumerate(METHODS):
        for b in METHODS[i + 1:]:
            ea, _ = fill(vec(R, subjects, "primary", "primary", a, "mean_abs_deg"), 90.0)
            eb, _ = fill(vec(R, subjects, "primary", "primary", b, "mean_abs_deg"), 90.0)
            pw[f"{a} vs {b}"] = dict(summarize(ea - eb), contrast=f"err({a}) - err({b}); positive = {b} better", descriptive=True)
    A["pairwise_primary_cell"] = pw
    # per-method primary-cell aggregates
    A["method_means_primary_cell"] = {m: {f: float(np.nanmean(vec(R, subjects, "primary", "primary", m, f)))
                                         for f in ("mean_abs_deg", "rmse_deg", "bias_deg", "sd_deg", "yield", "wrong_half_rate")} |
                                      {"n_zero_fire_subjects": int(np.isnan(vec(R, subjects, "primary", "primary", m, "mean_abs_deg")).sum())}
                                      for m in METHODS}
    # D_act x jitter sweep
    sw = {}
    for da in (0.0, 10.0, 20.0):
        for sg in (0.0, 3.0):
            cell = {}
            for m in METHODS:
                e = vec(R, subjects, "primary", "sweep", m, "mean_abs_deg", d_act_ms=da, sigma_ms=sg)
                cell[m] = dict(mean_abs_deg=float(np.nanmean(e)), yield_mean=float(np.nanmean(vec(R, subjects, "primary", "sweep", m, "yield", d_act_ms=da, sigma_ms=sg))),
                               n_zero_fire_subjects=int(np.isnan(e).sum()))
            a, _ = fill(vec(R, subjects, "primary", "sweep", "c-ecHT", "mean_abs_deg", d_act_ms=da, sigma_ms=sg), 90.0)
            b, _ = fill(vec(R, subjects, "primary", "sweep", "PHASELOCK", "mean_abs_deg", d_act_ms=da, sigma_ms=sg), 90.0)
            sw[f"d_act={da:g}ms,sigma={sg:g}ms"] = dict(methods=cell, phaselock_vs_cecht=dict(summarize(a - b, SESOI_DEG), descriptive=True))
    A["d_act_sweep_x_jitter"] = sw
    # strata
    st = {}
    for lab in sorted({r["stratum"] for r in R if r["cell"] == "stratum"}):
        a = vec(R, subjects, "primary", "stratum", "c-ecHT", "mean_abs_deg", stratum=lab)
        b = vec(R, subjects, "primary", "stratum", "PHASELOCK", "mean_abs_deg", stratum=lab)
        ok = np.isfinite(a) & np.isfinite(b)
        ent = dict(n_subjects_both=int(ok.sum()), n_subjects_missing=int((~ok).sum()),
                   mean_abs_deg={"PHASELOCK": float(np.nanmean(b)), "c-ecHT": float(np.nanmean(a))})
        if ok.sum() >= 5:
            ent["phaselock_vs_cecht_descriptive"] = summarize((a - b)[ok], SESOI_DEG)
        st[lab] = ent
    A["strata_primary_cell"] = st
    # brackets
    br = {}
    for m in METHODS:
        br[m] = {c: float(np.nanmean(vec(R, subjects, "primary", c, m, "mean_abs_deg")))
                 for c in ("bracket_random", "primary", "open", "bracket_oracle")} | \
                {"yield_" + c: float(np.nanmean(vec(R, subjects, "primary", c, m, "yield"))) for c in ("bracket_random", "primary", "open", "bracket_oracle")}
    br["PHASELOCK_own_gate"] = {ch: {f: float(np.nanmean(vec(R, subjects, ch, "own", "PHASELOCK", f))) for f in ("mean_abs_deg", "wrong_half_rate", "yield")}
                                for ch in ("primary", "forehead")}
    br["PHASELOCK_shared_gate"] = {ch: {f: float(np.nanmean(vec(R, subjects, ch, "primary", "PHASELOCK", f))) for f in ("mean_abs_deg", "wrong_half_rate", "yield")}
                                   for ch in ("primary", "forehead")}
    A["brackets_mean_abs_deg"] = br
    # ACI coverage (SPEC §7.4)
    cov = {}
    for ch in ("forehead", "primary"):
        mc = vec(R, subjects, ch, "own", "PHASELOCK", "miscoverage_all")
        within = np.isfinite(mc) & (np.abs(mc - 0.10) <= 0.05)
        cov[ch] = dict(per_subject_miscoverage_all=dict(zip(subjects, mc.tolist())),
                       per_subject_miscoverage_fired=dict(zip(subjects, vec(R, subjects, ch, "own", "PHASELOCK", "miscoverage_fired").tolist())),
                       fraction_within_0p10_pm_0p05=float(within.mean()), n_within=int(within.sum()), n_subjects=len(subjects),
                       n_without_labelled_candidates=int((~np.isfinite(mc)).sum()), pass_rule_ge_90pct=bool(within.mean() >= 0.9),
                       headline=bool(ch == "forehead"), note="ACI gives no guarantee after selection; descriptive")
    A["aci_coverage"] = cov
    # better gating, not better phase
    low = A["strata_primary_cell"].get("amp_tercile_1", {}).get("phaselock_vs_cecht_descriptive")
    g3 = H["H6_GT3"]
    adv = H["H1a"]["passed"]
    A["better_gating_not_better_phase"] = dict(
        h1a_passed=adv, lowest_amplitude_tercile=low, gt3_h6=dict(p=g3["p"], hl=g3["hl"], lcb=g3["lcb"], ucb=g3["ucb"], tested=g3["tested"], status=g3["status"]),
        statement=("not applicable: H1a did not pass, so there is no PHASELOCK advantage to attribute to gating" if not adv else
                   "advantage persists in the lowest amplitude tercile" if low and passes(low) else "advantage DISAPPEARS in the lowest amplitude tercile; write-up must say 'better gating, not better phase'")
        + "; GT3 " + ("persists" if passes(g3) else "does NOT persist") + f" (p={g3['p']:.4g}, LCB={g3['lcb']:.2f})")
    A["F11_ablation_DCD_vs_YuleWalker"] = "not run — no DCD-RLS vs batch Yule-Walker ablation implementation exists (not built for this run)"
    A["H3_LEMON"] = H3_TEXT
    return A


# ---------------- IO ----------------
def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def access_rows():
    p = D.ACCESS_LOG
    return len(p.read_text().splitlines()) if p.exists() else 0


def reference_check(R, subjects, log):
    """DEV DRY-RUN only: agreement with the tuning run (H1a inputs) and the extras run (own/shared forehead)."""
    s = json.loads((ROOT / "benchmarks/results" / TUNE_RUN / "summary.json").read_text())
    out = {}
    for m in ("PHASELOCK", "c-ecHT"):
        ref = np.array([s[m]["best"]["per_subject"][k] for k in subjects])
        mine, _ = fill(vec(R, subjects, "primary", "primary", m, "mean_abs_deg"), 90.0)
        out[f"tune_{m}_max_abs_diff_deg"] = float(np.abs(ref - mine).max())
    with open(ROOT / "benchmarks/results" / EXTRAS_REF / "per_subject.csv") as f:
        ex = list(csv.DictReader(f))
    for lab, cell in (("PHASELOCK|shared", "primary"), ("PHASELOCK|own", "own")):
        for fld in ("mean_abs_deg", "wrong_half_rate", "yield"):
            ref = np.array([float(next(r for r in ex if r["subject"] == k and r["channel"] == "forehead" and r["label"] == lab)[fld] or "nan") for k in subjects])
            mine = vec(R, subjects, "forehead", cell, "PHASELOCK", fld)
            ok = np.isfinite(ref) | np.isfinite(mine)
            same_nan = bool((np.isnan(ref) == np.isnan(mine)).all())
            out[f"extras_forehead_{lab}_{fld}_max_abs_diff"] = float(np.nanmax(np.abs(ref - mine))) if ok.any() else 0.0
            out[f"extras_forehead_{lab}_{fld}_nan_pattern_equal"] = same_nan
    ref = np.array([float(next(r for r in ex if r["subject"] == k and r["channel"] == "forehead" and r["label"] == "PHASELOCK|own")["theta_tol"]) for k in subjects])
    out["extras_forehead_own_theta_tol_max_abs_diff"] = float(np.abs(ref - vec(R, subjects, "forehead", "own", "PHASELOCK", "theta_tol")).max())
    for k, v in out.items():
        log(f"  reference_check {k} = {v}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(RE.CONFIG))
    ap.add_argument("--unlock-test", action="store_true")
    ap.add_argument("--osf-id", default="")
    ap.add_argument("--procs", type=int, default=8)
    ap.add_argument("--max-subjects", type=int, default=None, help="dev dry-run smoke only; refused in test mode")
    ap.add_argument("--skip-fetch", action="store_true", help="test mode: reduced S1/S3 files already fetched")
    a = ap.parse_args(argv)
    unlocked = RE.check_unlock(a.unlock_test, a.osf_id, a.config)
    if unlocked and a.max_subjects:
        raise RE.LockError("--max-subjects is not allowed in test mode (all subjects are reported)")
    cfg_bytes = Path(a.config).read_bytes()
    cfg, cfg_hash = json.loads(cfg_bytes), RE.sha256_bytes(cfg_bytes)
    consts = check_frozen_consistency(cfg)          # fail loudly before any data is touched
    split = json.loads((ROOT / cfg["split"]).read_text())
    sha = RE.git("rev-parse", "HEAD").stdout.strip()
    dirty = bool(RE.git("status", "--porcelain", "--", "src", "benchmarks").stdout.strip())
    mode = "test" if unlocked else "devdryrun"
    run_id = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}_{sha[:7]}_{cfg_hash[:8]}_{mode}_confirm"
    out = ROOT / "benchmarks" / "results" / run_id
    out.mkdir(parents=True)
    logf = open(out / "run.log", "w")

    def log(s):
        print(s, flush=True)
        logf.write(s + "\n")
        logf.flush()

    t_start = time.time()
    log(f"run_id={run_id} mode={'TEST (confirmatory, single held-out run)' if unlocked else 'DEV-DRYRUN (20 dev subjects; no test data)'}")
    log(f"config_sha256={cfg_hash} git={sha} dirty_src={dirty} osf_id={a.osf_id or None} procs={a.procs} blas_threads=1 seed={SEED}")
    log("frozen-field consistency OK: " + "; ".join(f"{k}={v['code']!r}" for k, v in consts.items()))
    (out / "config.json").write_bytes(cfg_bytes)
    rows_before = access_rows()
    subjects = split["test" if unlocked else "dev"]
    if unlocked and not a.skip_fetch:
        log("fetching test subjects S1+S3 (data.fetch_test, role=test)")
        D.fetch_test(split, True)
    subjects = subjects[:a.max_subjects]
    miss = [s for s in subjects for ses in (cfg["cal_session"], cfg["score_session"]) if not D.reduced_paths(s, ses)[1].exists()]
    if miss:
        raise SystemExit(f"missing reduced files for {sorted(set(miss))}; all subjects must be reported")
    checks = {f"{s}/{ses}": json.loads(D.reduced_paths(s, ses)[1].read_text())["sha256"] for s in subjects for ses in (cfg["cal_session"], cfg["score_session"])}
    tasks = [(s, cfg, unlocked, split) for s in subjects]
    R, per_sub_time = [], {}
    with Pool(a.procs) as pool:
        for sub, rows, dt in pool.imap_unordered(analyse_subject, tasks):
            R += rows
            per_sub_time[sub] = dt
            log(f"[{time.time() - t_start:6.0f}s] {sub} done in {dt:.0f}s ({len(rows)} rows)")
    order = {s: i for i, s in enumerate(subjects)}
    R.sort(key=lambda r: (order[r["subject"]], r["channel"], r["cell"], r["method"]))
    keys = []
    for r in R:
        keys += [k for k in r if k not in keys]
    with open(out / "per_subject.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(R)
    dev_mde = dev_mde_from_tuning()
    H = confirmatory(R, subjects, dev_mde)
    A = always_reported(R, subjects, H)
    for k in ("H1a", "H1b", "H2", "H4", "H5", "H6_GT1", "H6_GT3", "H6_GT4", "H3"):
        h = H[k]
        if k == "H3":
            log(f"{k}: {h['status']}")
            continue
        log(f"{k}: status={h['status']} n={h['n']} W={h['W']:.1f} p={h['p']:.4g} HL={h['hl']:.3f}{h['unit']} LCB={h['lcb']:.3f} UCB={h['ucb']:.3f} "
            f"mean_diff={h['mean_diff']:.3f} flag={h.get('flag')}" + (f" descriptive_flag={h.get('descriptive_flag')} holm_adj_p={h['holm_adj_p']:.4g}" if 'holm_adj_p' in h else "")
            + f" filled={ {k2: v for k2, v in h.items() if k2.startswith('n_filled')} }")
    log(f"power: {json.dumps(clean(H['power']))}")
    for ch, c in A["aci_coverage"].items():
        log(f"ACI coverage ({ch}): {c['n_within']}/{c['n_subjects']} subjects within 0.10+-0.05; pass_rule(>=90%)={c['pass_rule_ge_90pct']}")
    log(f"better_gating_not_better_phase: {A['better_gating_not_better_phase']['statement']}")
    log(f"F11: {A['F11_ablation_DCD_vs_YuleWalker']}")
    (out / "hypotheses.json").write_text(json.dumps(clean(H), indent=1) + "\n")
    (out / "always_reported.json").write_text(json.dumps(clean(A), indent=1) + "\n")
    ref = None
    if not unlocked and a.max_subjects is None:
        try:
            ref = reference_check(R, subjects, log)
        except Exception as e:  # dev-only comparison must never lose the confirmatory outputs
            ref = {"error": repr(e)}
            log(f"reference_check FAILED: {e!r}")
    rows_after = access_rows()
    new = [json.loads(l) for l in D.ACCESS_LOG.read_text().splitlines()[rows_before:]]
    want_role = "test" if unlocked else "dev"
    assert all(r["role"] == want_role and r["subject"] in subjects for r in new), "access log: unexpected role/subject in rows added by this run"
    import mne, meegkit, scipy
    meta = {"run_id": run_id, "mode": mode, "label": "TEST" if unlocked else "DEV-DRYRUN", "git_sha": sha, "dirty_src_benchmarks": dirty,
            "config_sha256": cfg_hash, "osf_id": a.osf_id or None, "frozen_sha256_file": RE.HASH_FILE.read_text().split()[0],
            "dataset_checksums_raw_sha256": checks, "subjects": subjects, "n_subjects": len(subjects),
            "access_log_rows_before": rows_before, "access_log_rows_after": rows_after, "access_log_rows_added_roles": sorted({r["role"] for r in new}),
            "python": platform.python_version(), "platform": platform.platform(),
            "packages": {"numpy": np.__version__, "scipy": scipy.__version__, "mne": mne.__version__, "meegkit": meegkit.__version__},
            "cecht_commit": RE.git("-C", str(ROOT / "vendor" / "cecHT"), "rev-parse", "HEAD").stdout.strip() or None,
            "frozen_consistency": consts, "deviations": DEVIATIONS, "dev_reference_check": ref,
            "wall_s": time.time() - t_start, "per_subject_wall_s": per_sub_time}
    (out / "meta.json").write_text(json.dumps(clean(meta), indent=1) + "\n")
    log(f"access log rows before={rows_before} after={rows_after} (added roles: {meta['access_log_rows_added_roles']})")
    log(f"total wall {time.time() - t_start:.0f}s")
    log(f"wrote {out}")
    return out


if __name__ == "__main__":
    main()
