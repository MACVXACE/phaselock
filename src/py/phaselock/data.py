"""ds004148 access layer (SPEC §6). Every EEG file open/download/load goes through this module and
is appended to data/access_log.jsonl (T15). Test-subject EEG is refused unless test_unlocked=True,
which only benchmarks/run_eval.py / benchmarks/run_confirm.py may pass after the unlock checks."""
import hashlib
import json
import subprocess
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data"
ACCESS_LOG = DATA / "access_log.jsonl"
SPLIT_PATH = ROOT / "benchmarks" / "configs" / "split.json"
S3 = "https://s3.amazonaws.com/openneuro.org"
PREFIX = "ds004148"
SESSIONS = ("session1", "session2", "session3")
# 10 channels kept: 4 primary/secondary + the 6 pre-registered substitutes (SPEC §6.3)
KEEP = ("Oz", "Fpz", "TP9", "TP10", "O1", "O2", "Fp1", "Fp2", "T7", "T8")
SUBSTITUTES = {"Oz": ("O1", "O2"), "Fpz": ("Fp1", "Fp2"), "TP9": ("T7", "T8"), "TP10": ("T7", "T8")}


class TestLockError(PermissionError):
    pass


def _git_sha():
    try:
        return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:
        return "unknown"


def role_of(subject, split):
    if subject in split["dev"]:
        return "dev"
    if subject in split["test"]:
        return "test"
    raise ValueError(f"{subject} is in neither dev nor test")


def log_access(path, subject, session, role, action, log_path=None):
    rec = {"path": str(path), "subject": subject, "session": session, "role": role, "action": action,
           "utc": datetime.now(timezone.utc).isoformat(), "git_sha": _git_sha()}
    log_path = Path(log_path or ACCESS_LOG)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with open(log_path, "a") as f:
        f.write(json.dumps(rec) + "\n")


def _guard(subject, split, test_unlocked):
    role = role_of(subject, split)
    if role == "test" and not test_unlocked:
        raise TestLockError(f"{subject} is a test subject; test data is locked")
    return role


# ---------- listing ----------
def list_keys(prefix, base=S3):
    """All (key, size) under prefix via the S3 ListObjectsV2 HTTPS endpoint (metadata only)."""
    out, token = [], None
    while True:
        url = f"{base}?prefix={prefix}&list-type=2" + (f"&continuation-token={urllib.parse.quote(token)}" if token else "")
        for attempt in range(5):
            try:
                with urllib.request.urlopen(url, timeout=60) as r:
                    root = ET.fromstring(r.read())
                break
            except (ConnectionError, TimeoutError, urllib.error.URLError):
                if attempt == 4:
                    raise
        ns = {"s": root.tag.split("}")[0].strip("{")}
        for c in root.findall("s:Contents", ns):
            out.append((c.find("s:Key", ns).text, int(c.find("s:Size", ns).text)))
        if root.findtext("s:IsTruncated", namespaces=ns) == "true":
            token = root.findtext("s:NextContinuationToken", namespaces=ns)
        else:
            return out


def ec_stem(subject, session):
    return f"{PREFIX}/{subject}/ses-{session}/eeg/{subject}_ses-{session}_task-eyesclosed"


def ec_keys(subject, session):
    s = ec_stem(subject, session)
    return {"eeg": s + "_eeg.eeg", "vhdr": s + "_eeg.vhdr", "vmrk": s + "_eeg.vmrk"}


def verify_naming(subject, listing):
    """Assert the listing has all 3 EC file triplets for the subject; returns {session: {kind: size}}."""
    sizes = dict(listing)
    out = {}
    for ses in SESSIONS:
        ks = ec_keys(subject, ses)
        missing = [k for k in ks.values() if k not in sizes]
        if missing:
            raise FileNotFoundError(f"missing from listing: {missing}")
        out[ses] = {kind: sizes[k] for kind, k in ks.items()}
    return out


# ---------- download / hash ----------
def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def download(key, dest, subject, session, split, log_path=None, test_unlocked=False):
    role = _guard(subject, split, test_unlocked)
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    log_access(dest, subject, session, role, "download", log_path)
    for attempt in range(5):  # transient network resets happen; the file is rewritten from scratch each try
        try:
            with urllib.request.urlopen(f"{S3}/{key}", timeout=120) as r, open(dest, "wb") as f:
                while b := r.read(1 << 20):
                    f.write(b)
            return dest
        except (ConnectionError, TimeoutError, urllib.error.URLError):
            if attempt == 4:
                raise
    return dest


# ---------- open / reduce ----------
def open_eeg(vhdr_path, subject, session, split, log_path=None, test_unlocked=False):
    """THE one function that opens a raw EEG file. Returns an mne Raw (preloaded)."""
    import mne
    role = _guard(subject, split, test_unlocked)
    log_access(vhdr_path, subject, session, role, "open_raw", log_path)
    return mne.io.read_raw_brainvision(str(vhdr_path), preload=True, verbose="ERROR")


def reduce_raw(raw):
    """-> (float32 [n_keep, T] in µV, kept labels, availability dict). Substitutes need no action here:
    all 10 KEEP channels are stored when present; availability records which primary labels are missing."""
    labels = list(raw.ch_names)
    avail = {c: (c in labels) for c in KEEP}
    kept = [c for c in KEEP if avail[c]]
    x = raw.get_data(picks=kept) * 1e6  # mne returns volts for EEG channels
    return x.astype(np.float32), kept, avail


def required_substitutes(avail):
    """Primary label -> substitute pair, for each of Oz/Fpz/TP9/TP10 that is unavailable (logged)."""
    return {c: list(SUBSTITUTES[c]) for c in SUBSTITUTES if not avail.get(c, False)}


def reduced_paths(subject, session, data_dir=None):
    d = Path(data_dir or DATA) / "reduced" / subject
    return d / f"{session}_ec.npy", d / f"{session}_ec.json"


def reduce_file(subject, session, split, workdir, data_dir=None, log_path=None, fetch=None, test_unlocked=False):
    """Download one EC triplet, hash, open, reduce, write npy+json, delete raw. One file at a time.
    test_unlocked is passed to fetch and open_eeg so a test subject is logged with role=test (and refused if locked)."""
    fetch = fetch or download
    ks = ec_keys(subject, session)
    wd = Path(workdir) / subject / session
    paths = {kind: fetch(k, wd / Path(k).name, subject, session, split, log_path, test_unlocked=test_unlocked)
             for kind, k in ks.items()}
    hashes = {kind: sha256_file(p) for kind, p in paths.items()}
    raw = open_eeg(paths["vhdr"], subject, session, split, log_path, test_unlocked=test_unlocked)
    x, kept, avail = reduce_raw(raw)
    npy, js = reduced_paths(subject, session, data_dir)
    npy.parent.mkdir(parents=True, exist_ok=True)
    np.save(npy, x)
    meta = {"subject": subject, "session": session, "role": role_of(subject, split), "fs": raw.info["sfreq"],
            "n_samples": int(x.shape[1]), "duration_s": x.shape[1] / raw.info["sfreq"], "channels": kept,
            "n_channels_in_file": len(raw.ch_names), "availability": avail,
            "substitutes_required": required_substitutes(avail), "units": "uV",
            "std_uv": {c: float(x[i].std()) for i, c in enumerate(kept)},
            "n_nonfinite": int((~np.isfinite(x)).sum()), "source_key": ks["eeg"],
            "sha256": hashes, "npy_sha256": sha256_file(npy)}
    js.write_text(json.dumps(meta, indent=1) + "\n")
    for p in paths.values():
        Path(p).unlink()
    return meta


def load_reduced(subject, session, split, data_dir=None, log_path=None, test_unlocked=False, action="load_reduced"):
    """Logged loader for reduced EEG: returns (float32 [n_keep, T] µV, meta dict). `action` is the label written to the
    access log (default unchanged; the demo export uses "demo_export")."""
    role = _guard(subject, split, test_unlocked)
    npy, js = reduced_paths(subject, session, data_dir)
    log_access(npy, subject, session, role, action, log_path)
    return np.load(npy), json.loads(js.read_text())


def montage(x, labels, which="primary"):
    """Derive Oz or Fpz re-referenced to mean(TP9, TP10) with the pre-registered substitutes if needed (§6.3)."""
    idx = {c: i for i, c in enumerate(labels)}

    def get(name):
        if name in idx:
            return x[idx[name]].astype(np.float64)
        return np.mean([x[idx[s]] for s in SUBSTITUTES[name]], axis=0, dtype=np.float64)
    sig = "Oz" if which == "primary" else "Fpz"
    ref = 0.5 * (get("TP9") + get("TP10"))
    return get(sig) - ref


# ---------- fetch plans (written, never executed here) ----------
def write_fetch_plan(path, split):
    plan = {
        "status": "NOT EXECUTED. Requires --unlock-test, OSF registration id, committed frozen-config hash (SPEC §6.4).",
        "ds004148_test": {
            "subjects": split["test"], "n": len(split["test"]),
            "order": "S1 (calibration, read by automated calibration step only) then S3 (scoring). S2 NOT fetched before the freeze.",
            "files_per_subject": [ec_keys(split["test"][0], s) for s in ("session1", "session3")],
            "procedure": "reduce_file() one at a time: download -> sha256 -> reduce 10 channels -> delete raw. ~36.6 MB raw per file.",
            "est_raw_gb": round(len(split["test"]) * 2 * 36.6e6 / 1e9, 2),
        },
        "lemon": {
            "status": "[UNVERIFIED — NEEDS DATA] exact URL/layout not checked; no LEMON file or listing was touched.",
            "candidate_root": "https://ftp.gwdg.de/pub/misc/MPI-Leipzig_Mind-Brain-Body-LEMON/ (raw EEG, 2500 Hz)",
            "subset": "60 subjects, seed 20261129, drawn from the subject list after listing; ~15 GB raw, one file at a time",
            "S0": "causal anti-alias FIR 2500->500 Hz designed and frozen BEFORE opening any LEMON file",
            "blocks": "EC blocks 1-2 calibration, 3-8 scoring; trim 2 s after each marker",
            "licence": "PDDL + terms-of-use agreement (verify before download)",
        },
    }
    Path(path).write_text(json.dumps(plan, indent=1) + "\n")
    return plan


def fetch_dev(split, workdir=None, data_dir=None):
    """Dev subjects only, all 3 sessions, resumable (skips already-reduced files)."""
    workdir = workdir or DATA / "raw_tmp"
    for sub in split["dev"]:
        verify_naming(sub, list_keys(f"{PREFIX}/{sub}/"))
        for ses in SESSIONS:
            if reduced_paths(sub, ses, data_dir)[1].exists():
                continue
            m = reduce_file(sub, ses, split, workdir, data_dir)
            print(sub, ses, f"{m['duration_s']:.1f}s", "subs:", m["substitutes_required"], flush=True)


TEST_SESSIONS = ("session1", "session3")  # S1 calibration + S3 scoring; S2 is not needed for the confirmatory run


def fetch_test(split, unlocked, workdir=None, data_dir=None, log_path=None):
    """Test subjects, S1 and S3 only, resumable. Refuses unless `unlocked is True` (caller must have passed
    run_eval.check_unlock). Every access is logged with role=test."""
    if unlocked is not True:
        raise TestLockError("fetch_test: test data is locked (unlocked is not True)")
    workdir = workdir or DATA / "raw_tmp"
    for sub in split["test"]:
        verify_naming(sub, list_keys(f"{PREFIX}/{sub}/"))
        for ses in TEST_SESSIONS:
            if reduced_paths(sub, ses, data_dir)[1].exists():
                continue
            m = reduce_file(sub, ses, split, workdir, data_dir, log_path, test_unlocked=True)
            print(sub, ses, f"{m['duration_s']:.1f}s", "subs:", m["substitutes_required"], flush=True)


if __name__ == "__main__":
    import sys
    sp = json.loads(SPLIT_PATH.read_text())
    if sys.argv[1] == "fetch-dev":
        fetch_dev(sp)
    elif sys.argv[1] == "write-plan":
        write_fetch_plan(sys.argv[2], sp)
