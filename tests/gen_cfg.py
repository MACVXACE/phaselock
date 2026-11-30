"""Writes the binary pl_config_t files read by the C tests (build/cfg_*.bin). Run via `make cfgs`."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src", "py"))
from phaselock.kernel import design_config
import ctypes as C

def write(name, cfg):
    path = os.path.join(os.path.dirname(__file__), "..", "build", name)
    with open(path, "wb") as f:
        f.write(bytes(cfg))

if __name__ == "__main__":
    os.makedirs(os.path.join(os.path.dirname(__file__), "..", "build"), exist_ok=True)
    write("cfg_default.bin", design_config())
    # frozen PHASELOCK point (benchmarks/configs/frozen.json) at a nominal 10 Hz IAF, for the T12 host benchmark
    import json
    fz = json.load(open(os.path.join(os.path.dirname(__file__), "..", "benchmarks", "configs", "frozen.json")))["methods"]["PHASELOCK"]
    write("cfg_frozen.bin", design_config(iaf=10.0, half_bw=fz["half_bw"], n_sections=1, D=fz["D"], L=fz["L"], P=fz["P"]))
