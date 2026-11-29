"""PHASELOCK evaluation runner. Dev mode is the default. Test mode is LOCKED: it requires
--unlock-test AND --osf-id AND a committed benchmarks/configs/frozen.sha256 equal to the SHA-256 of frozen.json
(file tracked in git and unmodified vs HEAD). Usage: python benchmarks/run_eval.py [--config PATH] [--max-subjects N]"""
import argparse
import csv
import hashlib
import json
import platform
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "py"))
from phaselock import compensate as C, data as D, pipeline as P  # noqa: E402

CONFIG = ROOT / "benchmarks" / "configs" / "frozen.json"
HASH_FILE = ROOT / "benchmarks" / "configs" / "frozen.sha256"


class LockError(SystemExit):
    pass


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def git(*a):
    return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True)


def check_unlock(unlock_test, osf_id, config_path=CONFIG, hash_file=HASH_FILE):
    """Return True only if every unlock condition holds; otherwise raise LockError."""
    if not unlock_test:
        return False
    if not osf_id or not re.fullmatch(r"[a-z0-9]{5}", osf_id):
        raise LockError("test mode locked: --osf-id must be a 5-character OSF registration id")
    cfg_hash = sha256_bytes(Path(config_path).read_bytes())
    if not Path(hash_file).exists() or Path(hash_file).read_text().split()[0] != cfg_hash:
        raise LockError("test mode locked: frozen.sha256 missing or does not match frozen.json")
    try:
        rel = str(Path(hash_file).resolve().relative_to(ROOT))
        relc = str(Path(config_path).resolve().relative_to(ROOT))
    except ValueError:
        raise LockError("test mode locked: config/hash files must live inside the repository")
    for f in (rel, relc):
        if git("ls-files", "--error-unmatch", f).returncode != 0 or git("diff", "--quiet", "HEAD", "--", f).returncode != 0:
            raise LockError(f"test mode locked: {f} is not committed (or modified since HEAD)")
    return True


def run_subject(sub, cfg, split, log, test_unlocked=False):
    """One subject: calibrate on S1, score on S3, every method (incl. PHASELOCK via the C kernel) through the C gate."""
    ms = cfg["dev_smoke"]["max_seconds"] if not test_unlocked else None
    ctx = P.load_ctx(sub, split, cfg["channel"], ms, cfg["cal_session"], cfg["score_session"], test_unlocked)
    d_tot = C.d_tot_s(cfg["fs"], cfg["d_act_s"], cfg["d_cmp_samples"])
    rows = []
    for name, p in cfg["methods"].items():
        st = P.make_stream(name, p, ctx, d_tot)
        row, fires, _ = P.evaluate_stream(ctx, st, d_tot)
        rows.append({"subject": sub, "method": name, "channel": cfg["channel"], "iaf_hz": round(ctx["iaf"], 3),
                     "theta": ctx["theta"], "n_samples": ctx["n"], "mask_open_min": round(ctx["mask_open_min"], 3),
                     "mask_sha256": ctx["mask_sha256"], **row})
        log(f"  {sub} {name}: fired={row['n_fired']} mean_abs={row['mean_abs_deg']:.1f}deg wrong_half={row['wrong_half_rate']:.2f}")
    assert len({r["mask_sha256"] for r in rows}) == 1  # one shared mask for every method
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(CONFIG))
    ap.add_argument("--unlock-test", action="store_true")
    ap.add_argument("--osf-id", default="")
    ap.add_argument("--max-subjects", type=int, default=None)
    a = ap.parse_args(argv)
    unlocked = check_unlock(a.unlock_test, a.osf_id, a.config)
    cfg_bytes = Path(a.config).read_bytes()
    cfg, cfg_hash = json.loads(cfg_bytes), sha256_bytes(cfg_bytes)
    split = json.loads((ROOT / cfg["split"]).read_text())
    sha = git("rev-parse", "HEAD").stdout.strip()
    dirty = bool(git("status", "--porcelain", "--", "src", "benchmarks").stdout.strip())
    run_id = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}_{sha[:7]}_{cfg_hash[:8]}_{'test' if unlocked else 'dev'}"
    out = ROOT / "benchmarks" / "results" / run_id
    out.mkdir(parents=True)
    logf = open(out / "run.log", "w")

    def log(s):
        print(s, flush=True)
        logf.write(s + "\n")
        logf.flush()

    log(f"run_id={run_id} mode={'TEST' if unlocked else 'dev'} config_sha256={cfg_hash} git={sha} dirty_src={dirty}")
    (out / "config.json").write_bytes(cfg_bytes)
    subjects = split["test" if unlocked else "dev"]
    avail = [s for s in subjects if all(D.reduced_paths(s, ses)[1].exists() for ses in (cfg["cal_session"], cfg["score_session"]))]
    log(f"subjects: {len(avail)}/{len(subjects)} available" + (f"; missing {sorted(set(subjects) - set(avail))}" if len(avail) < len(subjects) else ""))
    avail = avail[:a.max_subjects]
    checks = {}
    rows = []
    for s in avail:
        for ses in (cfg["cal_session"], cfg["score_session"]):
            checks[f"{s}/{ses}"] = json.loads(D.reduced_paths(s, ses)[1].read_text())["sha256"]
        rows += run_subject(s, cfg, split, log, test_unlocked=unlocked)
    if rows:
        with open(out / "per_subject.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    import mne, meegkit, scipy
    meta = {"run_id": run_id, "git_sha": sha, "dirty_src": dirty, "config_sha256": cfg_hash, "mode": "test" if unlocked else "dev",
            "dataset_checksums_raw_sha256": checks, "python": platform.python_version(), "platform": platform.platform(),
            "packages": {"numpy": np.__version__, "scipy": scipy.__version__, "mne": mne.__version__, "meegkit": meegkit.__version__},
            "cecht_commit": git("-C", str(ROOT / "vendor" / "cecHT"), "rev-parse", "HEAD").stdout.strip() or None,
            "n_subjects": len(avail), "note": "PHASELOCK kernel not included (kernel/binding owned by another engineer)"}
    (out / "meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    log(f"wrote {out}")
    return out


if __name__ == "__main__":
    main()
