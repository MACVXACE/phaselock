import json
import numpy as np
import pytest
from phaselock import data

SPLIT = {"dev": ["sub-01"], "test": ["sub-02"]}


def write_bv(dirpath, stem, labels, x_uv):
    """x_uv: [n_ch, T]. Minimal BrainVision float32 multiplexed."""
    hdr = ["Brain Vision Data Exchange Header File Version 1.0", "[Common Infos]", f"DataFile={stem}.eeg",
           f"MarkerFile={stem}.vmrk", "DataFormat=BINARY", "DataOrientation=MULTIPLEXED",
           f"NumberOfChannels={len(labels)}", "SamplingInterval=2000", "[Binary Infos]",
           "BinaryFormat=IEEE_FLOAT_32", "[Channel Infos]"] + [f"Ch{i+1}={c},,1" for i, c in enumerate(labels)]
    (dirpath / f"{stem}.vhdr").write_text("\n".join(hdr) + "\n")
    (dirpath / f"{stem}.vmrk").write_text("Brain Vision Data Exchange Marker File, Version 1.0\n[Common Infos]\nDataFile=%s.eeg\n[Marker Infos]\n" % stem)
    x_uv.T.astype("<f4").tofile(dirpath / f"{stem}.eeg")


def test_naming_and_listing():
    k = data.ec_keys("sub-01", "session2")
    assert k["eeg"] == "ds004148/sub-01/ses-session2/eeg/sub-01_ses-session2_task-eyesclosed_eeg.eeg"
    listing = [(v, 10) for s in data.SESSIONS for v in data.ec_keys("sub-01", s).values()]
    assert set(data.verify_naming("sub-01", listing)) == set(data.SESSIONS)
    with pytest.raises(FileNotFoundError):
        data.verify_naming("sub-01", listing[:-1])


def test_test_subject_refused_and_not_logged(tmp_path):
    log = tmp_path / "log.jsonl"
    with pytest.raises(data.TestLockError):
        data.open_eeg(tmp_path / "x.vhdr", "sub-02", "session1", SPLIT, log)
    with pytest.raises(data.TestLockError):
        data.download("k", tmp_path / "x", "sub-02", "session1", SPLIT, log)
    with pytest.raises(data.TestLockError):
        data.load_reduced("sub-02", "session1", SPLIT, tmp_path, log)
    assert not log.exists()


def test_reduce_roundtrip_and_logging(tmp_path):
    labels = ["Fp1", "Fp2", "T7", "T8", "O1", "O2", "Oz", "Fpz", "TP9", "TP10", "Cz"]
    rng = np.random.default_rng(0)
    x = rng.normal(0, 10, (len(labels), 1000)).astype(np.float32)
    src = tmp_path / "src"; src.mkdir()
    stem = "sub-01_ses-session1_task-eyesclosed_eeg"

    def fake_fetch(key, dest, subject, session, split, log_path=None, test_unlocked=False):
        from pathlib import Path
        import shutil
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not (src / Path(key).name).exists():
            write_bv(src, stem, labels, x)
        shutil.copy(src / Path(key).name, dest)
        data.log_access(dest, subject, session, "dev", "download", log_path)
        return dest

    log = tmp_path / "log.jsonl"
    meta = data.reduce_file("sub-01", "session1", SPLIT, tmp_path / "raw", tmp_path / "d", log, fetch=fake_fetch)
    assert meta["substitutes_required"] == {} and meta["fs"] == 500.0 and meta["duration_s"] == 2.0
    assert list((tmp_path / "raw" / "sub-01" / "session1").iterdir()) == []  # raw deleted
    y, m = data.load_reduced("sub-01", "session1", SPLIT, tmp_path / "d", log)
    assert y.dtype == np.float32
    assert np.allclose(y[m["channels"].index("Oz")], x[labels.index("Oz")], atol=1e-3)
    recs = [json.loads(l) for l in log.read_text().splitlines()]
    assert {r["action"] for r in recs} == {"download", "open_raw", "load_reduced"}
    assert all(r["subject"] == "sub-01" and r["role"] == "dev" and r["git_sha"] for r in recs)


def test_substitutes_and_montage():
    avail = {c: c not in ("Fpz",) for c in data.KEEP}
    assert data.required_substitutes(avail) == {"Fpz": ["Fp1", "Fp2"]}
    labels = ["Fp1", "Fp2", "TP9", "TP10", "Oz"]
    x = np.arange(5)[:, None] * np.ones((5, 4), np.float32)
    assert np.allclose(data.montage(x, labels, "forehead"), 0.5 * (0 + 1) - 0.5 * (2 + 3))
    assert np.allclose(data.montage(x, labels, "primary"), 4 - 2.5)


# ---------- fetch_test (confirmatory test-subject fetch path; exercised with mocks only, never for real) ----------
SPLIT2 = {"dev": ["sub-01", "sub-03"], "test": ["sub-02", "sub-04"]}


def test_fetch_test_refuses_when_locked(tmp_path, monkeypatch):
    monkeypatch.setattr(data, "list_keys", lambda *a, **k: pytest.fail("network touched while locked"))
    monkeypatch.setattr(data, "reduce_file", lambda *a, **k: pytest.fail("reduce touched while locked"))
    for bad in (False, None, 1, "yes"):
        with pytest.raises(data.TestLockError):
            data.fetch_test(SPLIT2, bad, tmp_path / "w", tmp_path / "d", tmp_path / "log.jsonl")
    assert not (tmp_path / "log.jsonl").exists()


def test_fetch_test_only_test_subjects_s1_s3_never_dev(tmp_path, monkeypatch):
    calls, listed = [], []
    monkeypatch.setattr(data, "list_keys", lambda prefix, *a, **k: listed.append(prefix) or [
        (v, 1) for s in data.SESSIONS for v in data.ec_keys(prefix.split("/")[1], s).values()])

    def fake_reduce(sub, ses, split, workdir, data_dir=None, log_path=None, fetch=None, test_unlocked=False):
        calls.append((sub, ses, test_unlocked, str(data_dir), str(workdir)))
        return {"duration_s": 1.0, "substitutes_required": {}}
    monkeypatch.setattr(data, "reduce_file", fake_reduce)
    data.fetch_test(SPLIT2, True, tmp_path / "w", tmp_path / "d")
    assert [(c[0], c[1]) for c in calls] == [(s, ses) for s in SPLIT2["test"] for ses in ("session1", "session3")]
    assert all(c[2] is True for c in calls)
    assert all(not any(d in p for d in SPLIT2["dev"]) for p in listed)
    assert {c[0] for c in calls}.isdisjoint(SPLIT2["dev"])


def test_fetch_test_logs_role_test_through_download_and_open(tmp_path, monkeypatch):
    labels = ["Fp1", "Fp2", "T7", "T8", "O1", "O2", "Oz", "Fpz", "TP9", "TP10", "Cz"]
    x = np.random.default_rng(0).normal(0, 10, (len(labels), 500)).astype(np.float32)
    src = tmp_path / "src"; src.mkdir()
    for ses in data.SESSIONS:
        for sub in SPLIT2["test"]:
            write_bv(src, f"{sub}_ses-{ses}_task-eyesclosed_eeg", labels, x)
    log = tmp_path / "log.jsonl"
    monkeypatch.setattr(data, "list_keys", lambda prefix, *a, **k: [
        (v, 1) for s in data.SESSIONS for v in data.ec_keys(prefix.split("/")[1], s).values()])
    seen = []

    def fake_download(key, dest, subject, session, split, log_path=None, test_unlocked=False):
        import shutil
        role = data._guard(subject, split, test_unlocked)   # same guard as the real download
        seen.append((subject, test_unlocked))
        data.log_access(dest, subject, session, role, "download", log_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(src / Path(key).name, dest)
        return dest
    from pathlib import Path
    monkeypatch.setattr(data, "download", fake_download)
    data.fetch_test(SPLIT2, True, tmp_path / "w", tmp_path / "d", log)
    recs = [json.loads(l) for l in log.read_text().splitlines()]
    assert {r["action"] for r in recs} == {"download", "open_raw"}
    assert all(r["role"] == "test" and r["subject"] in SPLIT2["test"] for r in recs)
    assert all(t for _, t in seen)
    assert {r["session"] for r in recs} == {"session1", "session3"}
    assert all(data.reduced_paths(s, ses, tmp_path / "d")[1].exists() for s in SPLIT2["test"] for ses in ("session1", "session3"))
    assert not data.reduced_paths("sub-01", "session1", tmp_path / "d")[1].exists()


def test_reduce_file_locked_test_subject_refused_before_any_io(tmp_path):
    # without test_unlocked the real download guard refuses (no log row, no file)
    with pytest.raises(data.TestLockError):
        data.reduce_file("sub-02", "session1", SPLIT2, tmp_path / "w", tmp_path / "d", tmp_path / "log.jsonl")
    assert not (tmp_path / "log.jsonl").exists()
