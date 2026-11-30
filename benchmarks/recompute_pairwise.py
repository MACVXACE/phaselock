"""Stats-only recompute of the 21 descriptive pairwise comparisons (primary cell) with the corrected Hodges-Lehmann bounds.
Reads only a saved run's per_subject.csv (no method re-run, no EEG read). The original always_reported.json bounds used the
pre-fix stats.hl_lower_bound (Gate 3 juror finding); this writes the corrected ones beside them.
usage: python benchmarks/recompute_pairwise.py <run_dir_name>"""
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
pw = {}
for i, a in enumerate(RC.METHODS):
    for b in RC.METHODS[i + 1:]:
        ea, _ = RC.fill(RC.vec(R, subjects, "primary", "primary", a, "mean_abs_deg"), 90.0)
        eb, _ = RC.fill(RC.vec(R, subjects, "primary", "primary", b, "mean_abs_deg"), 90.0)
        pw[f"{a} vs {b}"] = dict(RC.summarize(ea - eb), contrast=f"err({a}) - err({b}); positive = {b} better", descriptive=True)
pw = RC.clean(pw)
old = json.loads((src / "always_reported.json").read_text())["pairwise_primary_cell"]
sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
out = ROOT / "benchmarks" / "results" / f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}_{sha[:7]}_{run.split('_')[2]}_pairwise_recompute"
out.mkdir(parents=True)
(out / "pairwise_corrected.json").write_text(json.dumps(pw, indent=1) + "\n")
lines = [f"source={run} git={sha} n_subjects={len(subjects)} (stats-only; per_subject.csv unchanged; descriptive, not pre-registered tests)",
         "pair | hl | lcb (orig -> corrected) | ucb (orig -> corrected) | n_positive"]
for k, v in pw.items():
    o = old[k]
    lines.append(f"{k} | {v['hl']:.3f} | {o['lcb']:.3f} -> {v['lcb']:.3f} | {o['ucb']:.3f} -> {v['ucb']:.3f} | {v['n_positive']}")
(out / "run.log").write_text("\n".join(lines) + "\n")
print("\n".join(lines)); print("wrote", out)
