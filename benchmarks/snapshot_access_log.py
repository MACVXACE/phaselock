"""Committable snapshot of the git-ignored file-access audit log (data/access_log.jsonl): SHA-256 of the file as it stands,
row counts by role and action, and the commits/sessions of every test-role row. Paths are not copied (they contain the local
home directory). usage: python benchmarks/snapshot_access_log.py  -> writes docs/ACCESS_LOG_SNAPSHOT.json"""
import collections, hashlib, json
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
log = ROOT / "data" / "access_log.jsonl"
raw = log.read_bytes()
rows = [json.loads(l) for l in raw.decode().splitlines() if l.strip()]
test = [r for r in rows if r.get("role") == "test"]
snap = {
    "file": "data/access_log.jsonl (git-ignored; kept on the author's machine)",
    "snapshot_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "sha256": hashlib.sha256(raw).hexdigest(),
    "n_rows": len(rows),
    "rows_by_role": dict(collections.Counter(r.get("role") for r in rows)),
    "rows_by_role_action": {f"{k[0]}/{k[1]}": v for k, v in sorted(collections.Counter((r.get("role"), r.get("action")) for r in rows).items())},
    "test_rows_by_git_sha_action": {f"{k[0][:7]}/{k[1]}": v for k, v in sorted(collections.Counter((r.get("git_sha"), r.get("action")) for r in test).items())},
    "test_subjects": len({r.get("subject") for r in test}),
    "test_sessions": sorted({r.get("session") for r in test}),
    "lemon_rows": sum(1 for r in rows if "lemon" in json.dumps(r).lower()),
    "test_utc_first_last": [min(r["utc"] for r in test), max(r["utc"] for r in test)] if test else None,
    "note": "The log grows with every logged read, so a later snapshot has a different hash; earlier rows are append-only.",
}
(ROOT / "docs" / "ACCESS_LOG_SNAPSHOT.json").write_text(json.dumps(snap, indent=1) + "\n")
print(json.dumps(snap, indent=1))
