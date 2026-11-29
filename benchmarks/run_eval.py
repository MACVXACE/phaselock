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
from phaselock import compensate as C, data as D, gate as G, gt, stats as S  # noqa: E402
from phaselock.baselines.burg_ar import BurgAR  # noqa: E402
from phaselock.baselines.cl_phase import ETPBaseline, FourierBaseline, etp_train  # noqa: E402
from phaselock.baselines.echt import CEchtBaseline, EchtBaseline  # noqa: E402
from phaselock.baselines.phastimate_ar import PhastimateAR  # noqa: E402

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


def build_method(name, p, fs, iaf, cal_x):
    if name == "ecHT":
        return EchtBaseline(fs, iaf, p["half_bw"], p["filt_order"], p["window_s"]), 0
    if name == "c-ecHT":
        return CEchtBaseline(fs, iaf, p["half_bw"], p["filt_order"], p["window_s"]), 0
    if name == "phastimate-AR":
        return PhastimateAR(fs, window=p["window"], ar_order=p["ar_order"]), p["max_ahead"]
    if name == "Fourier":
        return FourierBaseline(fs, p["window_s"]), 0
    if name == "ETP":
        return ETPBaseline(fs, etp_train(cal_x, fs), p["window_s"]), p["max_ahead"]
    if name == "Burg-AR":
        return BurgAR(fs, iaf, p["half_bw"], p["order"], p["context_s"]), p["max_ahead"]
    raise ValueError(name)


def run_subject(sub, cfg, split, log, test_unlocked=False):
    fs = cfg["fs"]
    xc, mc = D.load_reduced(sub, cfg["cal_session"], split, test_unlocked=test_unlocked)
    xs, ms = D.load_reduced(sub, cfg["score_session"], split, test_unlocked=test_unlocked)
    which = cfg["channel"]
    cal = D.montage(xc, mc["channels"], which)
    sc = D.montage(xs, ms["channels"], which)
    iaf = gt.iaf_estimate(cal, fs)                                   # calibration data only
    theta = G.threshold_s1(G.shared_envelope(cal, fs, iaf), fs)      # calibration data only
    g2, g2var, _ = gt.gt2(sc, fs)                                    # offline GT on the scored record
    n_use = min(len(sc), int(cfg["dev_smoke"]["max_seconds"] * fs)) if not test_unlocked else len(sc)
    x = sc[:n_use]
    mask = G.shared_mask(x, fs, iaf, theta)
    digest = G.mask_digest(mask)
    valid = gt.valid_mask(n_use, fs, cfg["gt_margin_s"])
    ncyc = G.n_alpha_cycles(g2[:n_use], valid)
    d_tot = C.d_tot_s(fs, cfg["d_act_s"], cfg["d_cmp_samples"])
    lag = int(round(d_tot * fs))
    gate = G.Gate(mode=1, phi_target=int(round(cfg["phi_target_rad"] / (2 * np.pi) * 65536)) % 65536,
                  refractory_frac_q8=cfg["gate"]["refractory_frac_q8"],
                  dphi_min_q8=int(C.F_LO / fs * 65536 * 256), dphi_max_q8=int(C.F_HI / fs * 65536 * 256))
    rows = []
    for name, p in cfg["methods"].items():
        m, cap = build_method(name, p, fs, iaf, cal[:int(180 * fs)])
        ahead = C.native_ahead(d_tot, fs, cap) if name in C.NATIVE else 0
        ph, _ = m.run(x, step=cfg["dev_smoke"]["step"], **({"ahead": ahead} if name in C.NATIVE else {}))
        fh = C.track_frequency(ph, fs, cfg["tracker_P_f"])
        pa = C.compensate(name, ph, fh, fs, d_tot, ahead)
        fires, _ = G.run_gate(gate, pa, fh, mask, fs)
        idx = fires + lag                                            # actuation instant
        idx = idx[(idx < n_use) & valid[np.minimum(idx, n_use - 1)]]
        err = C.wrap(g2[idx] - cfg["phi_target_rad"])
        met = S.circ_metrics(err) if len(err) else {k: float("nan") for k in
              ("n", "mean_abs_deg", "rmse_deg", "bias_deg", "sd_deg", "wrong_half_rate")}
        rows.append({"subject": sub, "method": name, "channel": which, "iaf_hz": round(iaf, 3), "theta": theta,
                     "n_samples": n_use, "n_fired": len(idx), "gt2_cycles": round(ncyc, 1),
                     "yield": len(idx) / ncyc if ncyc else float("nan"), "ahead_samples": ahead,
                     "mask_open_min": round(mask[valid].sum() / fs / 60, 3), "mask_sha256": digest,
                     "gt2_cvar_at_fire": float(np.mean(g2var[idx])) if len(idx) else float("nan"), **met})
        log(f"  {sub} {name}: fired={len(idx)} mean_abs={met['mean_abs_deg']:.1f}deg wrong_half={met['wrong_half_rate']:.2f}")
    assert len({r["mask_sha256"] for r in rows}) == 1  # same mask for every method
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
