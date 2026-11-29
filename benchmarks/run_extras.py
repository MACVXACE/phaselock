"""Dev-only extras (SPEC 7.3, 9.3): own conformal gate vs shared gate at matched S1 trigger count (H1b/H5 path), random/oracle gate
brackets, all-open (100%) operating point, D_act {0,10,20} ms x sigma_act {0,1,3} ms sweeps, on Oz and the forehead proxy.
Uses the tuned points from a run_tune.py summary.json. Dev subjects only."""
import argparse
import csv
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
from phaselock import compensate as C, conformal as CF, gate as G, pipeline as P  # noqa: E402

SPLIT = json.loads((ROOT / "benchmarks/configs/split.json").read_text())
FS = P.FS
SEED = 20261129
TUNED = {}


def _init(t):
    TUNED.update(t)


def region(n):
    v = np.zeros(n, bool)
    v[int(P.START_S * FS):n - int(P.MARGIN_S * FS)] = True
    return v


def own_gate_rows(ctx, p, d_tot, label):
    st3 = P.make_stream("PHASELOCK", p, ctx, d_tot, "score")
    st1 = P.make_stream("PHASELOCK", p, ctx, d_tot, "cal")
    n1 = len(ctx["cal"])
    v1 = region(n1)
    mask1 = (G.shared_envelope(ctx["cal"], FS, ctx["iaf"]) > ctx["theta"]).astype(np.uint8)
    lag = int(round(d_tot * FS))
    gk = P.gate_kwargs()
    # S1 shared-gate trigger count (calibration target for theta_tol)
    f1, _, _ = G.run_gate(P.CGate(**gk), st1["ang"], st1["dq"], st1["valid"], mask1, st1["score"])
    n_shared1 = int(v1[np.minimum(f1 + lag, n1 - 1)].sum())
    edges = CF.score_edges(st1["score"], st1["valid"] & v1)
    r1 = CF.run_own(st1, ctx["cal"], ctx["iaf"], FS, lag, edges, 65535, [CF.Q_INIT] * 4, gk)
    in1 = v1[np.minimum(r1["cand_t"] + lag, n1 - 1)]
    theta = CF.match_theta(r1["cand_v"][in1], n_shared1)
    r3 = CF.run_own(st3, ctx["x"], ctx["iaf"], FS, lag, edges, theta, r1["q_final"], gk)
    rows = []
    shared, fs_, _ = P.evaluate_stream(ctx, st3, d_tot)
    own_m = P.metrics_row(ctx, P.score_fires(ctx, r3["fires"], d_tot), int(ctx["valid"][np.minimum(r3["fires"] + lag, ctx["n"] - 1)].sum()))
    # delayed-label coverage on S3 candidates: eps vs q_hat in force at the candidate
    w, H = CF.label_kernel(ctx["iaf"], FS)
    eps = np.array([CF.label_err_angle(ctx["x"], int(t) + lag, w, H) if H <= t + lag < ctx["n"] - H else -1 for t in r3["cand_t"]])
    ok = (eps >= 0) & ctx["valid"][np.minimum(r3["cand_t"] + lag, ctx["n"] - 1)]
    fired = np.isin(r3["cand_t"], r3["fires"])
    miscov = float(np.mean(eps[ok] > r3["cand_v"][ok])) if ok.any() else float("nan")
    miscov_f = float(np.mean(eps[ok & fired] > r3["cand_v"][ok & fired])) if (ok & fired).any() else float("nan")
    extra = dict(theta_tol=theta, n_shared_s1=n_shared1, n_own_s1=int(((r1["cand_v"] <= theta) & in1).sum()), edges=edges,
                 n_cand_s3=int(ok.sum()), miscoverage_all=miscov, miscoverage_fired=miscov_f)
    rows.append((f"PHASELOCK|shared", shared, {}))
    rows.append((f"PHASELOCK|own", own_m, extra))
    # brackets and 100% point (same PHASELOCK stream)
    rng = np.random.default_rng(SEED + int(ctx["sub"][-2:]))
    pr = float(ctx["mask"][ctx["valid"]].mean())
    rnd = (rng.random(ctx["n"]) < pr).astype(np.uint8)
    amp = ctx["gt1amp"]
    orc = (amp[np.minimum(np.arange(ctx["n"]) + lag, ctx["n"] - 1)] > np.median(amp[ctx["valid"]])).astype(np.uint8)
    for nm, m in (("open", np.ones(ctx["n"], np.uint8)), ("random", rnd), ("oracle", orc)):
        rows.append((f"PHASELOCK|{nm}", P.evaluate_stream(ctx, st3, d_tot, mask=m)[0], {}))
    return rows


def sweep_rows(ctx, method, p):
    rows = []
    for d_act in (0.0, 0.010, 0.020):
        d_tot = C.d_tot_s(FS, d_act, 1)
        st = P.make_stream(method, p, ctx, d_tot)
        for sig in (0.0, 0.001, 0.003):
            rng = np.random.default_rng(SEED + int(ctx["sub"][-2:]))
            row = P.evaluate_stream(ctx, st, d_tot, sigma_s=sig, rng=rng)[0]
            rows.append((f"{method}|sweep", row, dict(d_act_ms=d_act * 1000, sigma_ms=sig * 1000,
                                                    beyond_horizon=bool(method == "PHASELOCK" and C.native_split(d_tot, 0.0, p["D"] / FS, 16)[2]))))
    return rows


def worker(args):
    sub, max_s = args
    out = []
    for channel in ("primary", "forehead"):
        ctx = P.load_ctx(sub, SPLIT, channel, max_s)
        d10 = C.d_tot_s(FS, 0.010, 1)
        for lab, row, extra in own_gate_rows(ctx, TUNED["PHASELOCK"], d10, channel):
            out.append(dict(subject=sub, channel=channel, label=lab, **row, **extra))
        if channel == "primary":
            for m in ("PHASELOCK", "c-ecHT"):
                for lab, row, extra in sweep_rows(ctx, m, TUNED[m]):
                    out.append(dict(subject=sub, channel=channel, label=lab, **row, **extra))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tuning", required=True, help="run dir name under benchmarks/results containing summary.json")
    ap.add_argument("--max-s", type=float, default=None)
    ap.add_argument("--subjects", type=int, default=20)
    ap.add_argument("--procs", type=int, default=8)
    a = ap.parse_args()
    summ = json.loads((ROOT / "benchmarks/results" / a.tuning / "summary.json").read_text())
    TUNED.update({m: summ[m]["best"]["params"] for m in ("PHASELOCK", "c-ecHT")})
    sha = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    run_id = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}_{sha[:7]}_extras_dev"
    out = ROOT / "benchmarks/results" / run_id
    out.mkdir(parents=True)
    log = open(out / "run.log", "w")
    msg = f"run_id={run_id} tuning={a.tuning} tuned={TUNED} max_s={a.max_s}"
    print(msg); log.write(msg + "\n")
    t0, rows = time.time(), []
    with Pool(a.procs, initializer=_init, initargs=(dict(TUNED),)) as pool:
        for r in pool.imap_unordered(worker, [(s, a.max_s) for s in SPLIT["dev"][:a.subjects]]):
            rows += r
            m = f"[{time.time() - t0:.0f}s] {r[0]['subject']} done"
            print(m, flush=True); log.write(m + "\n"); log.flush()
    keys = sorted({k for r in rows for k in r})
    with open(out / "per_subject.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    for ch in ("primary", "forehead"):
        for lab in ("PHASELOCK|shared", "PHASELOCK|own", "PHASELOCK|open", "PHASELOCK|random", "PHASELOCK|oracle"):
            R = [r for r in rows if r["channel"] == ch and r["label"] == lab]
            m = (f"{ch} {lab}: n={len(R)} mean_abs={np.nanmean([r['mean_abs_deg'] for r in R]):.1f} "
                 f"wrong_half={np.nanmean([r['wrong_half_rate'] for r in R]):.3f} yield={np.nanmean([r['yield'] for r in R]):.2f}")
            print(m); log.write(m + "\n")
    log.write(f"total wall {time.time() - t0:.0f}s\n")
