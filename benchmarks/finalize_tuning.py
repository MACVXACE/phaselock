"""Read a run_tune.py summary.json: print the tuning table, edge-of-grid flags, descriptive dev contrasts and the MDE from the
dev paired differences (c-ecHT minus PHASELOCK; positive = PHASELOCK better), and write the frozen-config CANDIDATE
benchmarks/configs/frozen.json. Never writes frozen.sha256."""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "py"))
from phaselock import stats as S  # noqa: E402

run = sys.argv[1]
summ = json.loads((ROOT / "benchmarks/results" / run / "summary.json").read_text())
lines = [f"| method | chosen point | edge dims | dev median | dev mean +- SD | yield | wrong-half |", "|---|---|---|---|---|---|---|"]
for m, v in summ.items():
    b = v["best"]
    edge = ",".join(k for k, e in v["edge"].items() if e) or "-"
    lines.append(f"| {m} | {b['params']} | {edge} | {b['median']:.1f} | {b['mean']:.1f} +- {b['sd']:.1f} | {b['yield_mean']:.2f} | {b['wrong_half_mean']:.3f} |")
subs = sorted(summ["PHASELOCK"]["best"]["per_subject"])
ph = np.array([summ["PHASELOCK"]["best"]["per_subject"][s] for s in subs])
ce = np.array([summ["c-ecHT"]["best"]["per_subject"][s] for s in subs])
d = ce - ph
sd = float(d.std(ddof=1))
res = S.paired_summary(d)
lines += ["", f"PHASELOCK vs c-ecHT (dev, descriptive): mean diff {d.mean():.2f} deg, SD(diff) {sd:.2f}, HL {res['hl']:.2f}, "
          f"one-sided p {res['p']:.3f}, 97.5% LCB {res['lcb']:.2f}, UCB {res['ucb']:.2f}; MDE(n=40, alpha=0.025, power=0.8) = {S.mde(sd):.2f} deg (SESOI 5 deg)"]
kd = np.array([summ["PHASELOCK-kernel-default"]["best"]["per_subject"][s] for s in subs])
lines.append(f"PHASELOCK kernel default (P=7, +-5 Hz, descriptive, outside grid): mean {kd.mean():.1f} +- {kd.std(ddof=1):.1f}, median {np.median(kd):.1f} "
             f"vs grid-best mean {ph.mean():.1f} +- {ph.std(ddof=1):.1f}, median {np.median(ph):.1f}")
print("\n".join(lines))
(ROOT / "benchmarks/results" / run / "tuning_table.md").write_text("\n".join(lines) + "\n")

old = json.loads((ROOT / "benchmarks/configs/frozen.json").read_text())
new = dict(old)
new["status"] = (f"CANDIDATE from dev tuning run {run} (median-over-dev-subjects of per-subject mean circular abs error, primary cell). "
                 "NOT frozen: no frozen.sha256 exists; test mode stays locked until the founder freezes it.")
new["start_s"], new["margin_s"] = 6.0, 1.0
new["own_gate"] = {"aci_gamma_q16": 655, "aci_alpha_q16": 6554, "q_init": 16384, "label": "Morlet 3 cycles at IAF, D_lab = half length",
                   "bins": "S1 score quantiles 25/50/75%", "theta_tol": "per subject, matched to shared-gate S1 trigger count"}
new["methods"] = {m: summ[m]["best"]["params"] for m in ("PHASELOCK", "c-ecHT", "ecHT", "phastimate-AR", "Fourier", "ETP", "Burg-AR")}
new["tuning"] = {"run": run, "selection": "min over grid of median across dev subjects of per-subject mean circular abs error",
                 "edge_of_grid": {m: [k for k, e in summ[m]["edge"].items() if e] for m in new["methods"]}}
(ROOT / "benchmarks/configs/frozen.json").write_text(json.dumps(new, indent=1) + "\n")
print("wrote benchmarks/configs/frozen.json (candidate); frozen.sha256 NOT written")
