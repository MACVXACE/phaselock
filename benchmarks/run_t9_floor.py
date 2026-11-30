"""T9 float-vs-float floor evidence (SPEC 3.4 / 14 A3, audit F-4). Dev subjects only (20), S1, primary montage, first 60 s, scored after 6 s,
the three configs used in run_t9.py (kernel_default, grid_centre, frozen_candidate; same construction).
(a) INTEGER MIRROR: src/py/phaselock/intmirror.py (pure-Python integer model of the kernel) vs the C kernel on the same 60 s: every output
    field (flags, phase_act, amp, dphi, score), the probe counters and the AR weights must be bit-identical.
(b) FLOAT FLOOR: the float64 oracle on the integer input x (A) vs the SAME oracle on a perturbed input (B). Perturbations are uniform,
    half-width h LSB, fixed seed: h = 0.5 and h = 2^-8, applied at (i) the kernel input x (1/64 uV LSB) and (ii) the AR-stage input y
    (Q15 LSB, the point where the kernel rounds). Metrics as SPEC 3.4 rule 2 (same definitions as oracle.fidelity): circular |dphi|
    median / p99, gate-decision agreement, trigger match <= 1 sample, amplitude SNR. The kernel-vs-oracle values of the cited T9 run are read
    from its per_subject.csv for side-by-side comparison. Nothing is tuned; the numbers are reported whatever they are."""
import csv
import json
import subprocess
import sys
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "py"))
from phaselock import data as D, gt, kernel as K, oracle as O  # noqa: E402
from phaselock.intmirror import IntMirror  # noqa: E402

SPLIT = json.loads((ROOT / "benchmarks/configs/split.json").read_text())
FROZEN = json.loads((ROOT / "benchmarks/configs/frozen.json").read_text())["methods"]["PHASELOCK"]
FS, SKIP = 500, 6.0
THR = dict(median_deg=0.2, p99_deg=1.5, gate_agreement=0.99, trigger_match_frac=0.99, amp_snr_db=30.0)
CITED_T9 = ROOT / "benchmarks/results/20261129T142938Z_t9_fidelity_dev/per_subject.csv"
CASES = [("x_pm0.5LSB", "x", 0.5), ("x_pm2^-8LSB", "x", 2.0**-8), ("y_pm0.5LSB", "y", 0.5), ("y_pm2^-8LSB", "y", 2.0**-8)]


def configs(x, iaf):
    cal = x[60 * FS:120 * FS] * 64.0                       # identical to run_t9.py
    return {"kernel_default": K.design_config(),
            "grid_centre": K.design_config(fs=FS, iaf=iaf, half_bw=2.0, D=2, L=8, P=11, D_tot_s=0.012, x_cal=cal, warmup_s=6.0, phi_target=32768),
            "frozen_candidate": K.design_config(fs=FS, iaf=iaf, half_bw=FROZEN["half_bw"], D=FROZEN["D"], L=FROZEN["L"], P=FROZEN["P"],
                                                D_tot_s=0.012, x_cal=cal, warmup_s=6.0, phi_target=32768)}


def stream_metrics(a, b, cfg):
    """Oracle stream a vs oracle stream b (dicts from run_oracle) with the SPEC 3.4 definitions."""
    s = int(SKIP * cfg.fs_in)
    err = np.abs(O.circ_deg(a["phase_act"][s:], b["phase_act"][s:]))
    fa, fb = O.gate_py(a["phase_act"], a["dphi_q8"], cfg), O.gate_py(b["phase_act"], b["dphi_q8"], cfg)
    ia, ib = np.flatnonzero(fa[s:]), np.flatnonzero(fb[s:])
    d = [int(np.min(np.abs(ib - t))) for t in ia if len(ib) and np.min(np.abs(ib - t)) <= 25]
    snr = 10 * np.log10(np.sum(a["amp"][s:] ** 2) / max(np.sum((a["amp"][s:] - b["amp"][s:]) ** 2), 1e-12))
    return dict(median_deg=float(np.median(err)), p99_deg=float(np.percentile(err, 99)), gate_agreement=float(np.mean(fa[s:] == fb[s:])),
                trigger_match_frac=(sum(v <= 1 for v in d) / len(d)) if d else float("nan"), amp_snr_db=float(snr))


def one(sub):
    xs, ms = D.load_reduced(sub, "session1", SPLIT)         # logged role=dev
    x = D.montage(xs, ms["channels"], "primary")
    iaf = gt.iaf_estimate(x, FS)
    xi = np.clip(np.round(x[:60 * FS] * 64), -8388607, 8388607).astype(np.int32)
    rng = np.random.default_rng(20261130 + int(sub.split("-")[1]))
    u = rng.uniform(-1.0, 1.0, (2, len(xi)))               # one draw per placement, scaled by the half-width
    rows = []
    for cname, cfg in configs(x, iaf).items():
        # (a) integer mirror vs C
        a = K.Kernel(cfg)
        fx = a.process_block(xi)
        m = IntMirror(cfg)
        mo = m.process(xi)
        p = a.probe()
        fields = {f: int((fx[f] != mo[f]).sum()) for f in ("flags", "phase_act", "amp_q15", "dphi_q8", "score_q15")}
        exact = (sum(fields.values()) == 0 and m.probe_counts() == dict(n_u_sat=p.n_u_sat, n_e_sat=p.n_e_sat, n_w_clamp=p.n_w_clamp, n_updates=p.n_updates)
                 and list(p.w_q15)[:cfg.L] == m.w)
        rows.append(dict(subject=sub, config=cname, kind="int_mirror_vs_C", case="", n_mismatch=sum(fields.values()), bit_exact=int(exact)))
        # (b) float floor
        base = O.run_oracle(xi, cfg)
        for case, where, h in CASES:
            if where == "x":
                pert = O.run_oracle(xi.astype(np.float64) + h * u[0], cfg)
            else:
                pert = O.run_oracle(xi, cfg, y_noise=h * u[1])
            rows.append(dict(subject=sub, config=cname, kind="float_vs_float", case=case, **stream_metrics(base, pert, cfg)))
    return rows


def med(v):
    return float(np.nanmedian(np.array(v, float)))


if __name__ == "__main__":
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.strip().splitlines()
    run_id = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}_t9_floor_dev"
    out = ROOT / "benchmarks" / "results" / run_id
    out.mkdir(parents=True)
    with Pool(6) as pool:
        rows = [r for rs in pool.map(one, SPLIT["dev"]) for r in rs]
    keys = ["subject", "config", "kind", "case", "n_mismatch", "bit_exact", "median_deg", "p99_deg", "gate_agreement", "trigger_match_frac", "amp_snr_db"]
    with open(out / "per_subject.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, restval="")
        w.writeheader(); w.writerows(rows)
    log = [f"run_id={run_id} git={sha} dirty_files={len(dirty)}", "20 dev subjects, S1 primary, first 60 s, skip 6 s; perturbations uniform +-h LSB, seed 20261130+subject",
           f"SPEC 3.4 limits (median over subjects must meet each): {THR}", ""]
    mir = [r for r in rows if r["kind"] == "int_mirror_vs_C"]
    for cn in ("kernel_default", "grid_centre", "frozen_candidate"):
        R = [r for r in mir if r["config"] == cn]
        log.append(f"(a) integer mirror vs C kernel, {cn}: bit-exact on {sum(r['bit_exact'] for r in R)}/{len(R)} subjects, total mismatching output fields {sum(r['n_mismatch'] for r in R)}")
    log.append("")
    cited = {}
    if CITED_T9.exists():
        for r in csv.DictReader(open(CITED_T9)):
            if r["config"].endswith("|kernel_lut_oracle"):
                cited[r["config"].split("|")[0]] = cited.get(r["config"].split("|")[0], []) + [r]
    fro_p99, fro_snr = [], []
    for cn in ("kernel_default", "grid_centre", "frozen_candidate"):
        if cn in cited:
            c = cited[cn]
            log.append(f"(ref) kernel-vs-oracle from {CITED_T9.parent.name}, {cn}: median-over-subjects p99 {med([r['p99_deg'] for r in c]):.3f} deg, "
                       f"amp SNR {med([r['amp_snr_db'] for r in c]):.2f} dB, median {med([r['median_deg'] for r in c]):.4f} deg")
        for case, _, _ in CASES:
            R = [r for r in rows if r["kind"] == "float_vs_float" and r["config"] == cn and r["case"] == case]
            m = {k: med([r[k] for r in R]) for k in THR}
            ok = {k: ((m[k] <= THR[k]) if k in ("median_deg", "p99_deg") else (m[k] >= THR[k])) for k in THR}
            p99v = np.array([r["p99_deg"] for r in R]); snrv = np.array([r["amp_snr_db"] for r in R])
            log.append(f"(b) float-vs-float {cn:17s} {case:12s} median-over-subjects: median {m['median_deg']:.4f} deg, p99 {m['p99_deg']:.3f} deg "
                       f"(per-subject range {p99v.min():.2f}..{p99v.max():.2f}, <=1.5 on {int((p99v <= 1.5).sum())}/20), amp SNR {m['amp_snr_db']:.2f} dB "
                       f"(range {snrv.min():.1f}..{snrv.max():.1f}, >=30 on {int((snrv >= 30).sum())}/20), gate agreement {m['gate_agreement']:.4f}, "
                       f"trigger match {m['trigger_match_frac']:.4f}; limits met by median: {all(ok.values())}")
            if cn == "frozen_candidate" and "0.5LSB" in case:        # the +-0.5 LSB cases are the ones SPEC 3.4 cites
                fro_p99.append(m["p99_deg"]); fro_snr.append(m["amp_snr_db"])
    log.append("")
    log.append("CITED CLAIM (SPEC 3.4 / 14 A3): float-vs-float p99 about 1.0-1.1 deg, amplitude SNR 31-34 dB, +-0.5 LSB, frozen configuration.")
    log.append(f"  p99:  frozen_candidate +-0.5 LSB cases give median-over-subjects {', '.join(f'{v:.3f}' for v in fro_p99)} deg -> "
               + ("consistent with 1.0-1.1 deg" if all(0.95 <= v <= 1.15 for v in fro_p99) else "NOT consistent with 1.0-1.1 deg"))
    log.append(f"  SNR:  frozen_candidate +-0.5 LSB cases give median-over-subjects {', '.join(f'{v:.2f}' for v in fro_snr)} dB -> "
               + ("consistent with 31-34 dB" if all(30.5 <= v <= 34.5 for v in fro_snr) else "NOT consistent with 31-34 dB (floor is higher)"))
    (out / "run.log").write_text("\n".join(log) + "\n")
    (out / "dirty_files.txt").write_text("\n".join(dirty) + "\n")
    print("\n".join(log))
