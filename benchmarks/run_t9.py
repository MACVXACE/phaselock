"""T9 fidelity (SPEC 3.4 rule 2) on real DEV EEG: 60 s of each dev subject's S1 primary (Oz - mean(TP9,TP10)) signal,
fixed-point C kernel vs float64 oracle. Two configs: kernel default design_config(), and the grid centre point
(L=8, P=11, D=2, band IAF+-2, subject IAF from S1). Thresholds are pre-registered; failures are reported as failures."""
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
THR = dict(median_deg=0.2, p99_deg=1.0, gate_agreement=0.99, trigger_match_frac=0.99, amp_snr_db=40.0)


def _clamped_oracle():
    """Diagnostic only: copy of the committed oracle with f_hat clamped to the 6-14 Hz LUT range before sin/cos (as the C LUT
    index clamp does). The committed oracle.py is NOT modified."""
    src = (ROOT / "src/py/phaselock/oracle.py").read_text()
    old = "                f_hat = dphi * fs / 65536.0\n"
    assert old in src
    ns = {}
    exec(compile(src.replace(old, "                f_hat = min(max(dphi * fs / 65536.0, K.F_LO), K.F_HI)\n"), "oracle_clamped", "exec"), ns)
    return ns["fidelity"]


def one(sub):
    xs, ms = D.load_reduced(sub, "session1", SPLIT)
    x = D.montage(xs, ms["channels"], "primary")
    iaf = gt.iaf_estimate(x, FS)
    seg = x[:60 * FS]
    xi = np.clip(np.round(seg * 64), -8388607, 8388607).astype(np.int32)
    rows = []
    cfgs = {"kernel_default": K.design_config(),
            "grid_centre": K.design_config(fs=FS, iaf=iaf, half_bw=2.0, D=2, L=8, P=11, D_tot_s=0.012,
                                           x_cal=x[60 * FS:120 * FS] * 64.0, warmup_s=6.0, phi_target=32768)}
    for name, cfg in cfgs.items():
        for oname, fid in (("committed_oracle", O.fidelity), ("clamped_oracle_diagnostic", _clamped_oracle())):
            rows.append(dict(subject=sub, config=f"{name}|{oname}", iaf=round(iaf, 2), **fid(xi, cfg)))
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
    for cfg in [f"{a}|{b}" for a in ("kernel_default", "grid_centre") for b in ("committed_oracle", "clamped_oracle_diagnostic")]:
        R = [r for r in rows if r["config"] == cfg]
        for k, op in (("median_deg", "<="), ("p99_deg", "<="), ("gate_agreement", ">="), ("trigger_match_frac", ">="), ("amp_snr_db", ">=")):
            v = np.array([r[k] for r in R], float)
            ok = (v <= THR[k]) if op == "<=" else (v >= THR[k])
            log.append(f"{cfg} {k}: median={np.nanmedian(v):.4g} worst={(np.nanmax(v) if op == '<=' else np.nanmin(v)):.4g} "
                       f"pass {int(np.nansum(ok))}/{len(v)} (thr {op} {THR[k]})")
        log.append(f"{cfg} frac_unstable median={np.median([r['frac_unstable'] for r in R]):.3g}")
    (out / "run.log").write_text("\n".join(log) + "\n")
    print("\n".join(log))
