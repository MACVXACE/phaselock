"""T20 robustness (SPEC 11 T20, G2-HW-14; founder W-2 2026-11-30): 50 Hz line noise at 0 dB RELATIVE TO ALPHA POWER added to the scored
signal (S3, primary montage) of all 20 DEV subjects; the FROZEN PHASELOCK config (L16 P9 D2 +-2 Hz, built from the CLEAN S1 calibration,
as in the harness) is run on clean and noisy S3 and compared. DESCRIPTIVE: SPEC states no pass/fail limit for T20. Dev only.
Definitions
 * alpha power = variance of the zero-phase 8-13 Hz band-passed S3 signal (offline measurement in the harness, not the causal path).
 * line = sqrt(2 * P_alpha) * sin(2 pi 50 t + phi0): power P_alpha, i.e. 0 dB re alpha; phi0 uniform, fixed seed per subject.
 * GT2 is computed from the CLEAN S3 (the truth does not contain the interferer); the calibration S1 is clean.
 * The shared gate mask is recomputed from the signal each stream is fed (clean mask for clean, noisy mask for noisy).
 * Trigger metrics: pipeline.evaluate_stream (C gate, d_act 10 ms, frozen). Stream metrics: |PHASELOCK phase_act - GT2(t + D_tot)| at every
   scored sample where the kernel stream is valid and the CLEAN shared mask is open (same sample set for both conditions).
 * Kernel flag rates over scored samples: FCAST (forecast unstable), SAT, invalid; gate outcome rates from the C gate flags."""
import csv
import json
import subprocess
import sys
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "py"))
from phaselock import compensate as C, gate as G, kernel as K, pipeline as P  # noqa: E402

FS = 500
SPLIT = json.loads((ROOT / "benchmarks/configs/split.json").read_text())
FZ = json.loads((ROOT / "benchmarks/configs/frozen.json").read_text())
PL = FZ["methods"]["PHASELOCK"]
D_TOT = C.d_tot_s(FS, FZ["d_act_s"], FZ["d_cmp_samples"])
LINE_HZ, REL_DB = 50.0, 0.0


def alpha_power(x):
    sos = butter(4, [8.0, 13.0], btype="band", fs=FS, output="sos")
    return float(np.var(sosfiltfilt(sos, x - np.mean(x))))


def condition(ctx, x, mask):
    """Run PHASELOCK on signal x (float uV) with the ctx calibration; returns metrics + kernel/gate flag rates."""
    c = dict(ctx, x=x, mask=mask)
    st = P.make_stream("PHASELOCK", PL, c, D_TOT, "score")
    row, fires, gflags = P.evaluate_stream(c, st, D_TOT)
    k = K.Kernel(P.phaselock_cfg(ctx, PL, D_TOT))
    out = k.process_block(np.clip(np.round(x * 64), -8388607, 8388607))
    pr = k.probe()
    v = ctx["valid"]
    nv = int(v.sum())
    rate = lambda m: float(np.mean(m[v]))
    ang = st["ang"].astype(float) / 65536.0 * 2 * np.pi
    t = np.arange(len(x)) + D_TOT * FS
    err = np.abs(np.degrees(C.wrap(ang - (np.interp(t, np.arange(len(ctx["g2unw"])), ctx["g2unw"])))))
    return dict(row, kernel_fcast_rate=rate((out["flags"] & K.ABS_FCAST) != 0), kernel_sat_rate=rate((out["flags"] & K.SAT) != 0),
                stream_invalid_rate=rate(~st["valid"]), n_u_sat=int(pr.n_u_sat), n_w_clamp=int(pr.n_w_clamp), n_updates=int(pr.n_updates),
                gate_fire_rate=rate((gflags & G.PL_FIRE) != 0), gate_closed_rate=rate((gflags & G.PL_ABS_GATE) != 0),
                gate_freq_rate=rate((gflags & G.PL_ABS_FREQ) != 0), gate_refractory_rate=rate((gflags & G.PL_ABS_REFRACTORY) != 0),
                gate_nocross_rate=rate((gflags & G.PL_ABS_NOCROSS) != 0), mask_open_rate=rate(mask != 0), err_deg=err, valid_stream=st["valid"])


def one(sub):
    ctx = P.load_ctx(sub, SPLIT, "primary")             # S1 cal + S3 score, dev (logged)
    x = ctx["x"]
    pa = alpha_power(x)
    rng = np.random.default_rng(20261130 + int(sub.split("-")[1]))
    line = np.sqrt(2 * pa * 10 ** (REL_DB / 10)) * np.sin(2 * np.pi * LINE_HZ * np.arange(len(x)) / FS + rng.uniform(0, 2 * np.pi))
    xn = x + line
    mask_n = G.shared_mask(xn, FS, ctx["iaf"], ctx["theta"])
    res = {}
    for name, sig, mask in (("clean", x, ctx["mask"]), ("noisy", xn, mask_n)):
        res[name] = condition(ctx, sig, mask)
    sel = ctx["valid"] & (ctx["mask"] != 0) & res["clean"].pop("valid_stream") & res["noisy"].pop("valid_stream")
    rows = []
    for name in ("clean", "noisy"):
        e = res[name].pop("err_deg")[sel]
        rows.append(dict(subject=sub, condition=name, alpha_power_uv2=pa, line_power_uv2=pa * 10 ** (REL_DB / 10), iaf=ctx["iaf"],
                         stream_n=int(sel.sum()), stream_median_abs_deg=float(np.median(e)), stream_p99_deg=float(np.percentile(e, 99)), **res[name]))
    return rows


if __name__ == "__main__":
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.strip().splitlines()
    run_id = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}_t20_linenoise_dev"
    out = ROOT / "benchmarks" / "results" / run_id
    out.mkdir(parents=True)
    with Pool(6) as pool:
        rows = [r for rs in pool.map(one, SPLIT["dev"]) for r in rs]
    with open(out / "per_subject.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    cl = {r["subject"]: r for r in rows if r["condition"] == "clean"}
    nz = {r["subject"]: r for r in rows if r["condition"] == "noisy"}
    subs = list(cl)
    log = [f"run_id={run_id} git={sha} dirty_files={len(dirty)}",
           f"T20 (descriptive; no SPEC limit): {LINE_HZ:g} Hz line at {REL_DB:g} dB re alpha power, 20 dev subjects, S3 primary, frozen PHASELOCK config, d_act 10 ms", ""]
    for k, lab in (("mean_abs_deg", "trigger mean |phase error| vs GT2 (deg)"), ("wrong_half_rate", "wrong-half rate"), ("yield", "yield (fires per GT2 cycle)"),
                   ("n_fired", "n fired"), ("stream_median_abs_deg", "stream median |err| (deg)"), ("stream_p99_deg", "stream p99 |err| (deg)"),
                   ("kernel_fcast_rate", "kernel FCAST_UNSTABLE rate"), ("kernel_sat_rate", "kernel SAT flag rate"), ("stream_invalid_rate", "stream invalid rate"),
                   ("gate_fire_rate", "gate FIRE rate"), ("gate_closed_rate", "gate ABS_GATE rate"), ("gate_freq_rate", "gate ABS_FREQ rate"),
                   ("gate_refractory_rate", "gate REFRACTORY rate"), ("gate_nocross_rate", "gate NOCROSS rate"), ("mask_open_rate", "shared mask open rate"),
                   ("n_u_sat", "n_u_sat"), ("n_w_clamp", "n_w_clamp")):
        a = np.array([cl[s][k] for s in subs], float); b = np.array([nz[s][k] for s in subs], float)
        d = b - a
        log.append(f"{lab:42s} clean median {np.nanmedian(a):.4g} (mean {np.nanmean(a):.4g}) | noisy median {np.nanmedian(b):.4g} (mean {np.nanmean(b):.4g}) | "
                   f"paired diff noisy-clean: median {np.nanmedian(d):+.4g}, mean {np.nanmean(d):+.4g}, worst subject {d[np.nanargmax(np.abs(d))]:+.4g}")
    log.append("")
    d = np.array([nz[s]["mean_abs_deg"] - cl[s]["mean_abs_deg"] for s in subs])
    log.append(f"subjects with higher trigger error under noise: {int((d > 0).sum())}/20; per-subject diff range {d.min():+.2f}..{d.max():+.2f} deg")
    (out / "run.log").write_text("\n".join(log) + "\n")
    (out / "dirty_files.txt").write_text("\n".join(dirty) + "\n")
    print("\n".join(log))
