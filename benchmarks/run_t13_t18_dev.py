"""T13 / T18 on real DEV EEG (SPEC 11, audit F-3). All 20 dev subjects, sessions S1 and S3, primary montage, FULL records, the FROZEN
PHASELOCK config built per subject by pipeline.phaselock_cfg (calibration = that subject's S1). Per (subject, session) a fresh kernel
is run and its probe is read: max_bits_* (|v| < 2^bits), n_w_clamp / n_updates, n_e_sat, n_u_sat (AGC + biquad saturations; the
probe does not separate them, so the clipping rate reported is an UPPER bound on AGC clipping). Every observed max is asserted against
its SPEC 3.3 bound; w clamps <= 0.1% of updates; u saturation rate <= 0.1% of samples. Failures are reported as failures, not loosened.

Bounds (|v| < 2^bits): R P+30; r P+39; e*u 39; (delta>>P)*w 49; biquad acc 56; w 20 (|w| <= 2^19);
 forecast acc 52 (|a| <= L*2^19*2^28 = 2^51, derived: SPEC 3.3 erratum row); quadrature yk*cos 40 (FCAST guard: |yk| < 2^25, |cos| <= 2^15);
 quadrature num*csc 26 + bits(max lut_csc_q15) (|num| < 2^26)."""
import csv
import json
import subprocess
import sys
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "py"))
from phaselock import compensate as C, data as D, gt, kernel as K, pipeline as P  # noqa: E402

FS = 500
SPLIT = json.loads((ROOT / "benchmarks/configs/split.json").read_text())
FZ = json.loads((ROOT / "benchmarks/configs/frozen.json").read_text())
CLIP_MAX, WCLAMP_MAX = 0.001, 0.001
FIELDS = ["R", "r", "eu", "ridge", "bq_acc", "w", "fc", "qcos", "qcsc"]


def bounds(cfg):
    cmax = max(int(cfg.lut_csc_q15[i]) for i in range(K.LUT_N))
    return dict(R=cfg.P + 30, r=cfg.P + 39, eu=39, ridge=49, bq_acc=56, w=20, fc=52, qcos=40, qcsc=26 + cmax.bit_length())


def one(sub):
    split = SPLIT
    s1, m1 = D.load_reduced(sub, "session1", split)
    s3, m3 = D.load_reduced(sub, "session3", split)
    cal = D.montage(s1, m1["channels"], "primary")
    sc = D.montage(s3, m3["channels"], "primary")
    d_tot = C.d_tot_s(FS, FZ["d_act_s"], FZ["d_cmp_samples"])
    cfg = P.phaselock_cfg(dict(cal=cal, iaf=gt.iaf_estimate(cal, FS)), FZ["methods"]["PHASELOCK"], d_tot)
    bd = bounds(cfg)
    rows = []
    for name, x in (("S1", cal), ("S3", sc)):
        k = K.Kernel(cfg)
        k.process_block(np.clip(np.round(x * 64), -8388607, 8388607).astype(np.int32))
        p = k.probe()
        r = dict(subject=sub, session=name, n_samples=len(x), n_updates=p.n_updates, n_w_clamp=p.n_w_clamp, n_e_sat=p.n_e_sat, n_u_sat=p.n_u_sat,
                 wclamp_frac=p.n_w_clamp / max(p.n_updates, 1), usat_frac=p.n_u_sat / len(x))
        for f in FIELDS:
            r["bits_" + f] = getattr(p, "max_bits_" + {"R": "R", "r": "r", "eu": "eu", "ridge": "ridge", "bq_acc": "bq_acc", "w": "w",
                                                       "fc": "fc", "qcos": "qcos", "qcsc": "qcsc"}[f])
            r["bound_" + f] = bd[f]
        rows.append(r)
    return rows


if __name__ == "__main__":
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.strip().splitlines()
    run_id = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}_t13_t18_dev"
    out = ROOT / "benchmarks" / "results" / run_id
    out.mkdir(parents=True)
    with Pool(6) as p:
        rows = [r for rs in p.map(one, SPLIT["dev"]) for r in rs]
    with open(out / "per_subject.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    log = [f"run_id={run_id} git={sha} dirty_files={len(dirty)}", "20 dev subjects x {S1, S3}, primary montage, full records, frozen PHASELOCK config (L16 P9 D2 +-2 Hz), "
           f"{sum(r['n_samples'] for r in rows)} samples, {sum(r['n_updates'] for r in rows)} DCD updates", ""]
    ok_all = True
    for fld in FIELDS:
        obs = max(r["bits_" + fld] for r in rows)
        bnd = {r["bound_" + fld] for r in rows}
        worst = max(rows, key=lambda r: r["bits_" + fld])
        viol = [r for r in rows if r["bits_" + fld] > r["bound_" + fld]]
        ok = not viol; ok_all &= ok
        log.append(f"T13 {fld:7s} max observed {obs:2d} bits (at {worst['subject']} {worst['session']})  bound {sorted(bnd)} bits  "
                   f"violations {len(viol)}/{len(rows)}  {'PASS' if ok else 'FAIL'}")
    wc_tot, up_tot = sum(r["n_w_clamp"] for r in rows), sum(r["n_updates"] for r in rows)
    wc_max = max(r["wclamp_frac"] for r in rows)
    us_tot, ns_tot = sum(r["n_u_sat"] for r in rows), sum(r["n_samples"] for r in rows)
    us_max = max(r["usat_frac"] for r in rows)
    ok_wc = wc_max <= WCLAMP_MAX and wc_tot / up_tot <= WCLAMP_MAX
    ok_us = us_max <= CLIP_MAX and us_tot / ns_tot <= CLIP_MAX
    ok_all &= ok_wc and ok_us
    log.append(f"T13 w clamps: total {wc_tot}/{up_tot} updates = {100 * wc_tot / up_tot:.5f}%, worst record {100 * wc_max:.5f}% (limit 0.1%)  {'PASS' if ok_wc else 'FAIL'}")
    log.append(f"T18 u saturation (AGC+biquad clips; upper bound on AGC clipping): total {us_tot}/{ns_tot} = {100 * us_tot / ns_tot:.5f}%, worst record "
               f"{100 * us_max:.5f}% (limit 0.1%)  {'PASS' if ok_us else 'FAIL'}")
    log.append(f"n_e_sat (|e| > 2^24): total {sum(r['n_e_sat'] for r in rows)}")
    log.append(f"records with any u saturation: {sum(r['n_u_sat'] > 0 for r in rows)}/{len(rows)}; with any w clamp: {sum(r['n_w_clamp'] > 0 for r in rows)}/{len(rows)}")
    log.append(f"OVERALL: {'PASS' if ok_all else 'FAIL'}")
    (out / "run.log").write_text("\n".join(log) + "\n")
    (out / "dirty_files.txt").write_text("\n".join(dirty) + "\n")
    print("\n".join(log))
    sys.exit(0 if ok_all else 1)
