"""ctypes binding over build/libphaselock.dylib (the same library that is benchmarked) and the
offline config builder (float64 filter/LUT design, Q-format quantisation). Not in the per-sample path."""
import ctypes as C
import os
import numpy as np
from scipy import signal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
LIB_PATH = os.path.join(ROOT, "build", "libphaselock.dylib")
MAX_L, MAX_K, MAX_SOS, LUT_N, ACI_BINS = 16, 16, 4, 256, 4

FIRE, ABS_WARMUP, ABS_GATE, ABS_FREQ, ABS_FCAST, ABS_REFRACTORY, ABS_NOCROSS, SAT = (1 << i for i in range(8))
GATE_NONE, GATE_SHARED, GATE_OWN = 0, 1, 2
F_LO, F_HI = 6.0, 14.0


class Config(C.Structure):
    _fields_ = [
        ("fs_in", C.c_int32), ("D", C.c_uint8), ("L", C.c_uint8), ("P", C.c_uint8), ("Nu", C.c_uint8),
        ("Mb", C.c_uint8), ("H_log2", C.c_uint8), ("k", C.c_uint8), ("P_hp", C.c_uint8),
        ("P_g", C.c_uint8), ("P_f", C.c_uint8), ("n_sos", C.c_uint8),
        ("sos_q30", C.c_int32 * 5 * MAX_SOS),
        ("delta_q30", C.c_int32), ("agc_seed_q15", C.c_int32),
        ("lut_cos_q15", C.c_int16 * LUT_N), ("lut_csc_q15", C.c_int32 * LUT_N),
        ("lut_bp_phase", C.c_int16 * LUT_N),
        ("dphi_min_q8", C.c_int32), ("dphi_max_q8", C.c_int32),
        ("residual_advance_samples_q8", C.c_int32),
        ("phi_target", C.c_uint16), ("refractory_frac_q8", C.c_uint16), ("blank_samples", C.c_uint16),
        ("warmup_samples", C.c_uint32),
    ]


class Out(C.Structure):
    _fields_ = [("flags", C.c_uint16), ("phase_act", C.c_uint16), ("fire_offset", C.c_int16),
                ("_pad", C.c_int16), ("amp_q15", C.c_int32), ("dphi_q8", C.c_int32), ("score_q15", C.c_int32)]


class Probe(C.Structure):
    _fields_ = [("max_bits_R", C.c_uint8), ("max_bits_r", C.c_uint8), ("max_bits_eu", C.c_uint8),
                ("max_bits_ridge", C.c_uint8), ("max_bits_bq_acc", C.c_uint8), ("max_bits_w", C.c_uint8),
                ("max_bits_fc", C.c_uint8), ("max_bits_qcos", C.c_uint8), ("max_bits_qcsc", C.c_uint8),
                ("n_w_clamp", C.c_uint32), ("n_e_sat", C.c_uint32), ("n_u_sat", C.c_uint32),
                ("n_updates", C.c_uint32), ("w_q15", C.c_int32 * MAX_L)]


class Gate(C.Structure):
    _fields_ = [("mode", C.c_int), ("phi_target", C.c_uint16), ("refractory_frac_q8", C.c_uint16),
                ("dphi_min_q8", C.c_int32), ("dphi_max_q8", C.c_int32),
                ("score_bin_edges_q15", C.c_int32 * (ACI_BINS - 1)), ("q_hat", C.c_uint16 * ACI_BINS),
                ("theta_tol", C.c_uint16), ("aci_gamma_q16", C.c_uint16), ("aci_alpha_q16", C.c_uint16),
                ("prev_phase", C.c_uint16), ("samples_since_fire", C.c_uint32), ("primed", C.c_uint8)]


OUT_DTYPE = np.dtype([("flags", "<u2"), ("phase_act", "<u2"), ("fire_offset", "<i2"), ("_pad", "<i2"),
                      ("amp_q15", "<i4"), ("dphi_q8", "<i4"), ("score_q15", "<i4")])
assert OUT_DTYPE.itemsize == C.sizeof(Out)


def load_lib(path=LIB_PATH):
    lib = C.CDLL(path)
    lib.pl_state_size.restype = C.c_size_t
    lib.pl_init.argtypes = [C.c_void_p, C.POINTER(Config)]
    lib.pl_reset.argtypes = [C.c_void_p]
    lib.pl_process_block.argtypes = [C.c_void_p, C.c_void_p, C.c_void_p, C.c_size_t]
    lib.pl_process_block.restype = C.c_size_t
    lib.pl_get_probe.argtypes = [C.c_void_p, C.POINTER(Probe)]
    lib.pl_notify_fire.argtypes = [C.c_void_p]
    lib.pl_gate_init.argtypes = [C.POINTER(Gate)]
    lib.pl_gate_step.argtypes = [C.POINTER(Gate), C.c_uint16, C.c_int32, C.c_uint8, C.c_int32, C.POINTER(C.c_int16)]
    lib.pl_gate_step.restype = C.c_uint16
    lib.pl_gate_label.argtypes = [C.POINTER(Gate), C.c_uint8, C.c_uint16]
    return lib


class Kernel:
    """One kernel instance. The Config object is kept alive here because the state stores a pointer to it."""

    def __init__(self, cfg, lib=None):
        self.lib = lib or load_lib()
        self.cfg = cfg
        self.buf = C.create_string_buffer(self.lib.pl_state_size())
        rc = self.lib.pl_init(self.buf, C.byref(cfg))
        if rc != 0:
            raise ValueError("pl_init rejected config: %d" % rc)

    def reset(self):
        self.lib.pl_reset(self.buf)

    def process_block(self, x):
        x = np.ascontiguousarray(x, dtype=np.int32)
        out = np.zeros(len(x), dtype=OUT_DTYPE)
        self.lib.pl_process_block(self.buf, x.ctypes.data, out.ctypes.data, len(x))
        return out

    def notify_fire(self):
        self.lib.pl_notify_fire(self.buf)

    def probe(self):
        p = Probe()
        self.lib.pl_get_probe(self.buf, C.byref(p))
        return p


def out_stream_bytes(out):
    """Canonical serialisation of the integer output stream (little endian, packed, 18 B/sample)."""
    parts = [out["flags"].astype("<u2"), out["phase_act"].astype("<u2"), out["fire_offset"].astype("<i2"),
             out["amp_q15"].astype("<i4"), out["dphi_q8"].astype("<i4"), out["score_q15"].astype("<i4")]
    n = len(out)
    rec = np.zeros((n, 18), dtype=np.uint8)
    off = 0
    for a in parts:
        w = a.dtype.itemsize
        rec[:, off:off + w] = a.view(np.uint8).reshape(n, w)
        off += w
    return rec.tobytes()


def _sos_response(sos, f, fs):
    _, h = signal.sosfreqz(sos, worN=f, fs=fs)
    return h


def design_config(fs=500, iaf=10.0, half_bw=5.0, n_sections=1, D=2, L=8, P=7, Nu=4, Mb=15, H_log2=4,
                  k=None, D_tot_s=0.012, P_hp=7, P_g=11, P_f=4, gamma=0.125, x_cal=None,
                  warmup_s=6.0, phi_target=0, refractory_frac=0.8, blank_s=0.0, k_max=MAX_K):
    """Design a pl_config_t. x_cal: calibration segment (float, input units); used for AGC seed and delta only."""
    sos = signal.butter(n_sections, [iaf - half_bw, iaf + half_bw], btype="bandpass", output="sos", fs=fs)
    # Q2.30 cannot hold |b| = 2 (zeros on the unit circle); halve such numerators and move the gain to section 0.
    sos = sos.copy()
    for i in range(1, len(sos)):
        if np.abs(sos[i, :3]).max() >= 1.5:
            sos[i, :3] *= 0.5
            sos[0, :3] *= 2.0
    q = np.zeros((MAX_SOS, 5), dtype=np.int64)
    sos_q = np.zeros((n_sections, 6))
    for i, s in enumerate(sos):
        c = np.array([s[0], s[1], s[2], s[4], s[5]])
        assert np.all(np.abs(c) < 2.0), "coefficient exceeds Q2.30 range"
        q[i] = np.round(c * 2.0**30)
        sos_q[i] = [q[i, 0] / 2.0**30, q[i, 1] / 2.0**30, q[i, 2] / 2.0**30, 1.0, q[i, 3] / 2.0**30, q[i, 4] / 2.0**30]
    ff = np.linspace(0.5, fs / 2 - 1, 4000)
    gpeak = np.abs(_sos_response(sos_q, ff, fs)).max()
    assert gpeak <= 2**8, "band-pass peak gain exceeds the 2^8 design bound (SPEC 3.3)"
    Tar = D / fs
    if k is None:
        k = min(int(np.ceil(D_tot_s / Tar)), k_max)
    if x_cal is None:
        rng = np.random.default_rng(1)
        x_cal = rng.standard_normal(fs * 20) * 640.0
    x_cal = np.asarray(x_cal, dtype=np.float64)
    g = 2.0**11 / np.sqrt(np.mean(x_cal**2))
    u = x_cal * g
    y = signal.lfilter([1.0, -1.0], [1.0, -(1.0 - 2.0**-P_hp)], u)
    y = signal.sosfilt(sos_q, y)[::D]
    var_y = float(np.mean(y[len(y) // 4:] ** 2))
    delta = int(min(round(gamma * var_y * 2.0**P), 2**31 - 1))
    seed = int(min(round(g * 2.0**15), 2**31 - 1))
    f = np.linspace(F_LO, F_HI, LUT_N)
    om = 2 * np.pi * f / (fs / D)
    cosq = np.clip(np.round(np.cos(om) * 2**15), -32768, 32767)
    cscq = np.round(2**15 / np.sin(om))
    h = _sos_response(sos_q, f, fs)
    hdc = (1 - np.exp(-2j * np.pi * f / fs)) / (1 - (1 - 2.0**-P_hp) * np.exp(-2j * np.pi * f / fs))
    comp = -np.angle(h * hdc) / (2 * np.pi) * 65536.0
    comp = np.round(comp).astype(np.int64)
    comp = ((comp + 32768) % 65536) - 32768
    cfg = Config()
    cfg.fs_in, cfg.D, cfg.L, cfg.P, cfg.Nu, cfg.Mb, cfg.H_log2, cfg.k = fs, D, L, P, Nu, Mb, H_log2, k
    cfg.P_hp, cfg.P_g, cfg.P_f, cfg.n_sos = P_hp, P_g, P_f, n_sections
    for i in range(n_sections):
        for j in range(5):
            cfg.sos_q30[i][j] = int(q[i, j])
    cfg.delta_q30, cfg.agc_seed_q15 = delta, seed
    for i in range(LUT_N):
        cfg.lut_cos_q15[i], cfg.lut_csc_q15[i], cfg.lut_bp_phase[i] = int(cosq[i]), int(cscq[i]), int(comp[i])
    cfg.dphi_min_q8 = int(round(F_LO / fs * 65536 * 256))
    cfg.dphi_max_q8 = int(round(F_HI / fs * 65536 * 256))
    cfg.residual_advance_samples_q8 = int(round((D_tot_s * fs - k * D) * 256))
    cfg.phi_target = phi_target
    cfg.refractory_frac_q8 = int(round(refractory_frac * 256))
    cfg.blank_samples = int(round(blank_s * fs))
    cfg.warmup_samples = int(round(warmup_s * fs))
    return cfg
