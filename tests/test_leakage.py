"""T15 leakage tests: split disjointness, access log, test lock, import-graph, causality (prefix invariance)."""
import ast
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "src" / "py" / "phaselock"
sys.path.insert(0, str(ROOT / "benchmarks"))
SPLIT = json.loads((ROOT / "benchmarks/configs/split.json").read_text())


def test_split_disjoint_and_complete():
    dev, test = set(SPLIT["dev"]), set(SPLIT["test"])
    ids = set((ROOT / "data/meta/ids.txt").read_text().split())
    assert not dev & test and len(dev) == 20 and len(test) == 40 and dev | test == ids


def test_split_reproducible():
    from phaselock.split import make_split
    ids = (ROOT / "data/meta/ids.txt").read_text().split()
    assert make_split(ids)["dev"] == SPLIT["dev"] and make_split(ids)["test"] == SPLIT["test"]


# Post-unblinding T15 (Gate 3 juror fix): the single held-out run happened at bf4a88f. Every role=test row must come from that
# run and nothing else: test subjects only, S1/S3 only, git_sha bf4a88f, timestamped after the OSF-ID commit 710bbf6
# (2026-11-29T15:47:37Z, which recorded osf.io/4r79m). Dev rows are dev subjects only. No LEMON row ever.
TEST_RUN_SHA = "bf4a88f"
OSF_LOGGED_UTC = "2026-11-29T15:47:37"


def _log():
    log = ROOT / "data/access_log.jsonl"
    if not log.exists():
        pytest.skip("no access log")
    return [json.loads(l) for l in log.read_text().splitlines()]


def test_access_log_roles_and_subjects():
    for r in _log():
        assert r["role"] in ("dev", "test"), r
        assert r["subject"] in SPLIT[r["role"]] and r["subject"] in r["path"] and r["git_sha"], r
        assert "lemon" not in json.dumps(r).lower(), r


def test_test_rows_only_from_the_single_confirmatory_run():
    """Every role=test row is either from the confirmatory run (bf4a88f, after the OSF-ID commit) or an action=="demo_export" row
    (Gate 4 workbench export) for exactly ONE test subject, S1/S3 only. All 40 test subjects appear in the confirmatory rows."""
    t = [r for r in _log() if r["role"] == "test"]
    demo = [r for r in t if r["action"] == "demo_export"]
    confirm = [r for r in t if r["action"] != "demo_export"]
    for r in confirm:
        assert r["session"] in ("session1", "session3"), r
        assert r["git_sha"].startswith(TEST_RUN_SHA), r
        assert r["utc"][:19] > OSF_LOGGED_UTC, r
    for r in demo:
        assert r["session"] in ("session1", "session3"), r
        assert r["utc"][:19] > OSF_LOGGED_UTC, r
    assert len({r["subject"] for r in demo}) <= 1, "demo_export may touch exactly one test subject"
    if confirm:
        assert {r["subject"] for r in confirm} == set(SPLIT["test"])


def test_demo_export_subject_is_the_median_h1a_subject():
    """The one demo_export test subject must be the subject the DESIGN §1.7 rule picks from the held-out per_subject.csv."""
    demo = {r["subject"] for r in _log() if r["role"] == "test" and r["action"] == "demo_export"}
    if not demo:
        pytest.skip("no demo export yet")
    import export_demo as E
    chosen, _ = E.choose_replay_subject(E.read_rows())
    assert demo == {chosen}


def test_no_test_session2_or_lemon_files_on_disk():
    for sub in SPLIT["test"]:
        assert not (ROOT / "data" / "reduced" / sub / "session2_ec.npy").exists()
        assert not [f for f in (ROOT / "data").glob(f"raw*/{sub}/**/*") if f.is_file()]
    assert not list((ROOT / "data").glob("*lemon*")) and not list((ROOT / "data").glob("*LEMON*"))


def test_lock(tmp_path):
    import run_eval as R
    cfg = tmp_path / "frozen.json"
    cfg.write_text("{}")
    assert R.check_unlock(False, "", cfg, tmp_path / "h") is False
    with pytest.raises(SystemExit):
        R.check_unlock(True, "", cfg, tmp_path / "h")            # no OSF id
    with pytest.raises(SystemExit):
        R.check_unlock(True, "abc12", cfg, tmp_path / "h")       # no hash file
    (tmp_path / "h").write_text("deadbeef")
    with pytest.raises(SystemExit):
        R.check_unlock(True, "abc12", cfg, tmp_path / "h")       # hash mismatch
    (tmp_path / "h").write_text(R.sha256_bytes(b"{}"))
    with pytest.raises(SystemExit):                              # matches but outside the repo / not committed
        R.check_unlock(True, "abc12", cfg, tmp_path / "h")


def test_repo_frozen_config_still_requires_osf_id():
    """The config was frozen and its hash committed (59a9004), so the hash conditions now hold; the OSF id is still required."""
    import run_eval as R
    for bad in ("", "abc", "ABCDE", "abc123"):
        with pytest.raises(SystemExit):
            R.check_unlock(True, bad)
    assert R.check_unlock(False, "4r79m") is False


def test_data_layer_refuses_test_subject():
    from phaselock import data
    with pytest.raises(data.TestLockError):
        data.load_reduced(SPLIT["test"][0], "session3", SPLIT)


# ---------- import graph ----------
CAUSAL = [PKG / "compensate.py", PKG / "gate.py"] + sorted((PKG / "baselines").glob("*.py"))
FORBIDDEN_CALLS = {"filtfilt", "sosfiltfilt", "resample_poly", "resample", "decimate", "filtfilt_zi"}
NONCAUSAL_MODULES = {"phaselock.gt", "phaselock.data", "phaselock.stats"}


def _imports(path):
    pkg = "phaselock.baselines" if path.parent.name == "baselines" else "phaselock"
    out = set()
    for n in ast.walk(ast.parse(path.read_text())):
        if isinstance(n, ast.ImportFrom):
            if n.level:
                base = pkg.split(".")[: len(pkg.split(".")) - (n.level - 1)]
                mod = ".".join(base + ([n.module] if n.module else []))
                out.add(mod)
                out |= {f"{mod}.{a.name}" for a in n.names}
            elif n.module:
                out.add(n.module)
                out |= {f"{n.module}.{a.name}" for a in n.names}
        elif isinstance(n, ast.Import):
            out |= {a.name for a in n.names}
    return out


def _module_path(mod):
    p = ROOT / "src" / "py" / Path(*mod.split("."))
    return p.with_suffix(".py") if p.with_suffix(".py").exists() else None


def _reachable(path):
    seen, stack = set(), [path]
    while stack:
        p = stack.pop()
        for m in _imports(p):
            if m.startswith("phaselock") and m not in seen:
                seen.add(m)
                q = _module_path(m)
                if q:
                    stack.append(q)
    return seen


@pytest.mark.parametrize("path", CAUSAL, ids=lambda p: p.name)
def test_import_graph_causal_modules(path):
    assert not _reachable(path) & NONCAUSAL_MODULES, f"{path.name} reaches a non-causal module"
    for n in ast.walk(ast.parse(path.read_text())):
        name = n.attr if isinstance(n, ast.Attribute) else n.id if isinstance(n, ast.Name) else None
        assert name not in FORBIDDEN_CALLS, f"{path.name} uses {name}"
        if isinstance(n, ast.ImportFrom):
            assert not {a.name for a in n.names} & FORBIDDEN_CALLS, f"{path.name} imports a forbidden function"


def test_scanner_catches_violation(tmp_path):
    bad = tmp_path / "bad.py"
    bad.write_text("from scipy.signal import filtfilt\n")
    assert any(a.name in FORBIDDEN_CALLS for n in ast.walk(ast.parse(bad.read_text())) if isinstance(n, ast.ImportFrom) for a in n.names)


# ---------- behavioural causality: output at t is unchanged when the future is removed ----------
FS = 500
rng = np.random.default_rng(5)
X = np.cos(2 * np.pi * 10.1 * np.arange(8 * FS) / FS) + 0.3 * rng.normal(size=8 * FS)
CUT = 5 * FS


def _methods():
    from phaselock.baselines.burg_ar import BurgAR
    from phaselock.baselines.cl_phase import ETPBaseline, FourierBaseline
    from phaselock.baselines.echt import CEchtBaseline, EchtBaseline
    from phaselock.baselines.phastimate_ar import PhastimateAR
    return {"ecHT": EchtBaseline(FS, 10.1, 2, 1, 1.0), "c-ecHT": CEchtBaseline(FS, 10.1, 2, 1, 1.0),
            "phastimate": PhastimateAR(FS), "Fourier": FourierBaseline(FS, 1.0), "ETP": ETPBaseline(FS, 50, 0.5),
            "Burg": BurgAR(FS, 10.1)}


@pytest.mark.parametrize("name", ["ecHT", "c-ecHT", "phastimate", "Fourier", "ETP", "Burg"])
def test_prefix_invariance(name):
    m = _methods()[name]
    full = m.run(X, step=10)[0][:CUT]
    pre = m.run(X[:CUT], step=10)[0]
    assert np.array_equal(full, pre, equal_nan=True)


def test_prefix_invariance_tracker_envelope():
    from phaselock import compensate as C, gate as G
    ph = C.wrap(2 * np.pi * 10.1 * np.arange(len(X)) / FS)
    assert np.array_equal(C.track_frequency(ph, FS)[:CUT], C.track_frequency(ph[:CUT], FS), equal_nan=True)
    assert np.array_equal(G.shared_envelope(X, FS, 10.1)[:CUT], G.shared_envelope(X[:CUT], FS, 10.1))
