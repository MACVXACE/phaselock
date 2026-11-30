"""T9 fidelity (SPEC 3.4 rule 2) on real DEV EEG: 60 s of each dev subject's S1 primary (Oz - mean(TP9,TP10)) signal,
fixed-point C kernel vs float64 oracle. Three configs: kernel default design_config(), the grid centre point
(L=8, P=11, D=2, band IAF+-2, subject IAF from S1) and the tuned frozen candidate (frozen.json: L=16, P=9, D=2, band IAF+-2).
Each is scored against the oracle that selects the kernel's LUT row (SPEC rule) and, as a diagnostic row, an ideal-continuous-frequency oracle. Thresholds are pre-registered; failures are reported as failures."""
import csv
import json
import sys
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "py"))
from phaselock import data as D, gt, kernel as K, oracle as O  # noqa: E402

SPLIT = json.loads((ROOT / "benchmarks/configs/split.json").read_text())
FS = 500
FROZEN = json.loads((ROOT / "benchmarks/configs/frozen.json").read_text())["methods"]["PHASELOCK"]
THR = dict(median_deg=0.2, p99_deg=1.5, gate_agreement=0.99, trigger_match_frac=0.99, amp_snr_db=30.0)  # SPEC v0.4 §3.4 (amended)


def one(sub):
    xs, ms = D.load_reduced(sub, "session1", SPLIT)
    x = D.montage(xs, ms["channels"], "primary")
    iaf = gt.iaf_estimate(x, FS)
    seg = x[:60 * FS]
    xi = np.clip(np.round(seg * 64), -8388607, 8388607).astype(np.int32)
    rows = []
    cal = x[60 * FS:120 * FS] * 64.0
    cfgs = {"kernel_default": K.design_config(),
            "grid_centre": K.design_config(fs=FS, iaf=iaf, half_bw=2.0, D=2, L=8, P=11, D_tot_s=0.012,
                                           x_cal=cal, warmup_s=6.0, phi_target=32768),
            # tuned frozen candidate (benchmarks/configs/frozen.json methods.PHASELOCK), same construction as pipeline.phaselock_cfg
            "frozen_candidate": K.design_config(fs=FS, iaf=iaf, half_bw=FROZEN["half_bw"], D=FROZEN["D"], L=FROZEN["L"], P=FROZEN["P"],
                                                D_tot_s=0.012, x_cal=cal, warmup_s=6.0, phi_target=32768)}
    for name, cfg in cfgs.items():
        for oname, kw in (("kernel_lut_oracle", {}), ("continuous_lut_diagnostic", dict(continuous_lut=True))):
            r = O.fidelity(xi, cfg, arrays=True, **kw)
            err, amp, fl = r.pop("_err_deg"), r.pop("_amp_oracle"), r.pop("_flags")
            q = np.quantile(amp, np.linspace(0, 1, 11))
            strat = {}
            for d in range(10):
                m = (amp >= q[d]) & (amp <= q[d + 1])
                strat[f"amp_dec{d}_median_deg"] = float(np.median(err[m]))
                strat[f"amp_dec{d}_p99_deg"] = float(np.percentile(err[m], 99))
            rows.append(dict(subject=sub, config=f"{name}|{oname}", iaf=round(iaf, 2), **r, **strat))
    return rows


if __name__ == "__main__":
    run_id = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}_t9_fidelity_dev"
    out = ROOT / "benchmarks" / "results" / run_id
    out.mkdir(parents=True)
    with Pool(6) as p:
        rows = [r for rs in p.map(one, SPLIT["dev"]) for r in rs]
    with open(out / "per_subject.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    log = [f"run_id={run_id} 20 dev subjects, S1 primary montage, first 60 s, skip 6 s", f"thresholds={THR}"]
    for cfg in [f"{a}|{b}" for a in ("kernel_default", "grid_centre", "frozen_candidate") for b in ("kernel_lut_oracle", "continuous_lut_diagnostic")]:
        R = [r for r in rows if r["config"] == cfg]
        for k, op in (("median_deg", "<="), ("p99_deg", "<="), ("gate_agreement", ">="), ("trigger_match_frac", ">="), ("amp_snr_db", ">=")):
            v = np.array([r[k] for r in R], float)
            ok = (v <= THR[k]) if op == "<=" else (v >= THR[k])
            log.append(f"{cfg} {k}: median={np.nanmedian(v):.4g} worst={(np.nanmax(v) if op == '<=' else np.nanmin(v)):.4g} "
                       f"pass {int(np.nansum(ok))}/{len(v)} (thr {op} {THR[k]})")
        meds = {k: np.nanmedian([r[k] for r in R]) for k in THR}
        t9 = all((meds[k] <= THR[k]) if k in ("median_deg", "p99_deg") else (meds[k] >= THR[k]) for k in THR)
        log.append(f"{cfg} T9 (SPEC v0.4: median over subjects meets every limit): {'PASS' if t9 else 'FAIL'}")
        if cfg == "frozen_candidate|kernel_lut_oracle":
            frozen_pass = t9
        log.append(f"{cfg} frac_unstable median={np.median([r['frac_unstable'] for r in R]):.3g}")
        log.append(f"{cfg} median-over-subjects |dphase| by oracle-amplitude decile (0=lowest): " +
                   " ".join(f"{np.median([r[f'amp_dec{d}_median_deg'] for r in R]):.3f}" for d in range(10)))
        log.append(f"{cfg} median-over-subjects p99 |dphase| by oracle-amplitude decile: " +
                   " ".join(f"{np.median([r[f'amp_dec{d}_p99_deg'] for r in R]):.2f}" for d in range(10)))
    (out / "run.log").write_text("\n".join(log) + "\n")
    print("\n".join(log))
    sys.exit(0 if frozen_pass else 1)   # make check-all: the frozen PHASELOCK config must pass T9
