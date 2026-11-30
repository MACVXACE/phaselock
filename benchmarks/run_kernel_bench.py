"""Runs build/bench_kernel and writes benchmarks/results/<UTC>_kernel_bench/{config.json,stdout.txt,summary.json}."""
import datetime, json, os, platform, subprocess, sys, tempfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sh = lambda *a: subprocess.run(a, cwd=ROOT, capture_output=True, text=True).stdout.strip()
ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
d = os.path.join(ROOT, "benchmarks", "results", ts + "_kernel_bench" + ("_" + sys.argv[1].split(".")[0] if len(sys.argv) > 1 else "")); os.makedirs(d)
res = subprocess.run([os.path.join(ROOT, "build", "bench_kernel"), os.path.join(ROOT, "build", sys.argv[1] if len(sys.argv) > 1 else "cfg_default.bin")], capture_output=True, text=True, check=True)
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
cfgj = dict(label="host: MacBook Air Apple M2", cpu=sh("sysctl", "-n", "machdep.cpu.brand_string"), machine=platform.platform(),
            compiler=sh("cc", "--version").splitlines()[0], flags="-O2 -std=c11 -Wall -Wextra -Wconversion -Werror (no -march=native)",
            git_sha=sh("git", "rev-parse", "HEAD"), git_dirty=bool(sh("git", "status", "--porcelain")), seed="xorshift64 88172645463325252",
            warmup="10 s wall clock", samples=1000000, timer="mach_absolute_time")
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
