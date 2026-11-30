"""T1 real-EEG golden (SPEC 11 T1, audit F-1): 60 s of dev subject sub-01, session1, primary montage (Oz - mean(TP9, TP10)),
quantised at 1/64 uV (input = clip(round(x*64), +-(2^23-1)), the harness convention), through the FROZEN PHASELOCK config built by
pipeline.phaselock_cfg exactly as the harness does (calibration = the same subject's full S1 primary signal, d_tot = 12 ms).
Data: ds004148 (CC0, data/meta/dataset_description.json). Dev subject only; the loader logs the access as role=dev.

  make_real_eeg_golden.py --write    regenerate the committed input clip, cfg and the output hash
  make_real_eeg_golden.py            verify that the committed files are reproduced from the dev data (needs data/reduced)
tests/kernel/test_kernel_py.py::test_T1_real_eeg_golden does NOT need the data: it uses the committed files."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "py"))
from phaselock import compensate as C, data as D, gt, kernel as K, pipeline as P  # noqa: E402

GOLD = ROOT / "tests" / "golden"
SUB, SESSION, SECONDS, FS = "sub-01", "session1", 60, 500
F_IN, F_CFG, F_SHA = GOLD / "real_eeg_sub01_s1_60s.in.i32", GOLD / "real_eeg_frozen_sub01.cfg.bin", GOLD / "real_eeg_frozen_sub01.sha256"


def build():
    split = json.loads((ROOT / "benchmarks" / "configs" / "split.json").read_text())
    fz = json.loads((ROOT / "benchmarks" / "configs" / "frozen.json").read_text())
    x, meta = D.load_reduced(SUB, SESSION, split)                      # logged: role=dev
    cal = D.montage(x, meta["channels"], "primary")
    ctx = dict(cal=cal, iaf=gt.iaf_estimate(cal, FS))
    d_tot = C.d_tot_s(FS, fz["d_act_s"], fz["d_cmp_samples"])
    cfg = P.phaselock_cfg(ctx, fz["methods"]["PHASELOCK"], d_tot)
    xin = np.clip(np.round(cal[:SECONDS * FS] * 64), -8388607, 8388607).astype("<i4")
    return cfg, xin


def main():
    cfg, xin = build()
    cfg_b, in_b = bytes(cfg), xin.tobytes()
    out_b = K.out_stream_bytes(K.Kernel(cfg).process_block(xin))
    h = {"input": hashlib.sha256(in_b).hexdigest(), "cfg": hashlib.sha256(cfg_b).hexdigest(), "output": hashlib.sha256(out_b).hexdigest()}
    if "--write" in sys.argv:
        assert len(in_b) <= 1 << 20, "input clip exceeds the 1 MB commit limit"
        F_IN.write_bytes(in_b); F_CFG.write_bytes(cfg_b)
        F_SHA.write_text("".join(f"{k} {v}\n" for k, v in h.items()))
        print("written", F_IN.name, len(in_b), "bytes;", h)
        return 0
    ok = F_IN.read_bytes() == in_b and F_CFG.read_bytes() == cfg_b and dict(l.split() for l in F_SHA.read_text().split("\n") if l) == h
    print("VERIFY", "OK: committed golden files == regenerated from dev data" if ok else "MISMATCH", h)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
