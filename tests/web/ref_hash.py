"""Reference for the worker parity test: the SAME exported input/config/mask through the ctypes build of the C kernel and the C gate.
Prints JSON: struct sizes (layout check for the WASM-side hand-written pl_gate_t) and, per D_act, the sha256 of the canonical
per-sample record  flags u16 | phase_act u16 | amp i32 | dphi i32 | gate_shared u8 | gate_open u8   (little endian, 14 B/sample),
where gate bytes are the pl_gate_step flags (<= 127) with the fire offset (0/1) in bit 7."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "py"))
from phaselock import kernel as K  # noqa: E402
from phaselock.gate_c import CGate  # noqa: E402
from phaselock import pipeline as P  # noqa: E402

man = json.loads((ROOT / "web/data/replay.json").read_text())
blob = (ROOT / "web/data/replay.bin").read_bytes()


def arr(name, dt):
    e = man["index"][name]
    return np.frombuffer(blob, dtype=dt, count=e["count"], offset=e["offset"])


x = arr("input_q", "<i4")
mask = arr("mask_shared", "u1")
res = {"sizeof": {"Gate": K.C.sizeof(K.Gate), "Config": K.C.sizeof(K.Config), "Out": K.C.sizeof(K.Out)}, "sha256": {}}
for d in man["d_acts_ms"]:
    cfg = K.Config.from_buffer_copy(arr(f"cfg_d{d}", "u1").tobytes())
    out = K.Kernel(cfg).process_block(x)
    valid = (out["flags"] & (K.ABS_WARMUP | K.ABS_FCAST)) == 0
    dq = np.where(valid, out["dphi_q8"], 0)
    packed = {}
    for name, mk in (("shared", mask), ("open", np.ones_like(mask))):
        g = CGate(**P.gate_kwargs())
        b = np.zeros(len(x), np.uint8)
        for i, (ph, q, m) in enumerate(zip(out["phase_act"].tolist(), dq.tolist(), mk.tolist())):
            f, off = g.step(ph, q, m)
            b[i] = (f & 127) | (128 if (f & K.FIRE and off == 1) else 0)
        packed[name] = b
    rec = np.zeros((len(x), 14), np.uint8)
    for lo, a in ((0, out["flags"].astype("<u2")), (2, out["phase_act"].astype("<u2")), (4, out["amp_q15"].astype("<i4")), (8, out["dphi_q8"].astype("<i4"))):
        w = a.dtype.itemsize
        rec[:, lo:lo + w] = a.view(np.uint8).reshape(len(x), w)
    rec[:, 12], rec[:, 13] = packed["shared"], packed["open"]
    res["sha256"][str(d)] = hashlib.sha256(rec.tobytes()).hexdigest()
print(json.dumps(res))
