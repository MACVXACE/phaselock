"""F11 (SPEC 9.4 ablation rule): DCD-RLS AR vs batch Yule-Walker AR at the SAME L, P, D, on the 20 DEV subjects only.
EXPLORATORY — dev only, not pre-registered as confirmatory (founder decision W-1, GATE_LOG 2026-11-30). Test data are never touched.
Streams per subject (frozen config L16 P9 D2 half_bw 2, primary cell: S1 calibrate, S3 score, Oz-mean(TP9,TP10), GT2, D_act 10 ms, sigma 0, shared mask):
  kernel : the C PHASELOCK kernel (integer), via pipeline.make_stream            (reference)
  dcd    : float64 chain with the DCD-RLS estimator (ar_yw.DCDEstimator; == oracle.run_oracle)
  yw     : float64 chain with Yule-Walker on the last 2^P AR-rate samples, refit every AR step
All three go through the same C gate, shared mask and scorer. d = err(YW) - err(comparator); d > 0 => DCD better."""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_v] = "1"
import argparse
import csv
import json
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "py"))
from phaselock import ar_yw as A, compensate as C, data as D, kernel as K, pipeline as P, stats as S  # noqa: E402

LABEL = "EXPLORATORY — dev only, not pre-registered as confirmatory"
CFG = json.loads((ROOT / "benchmarks/configs/frozen.json").read_text())
SPLIT = json.loads((ROOT / CFG["split"]).read_text())
PARAMS = CFG["methods"]["PHASELOCK"]
D_TOT = C.d_tot_s(P.FS, CFG["d_act_s"], CFG["d_cmp_samples"])
IDX = "kernel dcd yw".split()


def chain_stream(ctx, est_cls):
    cfg = P.phaselock_cfg(ctx, PARAMS, D_TOT)
    o = A.run_chain(np.clip(np.round(ctx["x"] * 64), -8388607, 8388607), cfg, est_cls(cfg))
    valid = (np.arange(len(o["phase_act"])) >= cfg.warmup_samples) & ((o["flags"] & K.ABS_FCAST) == 0)
    return dict(ang=(np.floor(o["phase_act"]).astype(np.int64) % 65536).astype(np.uint16),
                dq=np.round(o["dphi_q8"]).astype(np.int64), valid=valid, score=np.zeros(len(valid), np.int64))


def worker(task):
    sub, max_s = task
    t0 = time.time()
    ctx = P.load_ctx(sub, SPLIT, "primary", max_s)
    streams = {"kernel": P.make_stream("PHASELOCK", PARAMS, ctx, D_TOT),
               "dcd": chain_stream(ctx, A.DCDEstimator), "yw": chain_stream(ctx, A.YWEstimator)}
    rows = []
    for name in IDX:
        row, _, _ = P.evaluate_stream(ctx, streams[name], D_TOT)
        rows.append(dict(subject=sub, variant=name, iaf_hz=round(ctx["iaf"], 3), mask_sha256=ctx["mask_sha256"], **row))
    return sub, rows, time.time() - t0


def cmp_block(err, a, b):
    """d = err(a) - err(b) over subjects; positive => b better. Two-sided 95% CI = one-sided bounds at alpha 0.025 per side."""
    d = np.array([err[a][s] - err[b][s] for s in err[a]])
    ok = np.isfinite(d)
    out = dict(n_subjects=len(d), n_finite=int(ok.sum()), d_per_subject=dict(zip(err[a], d.tolist())))
    dd = d[ok]
    out.update(hl_deg=S.hodges_lehmann(dd), ci95_lo=S.hl_lower_bound(dd, 0.025), ci95_hi=S.hl_upper_bound(dd, 0.025),
               mean_d=float(dd.mean()), median_d=float(np.median(dd)), n_b_better=int((dd > 0).sum()), n_a_better=int((dd < 0).sum()),
               wilcoxon_two_sided_p=float(S.sps.wilcoxon(dd, alternative="two-sided").pvalue))
    out["inside_pm2deg"] = bool(out["ci95_lo"] > -2 and out["ci95_hi"] < 2)
    out["decision"] = ("CI inside +-2 deg: drop any claim that DCD-RLS adds accuracy; claim rests on cost and determinism"
                       if out["inside_pm2deg"] else "CI NOT inside +-2 deg: F11 does not trigger the drop-claim rule")
    return out


COST = {  # [ESTIMATED] ops per AR step, L=16 P=9 D=2 Nu=4 Mb=15; hand count from the algorithms, not measured, not MCU timing
    "tag": "[ESTIMATED]", "L": 16, "P": 9, "N_window": 512, "Nu": 4, "Mb": 15,
    "dcd_rls": {"mults": "~2L = 32 (prediction MACs L, R first-row MACs L); r update e*hist L more -> ~3L = 48 integer mults",
                "adds_shifts_compares": "~ R row/col decay+add 2L, r decay/ridge/add 3L, per DCD update (argmax L + col update L) x Nu=4 = 8L, "
                                        "+ up to Mb=15 bit-level threshold checks -> ~ 13L + 15 ~ 225 (shift/add/compare, no divide)",
                "divides": 0, "total_approx_ops": "~ 280", "memory_words": "R LxL + r, w, hist = 16*16+3*16 = 304 words (state)"},
    "yw_batch_refit": {"mults": "autocorr lags 0..L over N=512: (L+1)*N = 8,704 MACs (naive batch refit every AR step) + Levinson-Durbin ~ L^2 = 256 MACs",
                       "divides": "L = 16 (one reflection-coefficient divide per order)", "total_approx_ops": "~ 9,000 MACs + 16 divides",
                       "memory_words": "window N=512 + r(L+1) + w -> ~ 545 words"},
    "yw_sliding_update": {"mults": "incremental autocorr (add newest product, drop oldest) 2(L+1) = 34 MACs + Levinson-Durbin 256 MACs + 16 divides",
                          "total_approx_ops": "~ 300 MACs + 16 divides (needs the 512-sample window in memory and wide accumulators)"},
    "ratio_batch_over_dcd": "~ 30-35x in MAC count; ~ 1x for a sliding-window Yule-Walker (not cheaper in memory: 512-sample window vs 304-word state; "
                            "plus L divides and floating-point/wide dynamic range for stable Levinson in fixed point)",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-s", type=float, default=None)
    ap.add_argument("--procs", type=int, default=8)
    ap.add_argument("--subjects", type=int, default=20)
    a = ap.parse_args()
    sha = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", "src", "benchmarks"], capture_output=True, text=True).stdout.strip())
    run_id = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}_{sha[:7]}_f11_dev_exploratory" + ("_smoke" if a.max_s else "")
    out = ROOT / "benchmarks" / "results" / run_id
    out.mkdir(parents=True)
    logf = open(out / "run.log", "w")

    def log(s):
        print(s, flush=True); logf.write(s + "\n"); logf.flush()

    subs = SPLIT["dev"][:a.subjects]
    assert not set(subs) & set(SPLIT["test"]), "dev/test overlap"
    log(f"run_id={run_id} {LABEL}")
    log(f"git={sha} dirty_src_benchmarks={dirty} procs={a.procs} blas_threads=1 max_s={a.max_s} params={PARAMS} D_tot={D_TOT}")
    rows_before = len(D.ACCESS_LOG.read_text().splitlines())
    checks = {f"{s}/{ses}": json.loads(D.reduced_paths(s, ses)[1].read_text())["sha256"] for s in subs for ses in (CFG["cal_session"], CFG["score_session"])}
    t0 = time.time()
    R = []
    with Pool(a.procs) as pool:
        for sub, rs, dt in pool.imap_unordered(worker, [(s, a.max_s) for s in subs]):
            R += rs
            log(f"[{time.time() - t0:6.0f}s] {sub} done in {dt:.0f}s: " + " ".join(f"{r['variant']}={r['mean_abs_deg']:.2f}" for r in rs))
    R.sort(key=lambda r: (r["subject"], IDX.index(r["variant"])))
    new = [json.loads(l) for l in D.ACCESS_LOG.read_text().splitlines()[rows_before:]]
    assert all(r["role"] == "dev" and r["subject"] in subs for r in new), "access log: non-dev row added"
    log(f"access log: {len(new)} rows added, roles={sorted({r['role'] for r in new})}")
    with open(out / "per_subject.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(R[0])); w.writeheader(); w.writerows(R)
    err = {v: {r["subject"]: r["mean_abs_deg"] for r in R if r["variant"] == v} for v in IDX}
    cmps = {"primary_float64_dcd_vs_yw": cmp_block(err, "yw", "dcd"),      # the isolating ablation: identical float64 chain
            "kernel_c_vs_yw": cmp_block(err, "yw", "kernel"),              # the shipped integer kernel vs YW
            "kernel_c_vs_float64_dcd": cmp_block(err, "dcd", "kernel")}    # fixed-point cost (context)
    for k, c in cmps.items():
        log(f"{k}: HL={c['hl_deg']:+.3f} deg 95% CI [{c['ci95_lo']:+.3f}, {c['ci95_hi']:+.3f}] "
            f"mean={c['mean_d']:+.3f} median={c['median_d']:+.3f} n(d>0, second-named better)={c['n_b_better']} n(d<0)={c['n_a_better']} nfinite={c['n_finite']} "
            f"p2={c['wilcoxon_two_sided_p']:.3f} inside+-2={c['inside_pm2deg']}")
        log(f"   -> {c['decision']}")
    for v in IDX:
        e = np.array(list(err[v].values()))
        log(f"{v}: mean_abs_deg across subjects mean={np.nanmean(e):.3f} median={np.nanmedian(e):.3f} nan={int(np.isnan(e).sum())} "
            f"yield_mean={np.mean([r['yield'] for r in R if r['variant'] == v]):.3f}")
    import scipy
    meta = dict(label=LABEL, run_id=run_id, git_sha=sha, dirty_src_benchmarks=dirty, params=PARAMS, frozen_sha256=(ROOT / "benchmarks/configs/frozen.sha256").read_text().split()[0]
                if (ROOT / "benchmarks/configs/frozen.sha256").exists() else None,
                d_tot_s=D_TOT, subjects=subs, n_subjects=len(subs), dataset_checksums_raw_sha256=checks,
                access_log_rows_added=len(new), access_log_roles_added=sorted({r["role"] for r in new}),
                python=platform.python_version(), platform=platform.platform(), numpy=np.__version__, scipy=scipy.__version__,
                yw_definition="biased autocovariance, no demeaning, Levinson-Durbin, unregularised, window = last 2^P AR-rate samples (incl. current), refit every AR step",
                sign_convention="d = err(YW) - err(DCD); d > 0 => DCD better. CI = HL with one-sided bounds at alpha=0.025 each side (stats.hl_lower/upper_bound)",
                comparisons=cmps, per_variant_mean_abs_deg={v: err[v] for v in IDX}, cost=COST, wall_s=time.time() - t0)
    (out / "summary.json").write_text(json.dumps(meta, indent=1, default=float) + "\n")
    log(f"total wall {time.time() - t0:.0f}s; wrote {out}")


if __name__ == "__main__":
    main()
