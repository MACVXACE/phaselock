"""Deterministic export of the live workbench's data into web/data/ (DESIGN v0.3 §1.2, §1.7, §1.8, §5).

  python benchmarks/export_demo.py                 -> benchmark.json, replay.json, replay.bin (touches ONE test subject)
  python benchmarks/export_demo.py --build-info    -> build.json only (git sha, wasm sha256); no data access
  python benchmarks/export_demo.py --dry-run --subject sub-01 --max-s 60 --out-dir <dir>
                                                   -> pipeline check on a DEV subject, access log redirected to <out-dir>

Nothing numeric is typed here: every value comes from the frozen results files, or is recomputed from the replay subject's data by
the same code the confirmatory run used. The replay subject is chosen by rule (DESIGN §1.7), computed from per_subject.csv:
  d_i = err(c-ecHT) - err(PHASELOCK), primary channel, primary cell (the H1a paired difference), over the 40 test subjects.
  Sort ascending by (d_i, subject id). With n = 40 there are two middle values (ranks 20 and 21, 1-based); rank 20 is chosen.
The test subject's reduced EEG is loaded through data.load_reduced(test_unlocked=True, action="demo_export"), so the access
log records role=test, action=demo_export."""
import argparse
import csv
import hashlib
import json
import multiprocessing as mp
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "py"))
from phaselock import compensate as C, data as D, gate as G, kernel as K, pipeline as P  # noqa: E402

CONFIRM = "20261129T193734Z_bf4a88f_80db4f10_test_confirm"
RECOMPUTE = "20261130T020530Z_edd623b_80db4f10_stats_recompute"
RESULTS = ROOT / "benchmarks" / "results"
WEB_DATA = ROOT / "web" / "data"
METHODS = ["PHASELOCK", "c-ecHT", "ecHT", "phastimate-AR", "Fourier", "ETP", "Burg-AR"]
BASELINES = ["c-ecHT", "ecHT", "phastimate-AR", "Fourier", "ETP", "Burg-AR"]   # lane order; B cycles from c-ecHT
D_ACTS_MS = (0, 10, 20)
SIGMAS_MS = (0, 3)
RANK_RULE = ("d_i = err(c-ecHT) - err(PHASELOCK) in degrees (H1a paired difference, primary channel, primary cell, S3). "
             "Sort ascending by (d_i, subject id). n = 40 has two middle values (1-based ranks 20 and 21); rank 20 is chosen.")


def rel(p):
    return str(Path(p).relative_to(ROOT))


def git(*a):
    return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True, check=True).stdout.strip()


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def read_rows():
    with open(RESULTS / CONFIRM / "per_subject.csv") as f:
        return list(csv.DictReader(f))


def fnum(v):
    return float(v) if v not in ("", None) else float("nan")


def paired_diffs(rows):
    """subject -> d_i for H1a (primary channel, primary cell)."""
    err = {}
    for r in rows:
        if r["channel"] == "primary" and r["cell"] == "primary" and r["method"] in ("PHASELOCK", "c-ecHT"):
            err[(r["subject"], r["method"])] = fnum(r["mean_abs_deg"])
    subs = sorted({s for s, _ in err})
    return {s: err[(s, "c-ecHT")] - err[(s, "PHASELOCK")] for s in subs}


def choose_replay_subject(rows):
    d = paired_diffs(rows)
    order = sorted(d.items(), key=lambda kv: (kv[1], kv[0]))
    n = len(order)
    pick = order[n // 2 - 1] if n % 2 == 0 else order[n // 2]
    info = {"rule": RANK_RULE, "n": n, "chosen_subject": pick[0], "chosen_rank_1based": order.index(pick) + 1,
            "chosen_d_deg": pick[1], "other_middle": {"subject": order[n // 2][0], "d_deg": order[n // 2][1]} if n % 2 == 0 else None,
            "median_d_deg": float(np.median([v for _, v in order]))}
    return pick[0], info


# ---------------- benchmark.json ----------------
def leaderboard_from_rows(rows):
    """{ "d{ms}_s{ms}": {method: {mean_abs_deg, yield, wrong_half_rate, n}} } over the sweep cell, primary channel, shared mask."""
    out = {}
    for da in D_ACTS_MS:
        for sg in SIGMAS_MS:
            key = f"d{da}_s{sg}"
            out[key] = {}
            for m in METHODS:
                sel = [r for r in rows if r["channel"] == "primary" and r["cell"] == "sweep" and r["method"] == m
                       and abs(float(r["d_act_ms"]) - da) < 1e-9 and abs(float(r["sigma_ms"]) - sg) < 1e-9]
                assert len(sel) == 40, (key, m, len(sel))
                vals = {k: np.array([fnum(r[c]) for r in sel]) for k, c in
                        (("mean_abs_deg", "mean_abs_deg"), ("yield", "yield"), ("wrong_half_rate", "wrong_half_rate"))}
                out[key][m] = {k: (float(np.mean(v)) if np.isfinite(v).all() else None) for k, v in vals.items()}
                out[key][m]["n_subjects"] = len(sel)
                out[key][m]["n_nonfinite_subjects"] = int((~np.isfinite(vals["mean_abs_deg"])).sum())
    return out


def subject_rows(rows, subject):
    """The replay subject's held-out per_subject.csv rows (primary channel, primary cell, D_act 10 ms, shared gate), per method."""
    out = {}
    for r in rows:
        if r["subject"] == subject and r["channel"] == "primary" and r["cell"] == "primary":
            out[r["method"]] = {"mean_abs_deg": fnum(r["mean_abs_deg"]), "n_fired": int(float(r["n_fired"])), "n": int(float(r["n"])),
                                "bias_deg": fnum(r["bias_deg"]), "sd_deg": fnum(r["sd_deg"])}
    assert sorted(out) == sorted(METHODS), subject
    return out


def build_benchmark(rows, subject_info):
    ar = json.loads((RESULTS / CONFIRM / "always_reported.json").read_text())
    meta = json.loads((RESULTS / CONFIRM / "meta.json").read_text())
    hc = json.loads((RESULTS / RECOMPUTE / "hypotheses_corrected.json").read_text())
    lb = leaderboard_from_rows(rows)
    # cross-checks against the published always_reported.json (any mismatch aborts the export)
    for m in METHODS:
        pm = ar["method_means_primary_cell"][m]
        for k in ("mean_abs_deg", "yield", "wrong_half_rate"):
            assert abs(lb["d10_s0"][m][k] - pm[k]) < 1e-9, (m, k, lb["d10_s0"][m][k], pm[k])
        for da in D_ACTS_MS:
            for sg in SIGMAS_MS:
                sw = ar["d_act_sweep_x_jitter"][f"d_act={da}ms,sigma={sg}ms"]["methods"][m]
                assert abs(lb[f"d{da}_s{sg}"][m]["mean_abs_deg"] - sw["mean_abs_deg"]) < 1e-9, (m, da, sg)
                assert abs(lb[f"d{da}_s{sg}"][m]["yield"] - sw["yield_mean"]) < 1e-9, (m, da, sg)
    br = ar["brackets_mean_abs_deg"]
    gating = {m: {"all_open": br[m]["open"], "shared": br[m]["primary"], "yield_all_open": br[m]["yield_open"],
                  "yield_shared": br[m]["yield_primary"]} for m in METHODS}
    brackets = {"method": "PHASELOCK", "random": br["PHASELOCK"]["bracket_random"], "oracle": br["PHASELOCK"]["bracket_oracle"],
                "yield_random": br["PHASELOCK"]["yield_bracket_random"], "yield_oracle": br["PHASELOCK"]["yield_bracket_oracle"]}
    # derived descriptive numbers used by the demo script (§7); computed here, never typed
    gain = [gating[m]["all_open"] - gating[m]["shared"] for m in METHODS]
    top3 = sorted(lb["d10_s0"][m]["mean_abs_deg"] for m in METHODS)[:3]
    # latency cost over the SIX BASELINES ONLY: PHASELOCK alone gets worse at 0 ms, so it is excluded and reported separately
    lat = [lb["d20_s0"][m]["mean_abs_deg"] - lb["d0_s0"][m]["mean_abs_deg"] for m in BASELINES]
    jit = [lb["d10_s3"][m]["mean_abs_deg"] - lb["d10_s0"][m]["mean_abs_deg"] for m in METHODS]
    pl_lb = lambda k: lb[k]["PHASELOCK"]["mean_abs_deg"]   # noqa: E731
    matched_yield = float(np.mean([brackets["yield_random"], gating["PHASELOCK"]["yield_shared"], brackets["yield_oracle"]]))
    yr = [gating[m]["yield_shared"] / gating[m]["yield_all_open"] for m in METHODS]
    derived = {"gating_gain_deg_min": min(gain), "gating_gain_deg_max": max(gain), "top3_spread_deg": top3[-1] - top3[0],
               "latency_cost_0_to_20ms_deg_min": min(lat), "latency_cost_0_to_20ms_deg_max": max(lat),
               "latency_cost_methods": BASELINES,
               "phaselock_err_0ms_minus_10ms_deg": pl_lb("d0_s0") - pl_lb("d10_s0"),
               "jitter_cost_10ms_deg_min": min(jit), "jitter_cost_10ms_deg_max": max(jit), "jitter_cost_methods": METHODS,
               "matched_yield": matched_yield,
               "amp_gate_vs_random_deg": brackets["random"] - gating["PHASELOCK"]["shared"],
               "oracle_headroom_deg": gating["PHASELOCK"]["shared"] - brackets["oracle"],
               "gating_yield_ratio_min": min(yr), "gating_yield_ratio_max": max(yr)}
    # H1b scope (forehead proxy channel, S3): realised yield of PHASELOCK with its own conformal gate vs the shared gate
    def yield_mean(cell):
        v = [fnum(r["yield"]) for r in rows if r["channel"] == "forehead" and r["cell"] == cell and r["method"] == "PHASELOCK"]
        assert len(v) == 40 and np.isfinite(v).all(), cell
        return float(np.mean(v))
    h1b_yield = {"channel": "forehead", "session": "S3", "own": yield_mean("own"), "shared": yield_mean("primary"), "n_subjects": 40}
    frozen = json.loads((ROOT / "benchmarks" / "configs" / "frozen.json").read_text())
    grid_edge = frozen["tuning"]["edge_of_grid"]
    assert sorted(grid_edge) == sorted(METHODS)
    h = {}
    for k in ("H1a", "H1b"):
        s = hc[k]
        h[k] = {x: s[x] for x in ("n", "hl", "lcb", "ucb", "mean_diff", "n_positive", "flag", "unit", "sesoi", "p", "alpha")}
    per_subject = []
    for s in sorted(paired_diffs(rows)):
        e = {r["method"]: fnum(r["mean_abs_deg"]) for r in rows
             if r["subject"] == s and r["channel"] == "primary" and r["cell"] == "primary"}
        per_subject.append({"subject": s, "mean_abs_deg": {m: e[m] for m in METHODS}})
    return {
        "data_class": "BENCHMARK",
        "title": "held-out test, mean circular error at the trough",
        "n_subjects": meta["n_subjects"], "dataset": "ds004148 v1.0.1", "session": "S3", "channel": "Oz - mean(TP9, TP10)",
        "methods": METHODS, "baselines": BASELINES, "d_acts_ms": list(D_ACTS_MS), "sigmas_ms": list(SIGMAS_MS),
        "leaderboard": lb, "gating": gating, "brackets": brackets, "derived": derived, "hypotheses": h,
        "per_subject": per_subject, "h1b_yield": h1b_yield, "grid_edge": grid_edge,
        "replay_subject": subject_info["chosen_subject"], "replay_subject_rows": subject_rows(rows, subject_info["chosen_subject"]),
        "replay_subject_choice": subject_info,
        "provenance": {
            "confirm_run_id": CONFIRM, "confirm_git_sha": meta["git_sha"], "config_sha256": meta["config_sha256"],
            "osf_id": meta["osf_id"], "recompute_run_id": RECOMPUTE,
            "sources": {"leaderboard": f"benchmarks/results/{CONFIRM}/per_subject.csv",
                        "summary": f"benchmarks/results/{CONFIRM}/always_reported.json",
                        "hypotheses": f"benchmarks/results/{RECOMPUTE}/hypotheses_corrected.json"},
            "cecht_commit": meta["cecht_commit"],
        },
    }


# ---------------- replay ----------------
def replay_arrays(subject, split, max_s=None):
    cfg = json.loads((ROOT / "benchmarks" / "configs" / "frozen.json").read_text())
    ctx = P.load_ctx(subject, split, "primary", max_s, cfg["cal_session"], cfg["score_session"],
                     test_unlocked=True, action="demo_export")
    return cfg, ctx


def pack_flags(flags, offsets):
    """gate flags (<= 64) + fire offset (0 or 1) in bit 7."""
    f = np.asarray(flags, np.uint16)
    assert int(f.max()) <= 127
    o = np.asarray(offsets, np.int16)
    assert set(np.unique(o[(f & G.PL_FIRE) > 0]).tolist()) <= {0, 1}
    out = f.astype(np.uint8)
    out[(f & G.PL_FIRE) > 0] |= (o[(f & G.PL_FIRE) > 0].astype(np.uint8) << 7)
    return out


def run_gate_packed(ctx, st, mask):
    from phaselock.gate_c import CGate
    gate = CGate(**P.gate_kwargs())
    fires, offs, flags = G.run_gate(gate, st["ang"], st["dq"], st["valid"], mask, st["score"])
    full = np.zeros(len(flags), np.int16)
    full[np.where(flags & G.PL_FIRE)[0]] = offs
    return pack_flags(flags, full)


_CTX = {}


def _lane_task(task):
    """One (method, D_act) stream: phase lane + gated fire lanes (shared mask, all-open); at D_act 10 ms the benchmark row is reproduced."""
    m, da = task
    c = _CTX
    ctx, cfg = c["ctx"], c["cfg"]
    dt = C.d_tot_s(P.FS, da / 1000.0, 1)
    st = P.make_stream(m, cfg["methods"][m], ctx, dt)
    out = {"check": None}
    if m != "PHASELOCK":
        out["shared"], out["open"], out["phase"] = run_gate_packed(ctx, st, c["mask"]), run_gate_packed(ctx, st, c["ones"]), st["ang"]
    if da == 10 and c["check"]:   # reproduce the benchmark's per-subject row (the CSV is the check, not the source)
        row = P.evaluate_stream(ctx, st, dt, mask=c["mask"])[0]
        ref = fnum(c["by_csv"][m]["mean_abs_deg"])
        assert abs(row["mean_abs_deg"] - ref) < 1e-9, (m, row["mean_abs_deg"], ref)
        out["check"] = {"mean_abs_deg_recomputed": row["mean_abs_deg"], "mean_abs_deg_csv": ref}
    print(f"  {m} D_act={da} ms done", flush=True)
    return out


def build_replay(subject, split, rows, max_s=None):
    cfg, ctx = replay_arrays(subject, split, max_s)
    n, fs = ctx["n"], P.FS
    csv_mask = {r["mask_sha256"] for r in rows if r["subject"] == subject and r["channel"] == "primary" and r["cell"] == "primary"}
    if max_s is None:
        assert csv_mask == {ctx["mask_sha256"]}, "loaded data does not reproduce the benchmark's shared mask"
    x_in = np.clip(np.round(ctx["x"] * 64), -8388607, 8388607).astype(np.int32)   # exactly what make_stream feeds the kernel
    mask = ctx["mask"].astype(np.uint8)
    ones = np.ones(n, np.uint8)
    chunks, index = [], {}
    pos = [0]

    def add(name, arr, dtype):
        a = np.ascontiguousarray(arr, dtype=dtype)
        b = a.tobytes()
        index[name] = {"offset": pos[0], "length": len(b), "dtype": np.dtype(dtype).str, "count": int(a.size)}
        pad = (-len(b)) % 4
        chunks.append(b + b"\0" * pad)
        pos[0] += len(b) + pad

    add("input_q", x_in, "<i4")
    add("mask_shared", mask, "u1")
    add("gt2_angle", G.to_angle(ctx["g2"]), "<u2")
    cfg_info = {}
    for da in D_ACTS_MS:
        dt = C.d_tot_s(fs, da / 1000.0, 1)
        raw = bytes(P.phaselock_cfg(ctx, cfg["methods"]["PHASELOCK"], dt))
        assert len(raw) == 2176
        add(f"cfg_d{da}", np.frombuffer(raw, np.uint8), "u1")
        cfg_info[f"d{da}"] = {"d_tot_s": dt, "d_tot_samples": int(round(dt * fs)), "sha256": sha256_bytes(raw)}
    # Baseline lanes and the PHASELOCK ctypes reference are checked against the benchmark's per-subject row (D_act 10 ms)
    by_csv = {r["method"]: r for r in rows if r["subject"] == subject and r["channel"] == "primary" and r["cell"] == "primary"}
    global _CTX
    _CTX = dict(ctx=ctx, cfg=cfg, mask=mask, ones=ones, by_csv=by_csv, check=max_s is None)
    tasks = [(m, da) for da in D_ACTS_MS for m in BASELINES] + [("PHASELOCK", 10)] * (max_s is None)
    with mp.get_context("fork").Pool(min(len(tasks), 8)) as pool:     # independent (method, D_act) streams; results are collected in task order
        results = pool.map(_lane_task, tasks, chunksize=1)
    checks = {}
    for (m, da), r in zip(tasks, results):
        if r["check"] is not None:
            checks[m] = r["check"]
        if m != "PHASELOCK":
            add(f"lane_{m}_d{da}_shared", r["shared"], "u1")
            add(f"lane_{m}_d{da}_open", r["open"], "u1")
            add(f"phase_{m}_d{da}", r["phase"], "<u2")
    blob = b"".join(chunks)
    manifest = {
        "data_class": "LIVE REPLAY", "dataset": "ds004148 v1.0.1", "subject": subject, "session": "S3", "channel": "Oz - mean(TP9, TP10)",
        "montage_sources": "Oz, TP9, TP10", "fs": fs, "n_samples": n, "duration_s": n / fs, "input_scale": 64,
        "input_unit_note": "int32 = round(microvolts * 64), exactly as pipeline.make_stream feeds the kernel",
        "valid_start": int(np.argmax(ctx["valid"])), "valid_end": int(len(ctx["valid"]) - np.argmax(ctx["valid"][::-1])),
        "iaf_hz": ctx["iaf"], "theta": ctx["theta"], "mask_sha256": ctx["mask_sha256"],
        "mask_open_fraction": float(mask.mean()),
        "phi_target": 32768, "refractory_frac_q8": 205, "dphi_min_q8": P.gate_kwargs()["dphi_min_q8"],
        "dphi_max_q8": P.gate_kwargs()["dphi_max_q8"], "d_acts_ms": list(D_ACTS_MS), "baselines": BASELINES,
        "configs": cfg_info, "frozen_phaselock": cfg["methods"]["PHASELOCK"], "frozen_sha256": json.loads(
            (RESULTS / CONFIRM / "meta.json").read_text())["config_sha256"],
        "index": index, "bin_sha256": sha256_bytes(blob), "bin_bytes": len(blob),
        "benchmark_row_checks": checks,
        "baseline_note": "Baselines are Python; their per-sample phase and gated fire lanes are precomputed for this subject.",
    }
    return manifest, blob


KERNEL_HASH_RULE = "sha256 over, for each file of src/kernel/ in sorted name order: name, NUL, file bytes, NUL"


def kernel_src_hash():
    h = hashlib.sha256()
    for f in sorted((ROOT / "src" / "kernel").iterdir()):
        if f.is_file():
            h.update(f.name.encode() + b"\0" + f.read_bytes() + b"\0")
    return h.hexdigest()


def build_info():
    """Provenance of the shipped kernel: the WASM bytes and a hash of the C source they were built from. No git SHA is
    shown in the UI: the commit that contains this file is one commit after the HEAD it could record."""
    wasm = ROOT / "build" / "phaselock.wasm"
    dirty = bool(git("status", "--porcelain", "--", "src/kernel"))
    return {"git_sha": git("rev-parse", "HEAD"), "src_kernel_dirty": dirty, "src_kernel_sha256": kernel_src_hash(),
            "src_kernel_hash_rule": KERNEL_HASH_RULE, "wasm_sha256": sha256_bytes(wasm.read_bytes()) if wasm.exists() else None}


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj, indent=1, sort_keys=True, allow_nan=False) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build-info", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--subject")
    ap.add_argument("--max-s", type=float)
    ap.add_argument("--out-dir")
    a = ap.parse_args()
    out = Path(a.out_dir) if a.out_dir else WEB_DATA
    out.mkdir(parents=True, exist_ok=True)
    if a.build_info:
        write_json(out / "build.json", build_info())
        print("wrote", out / "build.json")
        return
    split = json.loads((ROOT / "benchmarks" / "configs" / "split.json").read_text())
    rows = read_rows()
    chosen, info = choose_replay_subject(rows)
    print("replay subject:", chosen, "|", info["rule"])
    print(f"  rank {info['chosen_rank_1based']} of {info['n']}, d = {info['chosen_d_deg']:.4f} deg; other middle value: {info['other_middle']}")
    subject = chosen
    if a.dry_run:
        assert a.subject, "--dry-run needs --subject (a DEV subject)"
        assert a.subject in split["dev"], "dry run is for dev subjects only"
        D.ACCESS_LOG = out / "access_log_dryrun.jsonl"
        subject = a.subject
    else:
        assert a.subject in (None, chosen), "the replay subject is fixed by rule; --subject is for --dry-run only"
        assert a.max_s is None
    bench = build_benchmark(rows, info)
    if not a.dry_run:
        write_json(out / "benchmark.json", bench)
    manifest, blob = build_replay(subject, split, rows, a.max_s)
    manifest["subject_choice"] = info
    write_json(out / "replay.json", manifest)
    (out / "replay.bin").write_bytes(blob)
    write_json(out / "build.json", build_info())
    print(f"wrote {out}: benchmark.json={'skipped (dry run)' if a.dry_run else 'ok'}, replay.bin {len(blob)} bytes, "
          f"sha256 {manifest['bin_sha256'][:12]}")


if __name__ == "__main__":
    main()
