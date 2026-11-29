"""Python-side kernel tests: T1 (golden SHA-256, C tool == ctypes == WASM), T4 (biquad bit-exactness and noise bound),
T9-style fidelity vs the float64 oracle on synthetic signals. Run `make lib build/golden_tool wasm` first."""
import ctypes as C
import hashlib
import os
import shutil
import subprocess
import tempfile

import numpy as np
import pytest
from scipy import signal

from phaselock import kernel as K
from phaselock import oracle

ROOT = K.ROOT
GOLDEN = os.path.join(ROOT, "tests", "golden")
TOOL = os.path.join(ROOT, "build", "golden_tool")
WASM_RUN = os.path.join(ROOT, "tests", "kernel", "wasm_run.mjs")
HAVE_WASM = os.path.exists(os.path.join(ROOT, "build", "phaselock.mjs")) and shutil.which("node")
FS = 500
N = 10 * FS


def _sig(name):
    n = np.arange(N); t = n / FS
    if name == "zero":
        return np.zeros(N)
    if name == "impulse":
        x = np.zeros(N); x[100] = 1 << 20; return x
    if name == "step":
        x = np.zeros(N); x[100:] = 5000; return x
    if name == "dc":
        return np.full(N, 5000.0)
    if name.startswith("sin"):
        f = float(name[3:]); return 900 * np.cos(2 * np.pi * f * t) + 150 * np.sin(2 * np.pi * 37.3 * t)
    if name == "chirp_amfm":
        am = 1 + 0.5 * np.sin(2 * np.pi * 0.3 * t)
        return 900 * am * np.cos(2 * np.pi * (10 * t - 1.0 / (2 * np.pi * 0.2) * np.cos(2 * np.pi * 0.2 * t))) + 100 * np.sin(2 * np.pi * 51.7 * t)
    raise KeyError(name)


NAMES = ["zero", "impulse", "step", "dc", "sin8", "sin10", "sin12", "chirp_amfm"]


def _golden_cfg():
    return K.design_config()


def _run_c_tool(cfg, x):
    with tempfile.TemporaryDirectory() as d:
        cp, ip, op = (os.path.join(d, s) for s in ("cfg.bin", "in.bin", "out.bin"))
        open(cp, "wb").write(bytes(cfg)); open(ip, "wb").write(np.asarray(x, "<i4").tobytes())
        subprocess.run([TOOL, cp, ip, op], check=True)
        return open(op, "rb").read()


def _run_wasm(cfg, x):
    with tempfile.TemporaryDirectory() as d:
        cp, ip, op = (os.path.join(d, s) for s in ("cfg.bin", "in.bin", "out.bin"))
        open(cp, "wb").write(bytes(cfg)); open(ip, "wb").write(np.asarray(x, "<i4").tobytes())
        subprocess.run(["node", WASM_RUN, cp, ip, op], check=True, capture_output=True)
        return open(op, "rb").read()


@pytest.mark.parametrize("name", NAMES)
def test_T1_golden_vectors(name):
    cfg = _golden_cfg()
    x = np.round(_sig(name)).astype(np.int32)
    ctypes_bytes = K.out_stream_bytes(K.Kernel(cfg).process_block(x))
    h_in = hashlib.sha256(x.astype("<i4").tobytes()).hexdigest()
    h_out = hashlib.sha256(ctypes_bytes).hexdigest()
    path = os.path.join(GOLDEN, name + ".sha256")
    if os.environ.get("PL_REGEN_GOLDEN") == "1":
        open(path, "w").write("input %s\noutput %s\n" % (h_in, h_out))
    lines = dict(l.split() for l in open(path).read().strip().splitlines())
    assert lines["input"] == h_in, "input vector differs on this platform (libm?)"
    assert lines["output"] == h_out
    assert hashlib.sha256(_run_c_tool(cfg, x)).hexdigest() == h_out, "C test binary != ctypes"
    if HAVE_WASM:
        assert hashlib.sha256(_run_wasm(cfg, x)).hexdigest() == h_out, "WASM != ctypes"


def test_T1_wasm_present():
    assert HAVE_WASM, "WASM build missing (make wasm) or node absent"


def test_T1_specific_outputs_sane():
    cfg = _golden_cfg()
    zero = K.Kernel(cfg).process_block(np.zeros(N, np.int32))
    assert zero["amp_q15"].max() == 0 and not (zero["flags"] & K.FIRE).any()


def _bq_model(cfg, x):
    """Python integer model of the DF-I cascade: Q2.30 coefficients, exact int accumulator, round-half-up >>30,
    symmetric saturation to +-32767."""
    n = cfg.n_sos
    co = [[cfg.sos_q30[i][j] for j in range(5)] for i in range(n)]
    st = [[0, 0, 0, 0] for _ in range(n)]
    out = np.zeros(len(x), dtype=np.int64)
    for i, v in enumerate(x):
        v = int(v)
        for s in range(n):
            b0, b1, b2, a1, a2 = co[s]
            x1, x2, y1, y2 = st[s]
            acc = b0 * v + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
            o = max(-32767, min(32767, (acc + (1 << 29)) >> 30))
            st[s] = [v, x1, o, y1]
            v = o
        out[i] = v
    return out


@pytest.mark.parametrize("n_sections", [1, 2])
def test_T4_biquad_bit_exact_and_noise_bound(n_sections):
    cfg = K.design_config(n_sections=n_sections, half_bw=4.0)
    lib = K.load_lib()
    lib.pl_bq_step.argtypes = [C.c_void_p, C.c_int32]; lib.pl_bq_step.restype = C.c_int32
    kern = K.Kernel(cfg, lib)
    rng = np.random.default_rng(7)
    n = 60 * FS
    x = (3000 * np.sin(2 * np.pi * 10 * np.arange(n) / FS) + rng.integers(-2000, 2000, n)).astype(np.int64)
    c_out = np.array([lib.pl_bq_step(kern.buf, int(v)) for v in x], dtype=np.int64)
    assert np.array_equal(c_out, _bq_model(cfg, x)), "biquad not bit-exact against the integer model"
    # float sosfilt on the quantised coefficients; |err| <= sum_s 0.5 * ||h_s||_1 (rounding error enters at each
    # section output and passes through 1/A_s then the later sections)
    sos = np.array([[cfg.sos_q30[i][0], cfg.sos_q30[i][1], cfg.sos_q30[i][2], 2**30, cfg.sos_q30[i][3], cfg.sos_q30[i][4]]
                    for i in range(n_sections)], dtype=np.float64) / 2.0**30
    ref = signal.sosfilt(sos, x.astype(np.float64))
    imp = np.zeros(20000); imp[0] = 1
    bound = 0.0
    for s in range(n_sections):
        h = signal.lfilter([1.0], sos[s, 3:], imp)
        if s + 1 < n_sections:
            h = signal.sosfilt(sos[s + 1:], h)
        bound += 0.5 * np.abs(h).sum()
    err = np.abs(c_out - ref).max()
    print("T4 max err %.2f LSB, noise-gain bound %.2f LSB" % (err, bound))
    assert err <= bound + 1e-9


def _fid_signals():
    rng = np.random.default_rng(11)
    t = np.arange(30 * FS) / FS
    noise = lambda: 300 * rng.standard_normal(len(t))
    return {
        "sin10": 900 * np.cos(2 * np.pi * 10 * t) + noise(),
        "fm": 900 * np.cos(2 * np.pi * (10 * t - 0.8 / (2 * np.pi * 0.2) * np.cos(2 * np.pi * 0.2 * t))) + noise(),
        "am_fm": 900 * (1 + 0.5 * np.sin(2 * np.pi * 0.3 * t)) * np.cos(2 * np.pi * (9.5 * t - 1.0 / (2 * np.pi * 0.25) * np.cos(2 * np.pi * 0.25 * t))) + noise(),
    }


@pytest.mark.parametrize("name", ["sin10", "fm", "am_fm"])
def test_T9_fidelity_synthetic(name):
    x = np.round(_fid_signals()[name]).astype(np.int32)
    cfg = K.design_config(phi_target=0)
    r = oracle.fidelity(x, cfg)
    print("T9", name, r)
    assert r["median_deg"] <= 0.2 and r["p99_deg"] <= 1.0
    assert r["gate_agreement"] >= 0.99 and r["trigger_match_frac"] >= 0.99
    assert r["amp_snr_db"] >= 40.0


def test_T7_reset_python():
    cfg = _golden_cfg(); x = np.round(_sig("sin10")).astype(np.int32)
    k = K.Kernel(cfg); a = k.process_block(x); k.reset(); b = k.process_block(x)
    assert np.array_equal(a, b)


def test_T10_no_forbidden_tokens():
    r = subprocess.run(["make", "-s", "check-src"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
