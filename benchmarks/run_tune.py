"""Dev tuning of the pre-registered grids (SPEC 7.1) on the 20 DEV subjects only. Calibrate on S1, score on S3.
Primary cell: Oz - mean(TP9,TP10), GT2, D_act = 10 ms, sigma_act = 0, shared mask. Selection: min over grid points of the
MEDIAN across dev subjects of the per-subject mean circular absolute error (criterion pending SPEC pre-filing amendment).
Resumable: completed (subject, method) tasks are read back from rows.jsonl."""
import argparse
import itertools
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "py"))
from phaselock import compensate as C, pipeline as P, stats as S  # noqa: E402

SPLIT = json.loads((ROOT / "benchmarks/configs/split.json").read_text())
D_ACT = 0.010
D_TOT = C.d_tot_s(P.FS, D_ACT, 1)
GRIDS = {  # SPEC v0.4 §7.1 extended grids (founder decision 2026-11-29; v0.3 grids in git a9cce31)
    "PHASELOCK": dict(L=[12, 16], P=[7, 9], D=[1, 2], half_bw=[1.0, 1.5, 2.0]),
    "c-ecHT": dict(half_bw=[3.0, 4.0, 5.0], filt_order=[1, 2], window_s=[0.125, 0.25, 0.375, 0.5]),
    "ecHT": dict(half_bw=[3.0, 4.0, 5.0], filt_order=[1, 2], window_s=[0.125, 0.25, 0.375, 0.5]),
    "phastimate-AR": dict(window=[500, 1000], ar_order=[30, 50]),
    "Fourier": dict(window_s=[0.25, 0.375, 0.5]),
    "ETP": dict(window_s=[0.5]),
    "Burg-AR": dict(order=[30, 40, 50], context_s=[1.0, 1.5], half_bw=[2.0, 3.0]),
}
# descriptive only, OUTSIDE the grid: kernel's synthetic-tuned default (P=7, band +-5 Hz, L=8, D=2)
EXTRA = {"PHASELOCK-kernel-default": ("PHASELOCK", dict(L=8, P=7, D=2, half_bw=5.0))}
ORDER = ["Burg-AR", "ecHT", "c-ecHT", "phastimate-AR", "Fourier", "ETP", "PHASELOCK", "PHASELOCK-kernel-default"]


def points(method):
    if method in EXTRA:
        return [EXTRA[method][1]]
    g = GRIDS[method]
    return [dict(zip(g, v)) for v in itertools.product(*g.values())]


_ctx = {}


def worker(task):
    sub, method, max_s, smoke = task
    if sub not in _ctx:
        _ctx.clear()
        _ctx[sub] = P.load_ctx(sub, SPLIT, "primary", max_s)
    ctx = _ctx[sub]
    name = EXTRA[method][0] if method in EXTRA else method
    pts = points(method)[:2] if smoke else points(method)
    rows, t0 = [], time.time()
    for i, p in enumerate(pts):
        st = P.make_stream(name, p, ctx, D_TOT)
        row, _, _ = P.evaluate_stream(ctx, st, D_TOT)
        rows.append(dict(subject=sub, method=method, point=i, params=p, iaf_hz=ctx["iaf"], mask_sha256=ctx["mask_sha256"], **row))
    return sub, method, rows, time.time() - t0


def edge_flags(method, params):
    return {k: (len(v) > 1 and params[k] in (min(v), max(v))) for k, v in GRIDS[method].items()} if method in GRIDS else {}


def aggregate(rows):
    out = {}
    for method in ORDER:
        R = [r for r in rows if r["method"] == method]
        if not R:
            continue
        pts = sorted({r["point"] for r in R})
        best = None
        table = []
        for pi in pts:
            Rp = sorted([r for r in R if r["point"] == pi], key=lambda r: r["subject"])
            e = np.array([r["mean_abs_deg"] for r in Rp], float)
            n_nan = int(np.isnan(e).sum())
            e = np.where(np.isnan(e), 90.0, e)  # a subject with no triggers is scored at chance (90 deg)
            table.append(dict(point=pi, params=Rp[0]["params"], median=float(np.median(e)), mean=float(e.mean()),
                              sd=float(e.std(ddof=1)), n_subjects=len(e), n_nan=n_nan, per_subject=dict(zip([r["subject"] for r in Rp], e.tolist())),
                              yield_mean=float(np.mean([r["yield"] for r in Rp])),
                              wrong_half_mean=float(np.nanmean([r["wrong_half_rate"] for r in Rp]))))
            if best is None or table[-1]["median"] < best["median"]:
                best = table[-1]
        out[method] = dict(best=best, edge=edge_flags(method, best["params"]), table=table)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-s", type=float, default=None)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--subjects", type=int, default=20)
    ap.add_argument("--procs", type=int, default=8)
    ap.add_argument("--resume", default=None, help="existing run dir name under benchmarks/results")
    a = ap.parse_args()
    sha = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    run_id = a.resume or f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}_{sha[:7]}_tune_dev{'_smoke' if a.smoke else ''}"
    out = ROOT / "benchmarks" / "results" / run_id
    out.mkdir(parents=True, exist_ok=True)
    rowsf, logf = out / "rows.jsonl", open(out / "run.log", "a")

    def log(s):
        print(s, flush=True); logf.write(s + "\n"); logf.flush()

    done = set()
    rows = []
    if rowsf.exists():
        for l in rowsf.read_text().splitlines():
            r = json.loads(l); rows.append(r); done.add((r["subject"], r["method"]))
    log(f"run_id={run_id} git={sha} max_s={a.max_s} smoke={a.smoke} procs={a.procs} D_act={D_ACT} resumed_tasks={len(done)}")
    subs = SPLIT["dev"][:a.subjects]
    tasks = [(s, m, a.max_s, a.smoke) for m in ORDER for s in subs if (s, m) not in done]
    t0 = time.time()
    with Pool(a.procs) as pool, open(rowsf, "a") as rf:
        for sub, method, rs, dt in pool.imap_unordered(worker, tasks, chunksize=1):
            for r in rs:
                rf.write(json.dumps(r) + "\n")
            rf.flush(); rows += rs
            log(f"[{time.time() - t0:7.0f}s] {sub} {method} {len(rs)} pts in {dt:.0f}s")
    agg = aggregate(rows)
    (out / "summary.json").write_text(json.dumps(agg, indent=1, default=float) + "\n")
    import csv
    with open(out / "per_subject.csv", "w", newline="") as f:
        keys = [k for k in rows[0] if k != "params"] + ["params"]
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader()
        for r in rows:
            w.writerow({**r, "params": json.dumps(r["params"])})
    for m, v in agg.items():
        b = v["best"]
        log(f"{m}: best={b['params']} median={b['median']:.2f} mean={b['mean']:.2f}+-{b['sd']:.2f} edge={[k for k, e in v['edge'].items() if e]} nan_subjects={b['n_nan']}")
    log(f"total wall {time.time() - t0:.0f}s")
