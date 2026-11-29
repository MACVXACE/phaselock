"""T14 on real DEV data (2 subjects, 90 s of S3): for every method, the C pl_gate_step and the Python reference produce
byte-identical per-sample flag/offset streams, fire times and yield; the shared mask is one object for all methods."""
import json
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
SPLIT = json.loads((ROOT / "benchmarks/configs/split.json").read_text())
pytest.importorskip("phaselock.kernel")
from phaselock import gate as G, pipeline as P  # noqa: E402
from phaselock.gate_c import CGate  # noqa: E402

SUBS = SPLIT["dev"][:2]
D_TOT = 0.012
METHODS = {"PHASELOCK": dict(L=8, P=11, D=2, half_bw=2.0), "c-ecHT": dict(half_bw=2.0, filt_order=1, window_s=1.0),
           "ecHT": dict(half_bw=2.0, filt_order=1, window_s=1.0), "phastimate-AR": dict(window=250, ar_order=30),
           "Fourier": dict(window_s=1.0), "ETP": dict(), "Burg-AR": dict(order=20, context_s=1.0, half_bw=2.0)}


@pytest.fixture(scope="module", params=SUBS)
def ctx(request):
    from phaselock import data as D
    if not D.reduced_paths(request.param, "session3")[1].exists():
        pytest.skip("dev data not downloaded")
    return P.load_ctx(request.param, SPLIT, "primary", max_s=90)


def test_c_and_python_gate_identical_all_methods(ctx):
    digests = set()
    for name, p in METHODS.items():
        st = P.make_stream(name, p, ctx, D_TOT)
        res = {}
        for impl_name, impl in (("c", CGate), ("py", G.Gate)):
            g = impl(**P.gate_kwargs())
            res[impl_name] = G.run_gate(g, st["ang"], st["dq"], st["valid"], ctx["mask"], st["score"])
        (fc, oc, flc), (fp, op, flp) = res["c"], res["py"]
        assert flc.tobytes() == flp.tobytes(), name
        assert fc.tobytes() == fp.tobytes() and oc.tobytes() == op.tobytes(), name
        assert len(fc) > 20, f"{name} fired too little to be a meaningful check"
        assert len(fc) / ctx["n_cycles"] == len(fp) / ctx["n_cycles"]  # identical yield
        digests.add(G.mask_digest(ctx["mask"]))
    assert len(digests) == 1
