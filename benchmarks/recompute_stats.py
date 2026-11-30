"""Stats-only recompute of the confirmatory hypotheses from a saved run's per_subject.csv (no method is re-run, no EEG is read).
Used after the Gate 3 juror found an off-by-one in stats.hl_lower_bound (SPEC §6.4 rerun rule: documented bug, both results reported).
usage: python benchmarks/recompute_stats.py <run_dir_name>"""
import csv, json, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmarks")); sys.path.insert(0, str(ROOT / "src" / "py"))
import run_confirm as RC

run = sys.argv[1]
src = ROOT / "benchmarks" / "results" / run
R = []
for r in csv.DictReader(open(src / "per_subject.csv")):
    for k, v in r.items():
        try:
            r[k] = float(v) if v != "" else float("nan")
        except ValueError:
            pass
    R.append(r)
subjects = sorted({r["subject"] for r in R})
new = RC.clean(RC.confirmatory(R, subjects, RC.dev_mde_from_tuning()))
old = json.loads((src / "hypotheses.json").read_text())
sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
out = ROOT / "benchmarks" / "results" / f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}_{sha[:7]}_{run.split('_')[2]}_stats_recompute"
out.mkdir(parents=True)
(out / "hypotheses_corrected.json").write_text(json.dumps(new, indent=1) + "\n")
lines = [f"source={run} git={sha} n_subjects={len(subjects)} (stats-only; per_subject.csv unchanged)",
         "key | field | original | corrected"]
for k in new:
    if isinstance(new[k], dict) and "lcb" in new[k]:
        for f in ("p", "hl", "lcb", "ucb", "flag", "descriptive_flag"):
            if f in new[k] or f in old.get(k, {}):
                lines.append(f"{k} | {f} | {old.get(k, {}).get(f)} | {new[k].get(f)}")
(out / "run.log").write_text("\n".join(lines) + "\n")
print("\n".join(lines)); print("wrote", out)
