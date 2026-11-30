"""Runs build/bench_kernel and writes benchmarks/results/<UTC>_kernel_bench[_real]_<cfg>/{config.json,stdout.txt,summary.json}.
  run_kernel_bench.py [cfg_default.bin|cfg_frozen.bin]   synthetic input (as before)
  run_kernel_bench.py --real                             real dev EEG: for each of the 20 dev subjects the FROZEN PHASELOCK config
                                                         (pipeline.phaselock_cfg, same as the harness) over that subject's S1 primary
                                                         clip (ds004148, role=dev via data.load_reduced), 3,000,000 samples in total.
HOST timing only (MacBook Air Apple M2), not MCU. config.json records the git SHA and the raw `git status --porcelain` list."""
import datetime, json, os, platform, subprocess, sys, tempfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src", "py"))
sh = lambda *a: subprocess.run(a, cwd=ROOT, capture_output=True, text=True).stdout.strip()
real = "--real" in sys.argv
args = [a for a in sys.argv[1:] if not a.startswith("--")]
ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
tag = "_real_frozen" if real else ("_" + args[0].split(".")[0] if args else "")
d = os.path.join(ROOT, "benchmarks", "results", ts + "_kernel_bench" + tag); os.makedirs(d)
git_sha, git_status = sh("git", "rev-parse", "HEAD"), sh("git", "status", "--porcelain")  # taken BEFORE this run writes its result dir

if real:
    import json as _j
    import numpy as np
    from phaselock import compensate as Cp, data as Dt, gt, pipeline as P
    split = _j.load(open(os.path.join(ROOT, "benchmarks/configs/split.json")))
    fz = _j.load(open(os.path.join(ROOT, "benchmarks/configs/frozen.json")))
    d_tot = Cp.d_tot_s(500, fz["d_act_s"], fz["d_cmp_samples"])
    wd = os.path.join(ROOT, "build", "t12_real"); os.makedirs(wd, exist_ok=True)
    man = []
    for sub in split["dev"]:
        x, meta = Dt.load_reduced(sub, "session1", split)        # logged role=dev
        cal = Dt.montage(x, meta["channels"], "primary")
        cfg = P.phaselock_cfg(dict(cal=cal, iaf=gt.iaf_estimate(cal, 500)), fz["methods"]["PHASELOCK"], d_tot)
        cp, ip = os.path.join(wd, sub + ".cfg.bin"), os.path.join(wd, sub + ".in.i32")
        open(cp, "wb").write(bytes(cfg))
        open(ip, "wb").write(np.clip(np.round(cal * 64), -8388607, 8388607).astype("<i4").tobytes())
        man.append(f"{cp} {ip}")
    mp = os.path.join(wd, "manifest.txt"); open(mp, "w").write("\n".join(man) + "\n")
    cmd = [os.path.join(ROOT, "build", "bench_kernel"), "--real", mp]
else:
    cmd = [os.path.join(ROOT, "build", "bench_kernel"), os.path.join(ROOT, "build", args[0] if args else "cfg_default.bin")]
res = subprocess.run(cmd, capture_output=True, text=True, check=True)
open(os.path.join(d, "stdout.txt"), "w").write(res.stdout)
bench = json.loads(res.stdout)
sizes = {}
tmp = tempfile.mkdtemp()
srcs = ["pl_agc", "pl_dsp", "pl_cordic", "pl_ar", "pl_kernel", "pl_gate"]
for s in srcs:
    subprocess.run(["cc", "-O2", "-std=c11", "-c", "-o", os.path.join(tmp, s + ".o"), os.path.join(ROOT, "src/kernel", s + ".c")], check=True)
sizes["size_output"] = sh("size", *[os.path.join(tmp, s + ".o") for s in srcs])
wasm = os.path.join(ROOT, "build", "phaselock.wasm")
sizes["wasm_bytes"] = os.path.getsize(wasm) if os.path.exists(wasm) else None
cfgj = dict(label="host: MacBook Air Apple M2 (NOT MCU)", cpu=sh("sysctl", "-n", "machdep.cpu.brand_string"), machine=platform.platform(),
            compiler=sh("cc", "--version").splitlines()[0], flags="-O2 -std=c11 -Wall -Wextra -Wconversion -Werror (no -march=native)",
            git_sha=git_sha, git_dirty=bool(git_status), git_status_porcelain=git_status.splitlines(),
            seed="xorshift64 88172645463325252 (synthetic input only)", warmup="10 s wall clock", samples=bench["n_samples"],
            input=bench["input"], timer="mach_absolute_time", command=" ".join(sys.argv))
json.dump(cfgj, open(os.path.join(d, "config.json"), "w"), indent=2)
c = bench["cfg"]; L, Nu, Mb, k = c["L"], c["Nu"], c["Mb"], c["k"]
# Static op count per AR step, worst case [ESTIMATED - UNVERIFIED ON SILICON]
ops = dict(
    formula=dict(
        MAC="L (pred) + L (R row) + 2L (e*u, ridge) + L*k (forecast) + 4 (quadrature) + 1 (amp)",
        add_compare="(Nu + Mb)*L (argmax scans) + Nu*L (r column update) + ~6L (R/r forgetting, adds) + 80 (CORDIC: 16 iter x 5)",
        move="(L-1)^2 (R diagonal shift) + L (history) + L*k (forecast buffer)",
        cordic_iterations=16, integer_divides="1 per AR step (score) + 1 per fire candidate (scheduler)"),
    numeric=dict(L=L, Nu=Nu, Mb=Mb, k=k, MAC=4 * L + L * k + 5,
                 add_compare=(Nu + Mb) * L + Nu * L + 6 * L + 80, move=(L - 1) ** 2 + L + L * k),
    tag="[ESTIMATED - UNVERIFIED ON SILICON]")
json.dump(dict(bench=bench, footprint=sizes, op_count=ops, config_file="config.json"), open(os.path.join(d, "summary.json"), "w"), indent=2)
print(res.stdout); print(sizes["size_output"]); print("wasm bytes", sizes["wasm_bytes"]); print(json.dumps(ops["numeric"])); print("results in", d)
